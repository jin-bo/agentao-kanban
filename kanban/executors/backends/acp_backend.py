"""ACP backend adapter.

Delegates execution to a project-local ACP server via
``agentao.acp_client.ACPManager.prompt_once``. The backend keeps no
long-lived session state — each call runs one prompt turn, and the manager
handles server lifecycle and the streaming inbox.

Phase 4 scope: happy-path integration plus `SERVER_NOT_FOUND` validation.
The broader AcpErrorCode → kanban-failure mapping (Phase 5) and richer
event payload (Phase 6) are layered on later.
"""

from __future__ import annotations

import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from .base import BackendRequest, BackendResponse


ManagerFactory = Callable[[Path | None], Any]


def _default_manager_factory(project_root: Path | None) -> Any:
    from agentao.acp_client import ACPManager

    return ACPManager.from_project(project_root)


def _acp_config_withheld(root: Path) -> bool:
    """Whether agentao skipped ``.agentao/acp.json`` for lack of project trust.

    Since agentao 0.5.27 an untrusted project's ACP servers are withheld and
    the manager simply comes back empty, which looks like a missing entry.
    """
    from agentao.trust import decide

    decision = decide(root)
    return not decision.trusted and ".agentao/acp.json" in decision.resources


@dataclass
class AcpBackend:
    """Run a resolved profile through an ACP server via `prompt_once`.

    The backend is intentionally thin: it validates the target name, drains
    the manager inbox before the turn (so stale messages from earlier calls
    don't leak in), runs one non-interactive prompt, and collects the
    assistant's RESPONSE text for this server/session. Failure mapping is
    left to the top-level executor in Phase 5.
    """

    project_root: Path | None = None
    timeout: float | None = None
    manager_factory: ManagerFactory = field(default=_default_manager_factory)
    _manager: Any = field(default=None, init=False, repr=False)

    backend_type: str = field(default="acp", init=False)

    @property
    def manager(self) -> Any:
        if self._manager is None:
            self._manager = self.manager_factory(self.project_root)
        return self._manager

    def invoke(self, request: BackendRequest) -> BackendResponse:
        from agentao.acp_client import AcpClientError, AcpErrorCode

        target = request.profile.backend.target
        manager = self.manager

        if manager.get_handle(target) is None:
            root = self.project_root if self.project_root is not None else Path.cwd()
            loaded = getattr(getattr(manager, "config", None), "servers", None)
            # A manager that did load servers (trust revoked later) may have
            # live processes and is kept; there the target is just unknown.
            if not loaded and _acp_config_withheld(root):
                # Nothing runs in an empty manager, so drop it: once the user
                # trusts the project, the next call reloads the config
                # without a daemon restart.
                self._manager = None
                raise AcpClientError(
                    f"ACP server {target!r} is not available: agentao does not "
                    f"trust this project, so .agentao/acp.json was not loaded. "
                    f"Review that file, then run: "
                    f"uvx --from 'agentao[cli]>=0.6.0' agentao trust allow {shlex.quote(str(root))}",
                    code=AcpErrorCode.SERVER_NOT_FOUND,
                    details={"server": target, "profile": request.profile.name},
                )
            raise AcpClientError(
                f"ACP server {target!r} is not defined in .agentao/acp.json",
                code=AcpErrorCode.SERVER_NOT_FOUND,
                details={"server": target, "profile": request.profile.name},
            )

        # Drop any stale inbox messages left by earlier turns so we only
        # collect text produced by this call.
        manager.inbox.drain()

        cwd = str(request.working_directory) if request.working_directory else None
        result = manager.prompt_once(
            target,
            request.prompt,
            cwd=cwd,
            timeout=self.timeout,
            interactive=False,
        )

        raw_text = _collect_response_text(
            manager, server=target, session_id=result.session_id
        )

        metadata: dict[str, Any] = {
            "backend_target": target,
            "session_id": result.session_id,
            "stop_reason": result.stop_reason,
            "effective_cwd": result.cwd,
        }
        return BackendResponse(
            raw_text=raw_text,
            prompt_version="",  # ACP servers have no kanban-side spec version
            spec_name=request.profile.name,
            metadata=metadata,
        )


def _collect_response_text(
    manager: Any, *, server: str, session_id: str | None
) -> str:
    """Reassemble streamed RESPONSE chunks for exactly this prompt turn.

    Filters by (server, session_id) rather than server alone so late chunks
    from an earlier session on the same server — which the manager inbox
    is free to deliver after `prompt_once` returns — aren't misattributed
    to the current card. Chunks are concatenated verbatim: the inbox
    carries streamed fragments, not line records, so inserting newlines
    would corrupt payloads (a JSON fence split across two chunks would
    stop parsing as JSON).
    """
    from agentao.acp_client.inbox import MessageKind

    parts: list[str] = []
    for msg in manager.inbox.drain():
        if msg.server != server:
            continue
        if msg.kind != MessageKind.RESPONSE:
            continue
        # agentao files every ``session/update`` under RESPONSE: thoughts,
        # tool calls and status updates too, each as display text. Only
        # message chunks are the reply; anything else could split its JSON
        # fence. An empty kind means the message was not a session update.
        if msg.update_kind not in ("", "agent_message_chunk"):
            continue
        # If we know the session_id of this turn, only accept chunks
        # tagged with it. Messages without a session_id fall through
        # (older servers, pre-session notifications).
        if session_id and msg.session_id and msg.session_id != session_id:
            continue
        if msg.text:
            parts.append(msg.text)
    return "".join(parts)
