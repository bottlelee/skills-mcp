"""T047 — stdio e2e.

Launch ``python -m mcp_skills stdio`` as a real subprocess and run
the quickstart discovery→load→propose→apply loop with the SDK stdio client over
real pipes (transport never mocked, SC-008).

Flow: initialize → read ``skills://index`` (absent) → ``propose_skill_change``
(create) → ``apply_skill_change`` (version 1) → ``propose_skill_change`` (update)
→ ``apply_skill_change`` (version 2) → read ``skills://index`` again (present).
"""
from __future__ import annotations

import asyncio
import os
import sys

from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from tests._e2eutil import store_env, as_json, as_text
from tests.helpers import build_skill_content


def _params(tmp):
    """Stdio server parameters for a fresh local store under ``tmp``."""
    env = {**os.environ, **store_env(tmp)}
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_skills", "stdio"],
        env=env,
    )


async def _stdio_full_loop(params, content_v1, content_v2):
    # ``stdio_client`` yields (read, write) only.
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            assert init.protocolVersion, "stdio handshake failed"

            assert "svc" not in as_text(await session.read_resource("skills://index"))

            propose = await session.call_tool("propose_skill_change", {
                "action": "create", "scope": "global", "skill_id": "svc",
                "content": content_v1, "reason": "e2e seed"})
            assert not propose.isError, propose.content
            pid_create = as_json(propose)["proposal_id"]
            applied = await session.call_tool("apply_skill_change",
                                              {"proposal_id": pid_create})
            assert not applied.isError, applied.content
            assert as_json(applied)["version"] == 1

            propose = await session.call_tool("propose_skill_change", {
                "action": "update", "scope": "global", "skill_id": "svc",
                "content": content_v2, "reason": "e2e bump"})
            assert not propose.isError, propose.content
            pid_update = as_json(propose)["proposal_id"]
            applied = await session.call_tool("apply_skill_change",
                                              {"proposal_id": pid_update})
            assert not applied.isError, applied.content
            assert as_json(applied)["version"] == 2

            assert "svc" in as_text(await session.read_resource("skills://index"))
            return pid_create, pid_update


def test_stdio_full_loop(tmp_path, monkeypatch):
    content_v1 = build_skill_content("svc", "A service skill", ["ops"], scope="global")
    content_v2 = build_skill_content("svc", "A service skill (v2)", ["ops"],
                                     scope="global")

    asyncio.run(_stdio_full_loop(_params(tmp_path), content_v1, content_v2))
