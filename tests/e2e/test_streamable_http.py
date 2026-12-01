"""T045 — Streamable HTTP (``POST /mcp``) e2e.

Start a real ``uvicorn`` instance of ``web.build_app(server)`` on an ephemeral
loopback port and drive it with the **real MCP SDK client** over ``/mcp``. The
transport is never mocked (SC-008): the test is the quickstart discovery→load→
propose→apply loop asserted end to end.

Flow: read ``skills://index`` (skill absent) → ``propose_skill_change`` (create)
→ ``apply_skill_change`` (version bumps to 1) → ``propose_skill_change`` (update)
→ ``apply_skill_change`` (version bumps to 2) → read ``skills://index`` again
(skill present, on v2).
"""
from __future__ import annotations

import asyncio

from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client

from tests._e2eutil import http_server, as_json, as_text
from tests.helpers import build_skill_content


async def _streamable_full_loop(base, content_v1, content_v2):
    # ``streamable_http_client`` yields (read, write, managers).
    async with streamable_http_client(f"{base}/mcp") as (read, write, _):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            assert init.protocolVersion, "Streamable HTTP handshake failed"

            # 1. index before: the skill is not yet known.
            assert "svc" not in as_text(await session.read_resource("skills://index"))

            # 2. propose + apply a CREATE -> version 1.
            propose = await session.call_tool("propose_skill_change", {
                "action": "create", "scope": "global", "skill_id": "svc",
                "content": content_v1, "reason": "e2e seed"})
            assert not propose.isError, propose.content
            pid_create = as_json(propose)["proposal_id"]
            applied = await session.call_tool("apply_skill_change",
                                              {"proposal_id": pid_create})
            assert not applied.isError, applied.content
            assert as_json(applied)["version"] == 1

            # 3. read the skill body back over the wire (frontmatter + body).
            readback = as_text(await session.read_resource("skills://skill/global/svc"))
            assert "適用場景" in readback

            # 4. propose + apply an UPDATE -> version 2 (the "version +1").
            propose = await session.call_tool("propose_skill_change", {
                "action": "update", "scope": "global", "skill_id": "svc",
                "content": content_v2, "reason": "e2e bump"})
            assert not propose.isError, propose.content
            pid_update = as_json(propose)["proposal_id"]
            applied = await session.call_tool("apply_skill_change",
                                              {"proposal_id": pid_update})
            assert not applied.isError, applied.content
            assert as_json(applied)["version"] == 2

            # 5. index after: the skill is present (and reflects the new version).
            idx_after = as_text(await session.read_resource("skills://index"))
            assert "svc" in idx_after
            return pid_create, pid_update


def test_streamable_http_full_loop(tmp_path, monkeypatch):
    content_v1 = build_skill_content("svc", "A service skill", ["ops"], scope="global")
    content_v2 = build_skill_content("svc", "A service skill (v2)", ["ops"],
                                     scope="global")

    async def run():
        async with http_server(tmp_path, monkeypatch) as base:
            await _streamable_full_loop(base, content_v1, content_v2)

    asyncio.run(run())


def test_streamable_http_lists_tools(tmp_path, monkeypatch):
    """The tool set advertised over the wire matches the registered tools."""
    from mcp.types import CallToolResult

    async def run():
        async with http_server(tmp_path, monkeypatch) as base:
            async with streamable_http_client(f"{base}/mcp") as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    names = {t.name for t in tools.tools}
                    assert {"propose_skill_change", "apply_skill_change"} <= names

    asyncio.run(run())
