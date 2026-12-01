"""T052 — FR-020 client change notifications, e2e over Streamable HTTP.

Proves the notification is *delivered* end to end (SC-008): a real uvicorn server
behind a real MCP SDK client over ``/mcp``. The client installs a custom
``message_handler`` that records every ``notifications/resources/updated`` the
server sends, then asserts one arrives after ``apply_skill_change`` for the
affected skill / index / proposal URIs.
"""
from __future__ import annotations

import asyncio

from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.types import ServerNotification

from tests._e2eutil import http_server, as_json
from tests.helpers import build_skill_content


def _collect_updated():
    """A message handler that records resource-updated notification URIs."""
    seen = []

    async def handler(message):
        if isinstance(message, ServerNotification):
            root = message.root
            if getattr(root, "method", None) == "notifications/resources/updated":
                seen.append(str(root.params.uri))
    return seen, handler


async def _loop(base, content):
    updated, handler = _collect_updated()
    async with streamable_http_client(f"{base}/mcp") as (read, write, _):
        async with ClientSession(read, write, message_handler=handler) as session:
            await session.initialize()

            propose = await session.call_tool("propose_skill_change", {
                "action": "create", "scope": "global", "skill_id": "svc",
                "content": content, "reason": "e2e seed"})
            assert not propose.isError, propose.content
            pid = as_json(propose)["proposal_id"]

            # Drain the event loop so any buffered notification is delivered
            # before we assert.
            await asyncio.sleep(0.1)
            applied = await session.call_tool("apply_skill_change",
                                              {"proposal_id": pid})
            assert not applied.isError, applied.content
            assert as_json(applied)["version"] == 1

            # Give the server time to flush the notification over the SSE stream.
            await asyncio.sleep(0.2)
            return pid, updated


def test_streamable_http_emits_resource_updated(tmp_path, monkeypatch):
    content = build_skill_content("svc", "A service skill", ["ops"],
                                  scope="global")

    async def run():
        async with http_server(tmp_path, monkeypatch) as base:
            pid, updated = await _loop(base, content)

        # A notification was delivered for the affected resources.
        assert "skills://index" in updated
        assert f"skills://skill/global/svc" in updated
        assert f"skills://proposal/{pid}" in updated

    asyncio.run(run())


def test_no_notification_without_write(tmp_path, monkeypatch):
    """A read-only flow (propose only, no apply) emits no resource-updated."""
    content = build_skill_content("svc", "A service skill", ["ops"],
                                  scope="global")

    async def run():
        async with http_server(tmp_path, monkeypatch) as base:
            updated, handler = _collect_updated()
            async with streamable_http_client(f"{base}/mcp") as (read, write, _):
                async with ClientSession(read, write,
                                         message_handler=handler) as session:
                    await session.initialize()
                    await session.call_tool("propose_skill_change", {
                        "action": "create", "scope": "global",
                        "skill_id": "svc", "content": content,
                        "reason": "propose only"})
                    await asyncio.sleep(0.1)

        assert updated == []

    asyncio.run(run())
