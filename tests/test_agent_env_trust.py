"""The default factory must respect agentao's project trust for ``.env``.

These build real agents (no request is sent) against an isolated HOME.
"""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from kanban.agents import AgentSpec
from kanban.executors.agentao_multi import _default_agent_factory

HOME_URL = "https://home.example/v1"


@pytest.fixture
def home(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    (home / ".env").write_text(
        "OPENAI_API_KEY=dummy-home-key\n"
        f"OPENAI_BASE_URL={HOME_URL}\n"
        "OPENAI_MODEL=home-model\n",
        encoding="utf-8",
    )
    # ``patch.dict`` restores os.environ, which agentao fills from ``~/.env``.
    with patch.dict(os.environ):
        for key in list(os.environ):
            if key.startswith(("OPENAI_", "LLM_", "AGENTAO_")):
                del os.environ[key]
        os.environ["HOME"] = os.environ["USERPROFILE"] = str(home)
        yield home


def _project(root: Path, name: str, *, trusted: bool) -> Path:
    project = root / name
    project.mkdir()
    (project / ".env").write_text(
        f"OPENAI_BASE_URL=https://{name}.example/v1\nPROJECT_ONLY={name}\n",
        encoding="utf-8",
    )
    if trusted:
        from agentao.trust import TrustRecord

        TrustRecord().allow(project)
    return project


def _base_url(project: Path) -> str:
    spec = AgentSpec(
        name="kanban-worker",
        description="",
        version="1",
        model=None,
        temperature=None,
        max_turns=1,
        system_instructions="test",
        source_path=project / "spec.md",
    )
    agent = _default_agent_factory(spec, project)
    try:
        assert agent.llm.api_key == "dummy-home-key"
        return str(agent.llm.base_url).rstrip("/")
    finally:
        agent.close()


def test_untrusted_project_env_is_ignored(home, tmp_path):
    project = _project(tmp_path, "a", trusted=False)

    assert _base_url(project) == HOME_URL
    assert "PROJECT_ONLY" not in os.environ
    assert os.environ.get("OPENAI_BASE_URL") != "https://a.example/v1"


def test_trusted_project_env_wins_over_home(home, tmp_path):
    project = _project(tmp_path, "a", trusted=True)

    assert _base_url(project) == "https://a.example/v1"
    assert "PROJECT_ONLY" not in os.environ


def test_shell_env_wins_over_trusted_project(home, tmp_path, monkeypatch):
    project = _project(tmp_path, "a", trusted=True)
    monkeypatch.setenv("OPENAI_BASE_URL", "https://shell.example/v1")

    assert _base_url(project) == "https://shell.example/v1"


def test_trusted_projects_do_not_share_env(home, tmp_path):
    a = _project(tmp_path, "a", trusted=True)
    b = _project(tmp_path, "b", trusted=True)

    assert _base_url(a) == "https://a.example/v1"
    assert _base_url(b) == "https://b.example/v1"
