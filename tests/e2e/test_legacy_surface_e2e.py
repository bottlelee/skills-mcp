"""T013 — one FR-023 surface round-trip over the real wire (SC-012 surfacing leg).

plan §Testing-strategy item 1's "one FR-023 surface round-trip" clause: query
``search_skills`` through the REAL MCP SDK client (transport never mocked,
SC-008 pattern shared with tests/e2e/test_streamable_http.py) and assert the
per-skill ``unresolved_legacy_dependencies`` field per contracts/
dependency-validation.md §6 — content for a seeded legacy base, and key
ABSENT for clean records (conditional-presence rule).

Dual-backend: both stores run against real uvicorn servers (NFR-004 equivalence
holds at the wire level too). RED-first until T018 lands the surface computation.
"""
from __future__ import annotations

import asyncio

from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client

from tests._e2eutil import http_server, as_json
from tests.helpers import build_skill_content


async def _surface_round_trip(base):
    async with streamable_http_client(f"{base}/mcp") as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # Seed a clean skill through the real two-phase flow.
            content = build_skill_content("wire-clean", "clean record", [],
                                          scope="global")
            p = as_json(await session.call_tool(
                "propose_skill_change",
                {"action": "create", "scope": "global",
                 "skill_id": "wire-clean", "content": content,
                 "reason": "e2e seed"}))
            assert p["ok"], p
            a = as_json(await session.call_tool(
                "apply_skill_change", {"proposal_id": p["proposal_id"]}))
            assert a["ok"], a

    # Seed the legacy dangling base out-of-band against the SAME store root.
    # ``http_server`` set the env via monkeypatch, so a fresh load_config() in
    # this process sees exactly the served store.
    from mcp_skills.config import load_config
    from mcp_skills.service import SkillsService
    from mcp_skills.store import make_backend
    from tests._dep_seed import legacy_base_content, store_raw_skill

    cfg = load_config()
    kind = "sqlite" if cfg.store == "sqlite" else "local"
    seed_svc = SkillsService(cfg, make_backend(cfg))
    legacy = legacy_base_content("global", "wire-legacy", ["ghost-wire"])
    store_raw_skill(seed_svc, kind, "global", "wire-legacy", legacy)

    # --- the wire query under test (fresh server would re-read env; reuse the
    # already-served one by querying through a SECOND session on ``base``).
    async with streamable_http_client(f"{base}/mcp") as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()

            results = as_json(await session.call_tool(
                "search_skills", {"scope": "global"}))
            by_name = {r["name"]: r for r in results}

            assert "wire-legacy" in by_name, (
                f"seeded legacy skill not visible on the wire: {list(by_name)}")
            rec = by_name["wire-legacy"]
            assert "unresolved_legacy_dependencies" in rec, (
                f"surface field missing over the wire: {rec!r}")
            assert rec["unresolved_legacy_dependencies"] == ["ghost-wire"], (
                f"surface content wrong over the wire: {rec!r}")

            # conditional-presence rule on a clean record.
            clean = by_name["wire-clean"]
            assert "unresolved_legacy_dependencies" not in clean, (
                f"clean record must NOT carry the key: {clean!r}")


def _run_kind(tmp_path, monkeypatch, kind):
    async def run():
        async with http_server(tmp_path / f"store-{kind}", monkeypatch,
                               kind=kind) as base:
            await _surface_round_trip(base)
    asyncio.run(run())


def test_legacy_surface_local_store(tmp_path, monkeypatch):
    """FR-023 surface round-trip on the local store family (NFR-004 wire leg)."""
    _run_kind(tmp_path, monkeypatch, "local")


def test_legacy_surface_sqlite_store(tmp_path, monkeypatch):
    """FR-023 surface round-trip on the sqlite store family (NFR-004 wire leg)."""
    _run_kind(tmp_path, monkeypatch, "sqlite")