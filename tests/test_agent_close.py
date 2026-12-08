"""Every per-run agentao agent is closed after its single ``chat()``.

agentao 0.5's ``build_from_environment`` wires MCP connections, memory and
replay into each ``Agentao``; kanban builds one per card run, so an
unclosed agent leaks those in a long-running daemon.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from kanban.agent_profiles import load_default_config
from kanban.agents import AgentSpec
from kanban.executors.agentao_multi import AgentaoMultiAgentExecutor, _close_agent
from kanban.executors.backends.base import BackendRequest
from kanban.executors.backends.subagent_backend import SubagentBackend
from kanban.executors.router_agent import RouterClient, RouterRequest, build_card_summary
from kanban.models import AgentRole, Card

REPO_AGENTS_DIR = Path(__file__).resolve().parent.parent / "kanban" / "defaults"

_WORKER_REPLY = '```json\n{"ok": true, "summary": "done", "output": "x"}\n```'


class _ClosingAgent:
    def __init__(self, reply: str | Exception) -> None:
        self.reply = reply
        self.closed = 0

    def chat(self, *_a, **_kw) -> str:
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply

    def close(self) -> None:
        self.closed += 1


def test_executor_closes_agent_on_success():
    agent = _ClosingAgent(_WORKER_REPLY)
    ex = AgentaoMultiAgentExecutor(
        agents_dir=REPO_AGENTS_DIR, agent_factory=lambda spec, wd: agent
    )
    ex.run(AgentRole.WORKER, Card(title="t", goal="g"))
    assert agent.closed == 1


def test_executor_closes_agent_when_chat_raises():
    agent = _ClosingAgent(RuntimeError("llm offline"))
    ex = AgentaoMultiAgentExecutor(
        agents_dir=REPO_AGENTS_DIR, agent_factory=lambda spec, wd: agent
    )
    with pytest.raises(RuntimeError, match="llm offline"):
        ex.run(AgentRole.WORKER, Card(title="t", goal="g"))
    assert agent.closed == 1


def test_subagent_backend_closes_agent_on_success_and_error():
    profile = load_default_config().get_profile("default-worker")
    request = BackendRequest(
        role=AgentRole.WORKER, card=Card(title="t", goal="g"), prompt="hi",
        profile=profile,
    )
    for reply in (_WORKER_REPLY, RuntimeError("boom")):
        agent = _ClosingAgent(reply)
        backend = SubagentBackend(
            agents_dir=REPO_AGENTS_DIR, agent_factory=lambda spec, wd: agent
        )
        if isinstance(reply, Exception):
            with pytest.raises(RuntimeError):
                backend.invoke(request)
        else:
            backend.invoke(request)
        assert agent.closed == 1


def test_router_closes_agent():
    spec = AgentSpec(
        name="kanban-router", description="", version="v1",
        system_instructions="", max_turns=2, model=None, temperature=None,
        source_path=Path("<fake>"),
    )
    agent = _ClosingAgent('{"profile": null, "reason": "x"}')
    client = RouterClient(spec=spec, agent_factory=lambda s, wd: agent)
    client.route(RouterRequest(
        card=build_card_summary(Card(title="t", goal="g"), AgentRole.WORKER),
        candidates=(),
    ))
    assert agent.closed == 1


def test_close_agent_tolerates_missing_or_failing_close():
    _close_agent(object())

    class _Bad:
        def close(self):
            raise RuntimeError("nope")

    _close_agent(_Bad())


def test_router_slow_close_does_not_count_as_timeout():
    import threading

    spec = AgentSpec(
        name="kanban-router", description="", version="v1",
        system_instructions="", max_turns=2, model=None, temperature=None,
        source_path=Path("<fake>"),
    )
    release = threading.Event()

    class _BlockingClose(_ClosingAgent):
        def close(self) -> None:
            # Blocks until the test releases it, so close() is still
            # running when route() decides; no sleep-based race.
            release.wait(timeout=10)
            super().close()

    agent = _BlockingClose('{"profile": null, "reason": "x"}')
    client = RouterClient(spec=spec, agent_factory=lambda s, wd: agent, timeout_s=5.0)
    try:
        decision = client.route(RouterRequest(
            card=build_card_summary(Card(title="t", goal="g"), AgentRole.WORKER),
            candidates=(),
        ))
        assert decision.reason != "router call timed out"
        assert agent.closed == 0  # route() returned while close() was blocked
    finally:
        release.set()


def test_router_timeout_cancels_and_closes_hung_agent():
    """A timed-out router call is cancelled, so a hung ``chat()`` unwinds
    and the agent is closed instead of leaking for the process lifetime."""
    import threading

    spec = AgentSpec(
        name="kanban-router", description="", version="v1",
        system_instructions="", max_turns=2, model=None, temperature=None,
        source_path=Path("<fake>"),
    )
    closed = threading.Event()

    class _Hung(_ClosingAgent):
        def chat(self, *_a, cancellation_token=None, **_kw) -> str:
            # Stand-in for a stalled model request: block until cancelled.
            while not cancellation_token.is_cancelled:
                threading.Event().wait(0.01)
            self.cancel_reason = cancellation_token.reason
            raise RuntimeError("cancelled")

        def close(self) -> None:
            super().close()
            closed.set()

    agent = _Hung("")
    client = RouterClient(spec=spec, agent_factory=lambda s, wd: agent, timeout_s=0.1)
    decision = client.route(RouterRequest(
        card=build_card_summary(Card(title="t", goal="g"), AgentRole.WORKER),
        candidates=(),
    ))
    assert decision.reason == "router call timed out"
    assert closed.wait(timeout=5)
    assert agent.closed == 1
    assert agent.cancel_reason == "router-timeout"


def test_multi_backend_duration_excludes_agent_close():
    """``--executor multi-backend`` measures the agent call, not the
    seconds ``close()`` may block on teardown (as ``--executor agentao``)."""
    import time

    from kanban.executors.multi_backend import MultiBackendExecutor

    class _SlowChatSlowClose(_ClosingAgent):
        def chat(self, *_a, **_kw) -> str:
            time.sleep(0.05)
            return super().chat()

        def close(self) -> None:
            time.sleep(0.5)
            super().close()

    agent = _SlowChatSlowClose(_WORKER_REPLY)
    exec_ = MultiBackendExecutor(
        config=load_default_config(),
        agents_dir=REPO_AGENTS_DIR,
        backends={"subagent": SubagentBackend(
            agents_dir=REPO_AGENTS_DIR, agent_factory=lambda spec, wd: agent,
        )},
    )
    result = exec_.run(AgentRole.WORKER, Card(title="t", goal="g"))
    assert agent.closed == 1
    assert 50 <= result.duration_ms < 500
