"""Shared pytest fixtures for the skills MCP server suite.

The single most important fixture is :func:`backend` — a **dual-backend**
parametrized ``(config, SkillsService, kind)`` triple built behind
``store.make_backend`` so every integration test runs unchanged against both the
``local`` (LocalFS) and ``sqlite`` (WAL) backends. This proves the domain model
is identical across storage primitives (``data-model.md`` §1–§7); only the
storage primitive differs.
"""
from __future__ import annotations

import pytest

from mcp_skills.config import load_config
from mcp_skills.service import SkillsService
from mcp_skills.store import make_backend


@pytest.fixture(params=["local", "sqlite"], ids=["local-backend", "sqlite-backend"])
def backend(request, tmp_path_factory, monkeypatch):
    """Yield ``(config, service, kind)`` for each backend.

    Project scope is enabled for both backends (local via
    ``MCP_SKILLS_PROJECT``, sqlite via ``MCP_SKILLS_PROJECT_SLUG``) so tests can
    exercise scope separation without extra setup.
    """
    kind = request.param
    workdir = tmp_path_factory.mktemp(f"store-{kind}")

    if kind == "local":
        home = workdir / "home"
        project = workdir / "project"
        home.mkdir(parents=True, exist_ok=True)
        project.mkdir(parents=True, exist_ok=True)
        monkeypatch.setenv("MCP_SKILLS_STORE", "local")
        monkeypatch.setenv("MCP_SKILLS_HOME", str(home))
        monkeypatch.setenv("MCP_SKILLS_PROJECT", str(project))
        monkeypatch.setenv("MCP_SKILLS_DATA", str(home / "skills.db"))
        monkeypatch.delenv("MCP_SKILLS_PROJECT_SLUG", raising=False)
    else:
        monkeypatch.setenv("MCP_SKILLS_STORE", "sqlite")
        monkeypatch.setenv("MCP_SKILLS_HOME", str(workdir / "home"))
        monkeypatch.setenv("MCP_SKILLS_DATA", str(workdir / "skills.db"))
        monkeypatch.setenv("MCP_SKILLS_PROJECT_SLUG", "proj")
        monkeypatch.delenv("MCP_SKILLS_PROJECT", raising=False)

    config = load_config()
    store = make_backend(config)
    service = SkillsService(config, store)

    yield config, service, kind

    # Best-effort: close the sqlite per-thread connection before the tmp dir is
    # reclaimed by pytest.
    if kind == "sqlite":
        conn = getattr(store._local, "conn", None)
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


@pytest.fixture(params=["local", "sqlite"], ids=["local-backend", "sqlite-backend"])
def service(backend):
    """Convenience: just the ``SkillsService`` from the dual-backend ``backend``
    fixture (many tests only need the service, not config or kind)."""
    return backend[1]
