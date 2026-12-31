"""Shared helpers for the transport e2e tests (T045 / T046 / T047).

These tests exercise the **real** transports only — a real `uvicorn` server (or a
real `python -m mcp_skills stdio` subprocess) and the **real** MCP SDK client.
The transport layer is never mocked (SC-008): every assertion is evidence that a
genuine HTTP/stdio round-trip through `web.build_app` / the stdio entrypoint
behaves per `contracts/mcp-tools.md`.
"""
from __future__ import annotations

import asyncio
import json
import os
import socket
from contextlib import asynccontextmanager

import uvicorn

from mcp_skills.server import build_server
from mcp_skills.web import build_app


def store_env(tmp, *, kind: str = "local") -> dict:
    """Env mapping for a fresh ``local`` (or ``sqlite``) store under ``tmp``.

    ``PYTHONPATH`` points at the repo ``src`` dir so a spawned ``python -m
    mcp_skills`` subprocess (T047) can import the package regardless of how the
    test process itself was launched.
    """
    from pathlib import Path

    tmp = Path(tmp)
    home = tmp / "home"
    project = tmp / "project"
    home.mkdir(parents=True, exist_ok=True)
    project.mkdir(parents=True, exist_ok=True)
    src = Path(__file__).resolve().parents[1] / "src"
    env = {
        "PYTHONPATH": str(src) + os.pathsep + os.environ.get("PYTHONPATH", ""),
    }
    if kind == "sqlite":
        env["MCP_SKILLS_STORE"] = "sqlite"
        env["MCP_SKILLS_HOME"] = str(home)
        env["MCP_SKILLS_DATA"] = str(tmp / "skills.db")
        env["MCP_SKILLS_PROJECT_SLUG"] = "proj"
    else:
        env["MCP_SKILLS_STORE"] = "local"
        env["MCP_SKILLS_HOME"] = str(home)
        env["MCP_SKILLS_PROJECT"] = str(project)
        env["MCP_SKILLS_DATA"] = str(home / "skills.db")
    return env


@asynccontextmanager
async def uvicorn_serve(app):
    """Serve ``app`` on an ephemeral loopback port; yield the base URL.

    Binds its own socket up front so the port is known before ``serve`` runs.
    On exit it requests a graceful shutdown and swallows the cancellation that
    follows (uvicorn raises ``CancelledError`` mid ``main_loop``).
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(64)
    port = sock.getsockname()[1]

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    task = asyncio.create_task(server.serve(sockets=[sock]))
    try:
        while not server.started:
            await asyncio.sleep(0.01)
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        task.cancel()
        try:
            await task
        except BaseException:  # CancelledError on teardown
            pass


@asynccontextmanager
async def http_server(tmp, monkeypatch, *, token=None, kind: str = "local"):
    """Build a real server behind a fresh store and serve it.

    ``token`` (``MCP_SKILLS_HTTP_TOKEN``) enables the bearer gate so T046 can
    prove the protected endpoints reject unauthenticated traffic while
    ``/health`` stays open. Yields the base URL. ``kind`` selects the backend
    family of the underlying store (T013 dual-backend e2e).
    """
    env = store_env(tmp, kind=kind)
    if token is not None:
        env["MCP_SKILLS_HTTP_TOKEN"] = token
    else:
        # These tests exercise the transport, not the auth gate; the secure
        # default (web.build_app) requires a token, so opt in explicitly here.
        env["MCP_SKILLS_ALLOW_NO_AUTH"] = "1"
    for key, value in env.items():
        monkeypatch.setenv(key, value)

    server = build_server()
    app = build_app(server)
    async with uvicorn_serve(app) as base:
        yield base


@asynccontextmanager
async def workflow_http_server(tmp, monkeypatch, *, token=None, kind: str = "local"):
    """Serve a real server with an ISOLATED workflow root; yield ``(base, root)``.

    ADDITIVE extension for 004/T024 — :func:`http_server` stays byte-verbatim
    (pre-feature e2e suites are UNMODIFIED, SC-005); this helper layers
    ``MCP_SKILLS_WORKFLOW_ROOT`` (FR-025/A4; workflow-surface-contracts §4) on
    the SAME env mechanism (``store_env`` + monkeypatch) so the three workflow
    tools run against a fresh canonical root instead of the server-process cwd.
    The root is deliberately NOT created: ``WorkflowService`` construction is
    side-effect-free (D-16 hermeticity pin) and the first ``run_dispatched``
    append creates it (FR-011) — matching the ``workflow`` fixture's
    uncreated-root discipline. ``token``/``kind`` semantics are identical to
    :func:`http_server` (bearer gate / backend family).
    """
    from pathlib import Path

    env = store_env(tmp, kind=kind)
    workflow_root = Path(tmp) / f"workflow-root-{kind}"
    env["MCP_SKILLS_WORKFLOW_ROOT"] = str(workflow_root)
    if token is not None:
        env["MCP_SKILLS_HTTP_TOKEN"] = token
    else:
        env["MCP_SKILLS_ALLOW_NO_AUTH"] = "1"
    for key, value in env.items():
        monkeypatch.setenv(key, value)

    server = build_server()
    app = build_app(server)
    async with uvicorn_serve(app) as base:
        yield base, workflow_root


def _first_text(result) -> str:
    """Text of the first ``TextContent`` in a call/resource result.

    The MCP SDK names the payload field differently per result type:
    ``CallToolResult.content`` vs ``ReadResourceResult.contents`` — accept both.
    """
    contents = getattr(result, "contents", None)
    if contents is None:
        contents = result.content
    return contents[0].text


def as_json(result) -> dict:
    """Parse the single JSON ``TextContent`` out of a tool-call result."""
    return json.loads(_first_text(result))


def as_text(result) -> str:
    """Return the raw text of the first ``TextContent`` of a result."""
    return _first_text(result)
