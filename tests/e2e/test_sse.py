"""T046 — SSE (legacy transport) e2e.

Drive the real ``/sse`` + ``/messages/`` transport with the real MCP SDK client:
the full quickstart loop, the open ``/health`` probe, and the bearer gate
(``MCP_SKILLS_HTTP_TOKEN``) that protects ``/sse``, ``/messages/`` and ``/mcp``
while leaving ``/health`` reachable.
"""
from __future__ import annotations

import asyncio

import httpx
from mcp.client.session import ClientSession
from mcp.client.sse import sse_client
from mcp.client.streamable_http import streamable_http_client

from tests._e2eutil import http_server, as_json, as_text
from tests.helpers import build_skill_content

TOKEN = "e2e-bearer-token"


async def _sse_full_loop(base, content):
    # ``sse_client`` yields (read, write) only.
    async with sse_client(f"{base}/sse") as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            assert init.protocolVersion, "SSE handshake failed"

            assert "svc" not in as_text(await session.read_resource("skills://index"))

            propose = await session.call_tool("propose_skill_change", {
                "action": "create", "scope": "global", "skill_id": "svc",
                "content": content, "reason": "e2e seed"})
            assert not propose.isError, propose.content
            pid = as_json(propose)["proposal_id"]

            applied = await session.call_tool("apply_skill_change",
                                              {"proposal_id": pid})
            assert not applied.isError, applied.content
            assert as_json(applied)["version"] == 1

            assert "svc" in as_text(await session.read_resource("skills://index"))


def test_sse_full_loop_and_health(tmp_path, monkeypatch):
    content = build_skill_content("svc", "A service skill", ["ops"], scope="global")

    async def run():
        async with http_server(tmp_path, monkeypatch) as base:
            async with httpx.AsyncClient() as client:
                # /health is an open JSON probe (no auth configured).
                health = await client.get(f"{base}/health")
                assert health.status_code == 200
                assert health.json() == {"status": "ok"}
                await _sse_full_loop(base, content)

    asyncio.run(run())


def test_sse_loop_with_bearer(tmp_path, monkeypatch):
    """A bearer-authorized SSE session completes the full create/apply loop."""
    content = build_skill_content("svc", "A service skill", ["ops"], scope="global")

    async def run():
        async with http_server(tmp_path, monkeypatch, token=TOKEN) as base:
            async with sse_client(f"{base}/sse",
                                  headers={"Authorization": f"Bearer {TOKEN}"}) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    propose = await session.call_tool("propose_skill_change", {
                        "action": "create", "scope": "global", "skill_id": "svc",
                        "content": content, "reason": "e2e seed"})
                    assert not propose.isError, propose.content
                    pid = as_json(propose)["proposal_id"]
                    applied = await session.call_tool("apply_skill_change",
                                                      {"proposal_id": pid})
                    assert not applied.isError, applied.content

    asyncio.run(run())


def test_protected_endpoints_require_bearer(tmp_path, monkeypatch):
    """With a token set, /sse /messages/ /mcp reject 401; /health stays open."""
    async def run():
        async with http_server(tmp_path, monkeypatch, token=TOKEN) as base:
            async with httpx.AsyncClient() as client:
                # /health is reachable without auth even when a token is set.
                health = await client.get(f"{base}/health")
                assert health.status_code == 200
                assert health.json() == {"status": "ok"}

                # The three transport endpoints reject unauthenticated traffic.
                assert (await client.get(f"{base}/mcp")).status_code == 401
                assert (await client.get(f"{base}/sse")).status_code == 401
                msg = await client.post(f"{base}/messages/", json={"jsonrpc": "2.0"})
                assert msg.status_code == 401

                # With the right bearer the /mcp transport completes a real
                # handshake (a bare GET only 400s because no session exists).
                authed = httpx.AsyncClient(
                    headers={"Authorization": f"Bearer {TOKEN}"})
                async with streamable_http_client(
                        f"{base}/mcp", http_client=authed) as (read, write, _):
                    async with ClientSession(read, write) as session:
                        init = await session.initialize()
                        assert init.protocolVersion

    asyncio.run(run())
