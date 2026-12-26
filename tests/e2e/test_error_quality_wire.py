"""T054 — FR-021/FR-022 (F9 / SC-009) wire spot-checks over real transports.

Plan §Testing-strategy item 1 assigns "sentinel-free tool errors over the wire"
to ``tests/e2e/`` with the REAL SDK client and REAL uvicorn ("Transport is never
mocked anywhere"); this module extends the ``tests/_e2eutil.py`` patterns (real
uvicorn over a real ephemeral loopback port, real MCP SDK client — imported
read-only here) to pin the two contract shapes VERBATIM:

* contracts/error-and-config-contracts.md §2.1 — every required-parameter
  omission/explicit-null case returns one round trip::

      {"ok": false, "error": "VALIDATION_ERROR",
       "message": "required parameter '<name>' was not provided"}   (omission)
      ...  "message": "parameter '<name>' must not be null"}        (explicit null)

* contracts/error-and-config-contracts.md §2.2 — forced internal fault::

      {"ok": false, "error": "INTERNAL_ERROR",
       "message": "<ExceptionTypeName> (internal details suppressed; see server logs)"}

  with no original message/traceback/internal path in any caller-visible field
  while the full traceback stays recoverable from SERVER LOGS ONLY. Spec Edge
  L154: omission and explicit null are one behavior class (named-parameter
  validation error, same code); plan D-10 pins the two distinct wordings above.

Coverage split vs ``tests/unit/test_tool_boundary_errors.py`` (same pinned
matrix constant is duplicated there by design — no shared-helper file may be
added within this task's allowed surfaces):

* FULL matrix on /mcp (streamable HTTP): all 8 required (tool, param) pairs ×
  {omission, explicit-null} = 16 cases — REQUIRED_PARAMS derived from the
  ``...``-sentinel param specs in server.py L256–279 at base HEAD 2465cfc;
* representative SPOT subset on /sse (legacy transport): one case per pinned
  wording × both registration families (sync _register_tool: propose action
  omission + reason null; async _register_write_tool: apply proposal_id
  omission + null);
* forced internal fault over /mcp with caplog as the in-process server-log
  capture (harness adjudication below);
* two happy-path two-phase legs (propose→apply) per transport as green-first
  fixture sanity AND as the post-T055/T056 regression that boundary changes do
  not break legitimate one-round-trip writes.

Fault-injection adjudication (disclosed): the forced-fault leg monkeypatches
``SkillsService.propose`` INSIDE THE TEST PROCESS before the server is built —
no src modification, restored by pytest. The harness is the in-process
``uvicorn_serve`` pattern (real uvicorn/real sockets/real SDK client — transport
never mocked), chosen over a subprocess because (a) fault injection needs a
handle on the service class and (b) SC-009 log-recoverability must read the
server's own logging in-test; caplog captures exactly that for an in-process
server. The subprocess modules (test_stdio/test_http_bind_*) keep ownership of
entrypoint-level surfaces; this module owns handler-behavior wire truth.

RED-first: at HEAD every matrix/spot/fault leg here is a designed red —
omission/null die in FastMCP/pydantic schema validation with raw
"Error executing tool …: 1 validation error…" text (verified empirically), not
the §2.1 shape ⇒ flipped by T055; the fault leg leaks ``"{type}: {e}"`` to the
caller and logs nothing ⇒ flipped by T056. The two happy-path legs are green at
HEAD and must stay green.
"""
from __future__ import annotations

import asyncio
import json
import logging

import pytest
from mcp.client.session import ClientSession
from mcp.client.sse import sse_client
from mcp.client.streamable_http import streamable_http_client

from mcp_skills.service import SkillsService

from tests._e2eutil import http_server, as_json, as_text
from tests.helpers import build_skill_content

# --- pinned contract constants (verbatim; duplicated from the unit module by
# design — see that module's docstring for the coupling note) ------------------
REQUIRED_WORDING = "required parameter '{name}' was not provided"
NULL_WORDING = "parameter '{name}' must not be null"
INTERNAL_MSG_TEMPLATE = "{type_name} (internal details suppressed; see server logs)"

# tool -> required params (derived from the `...` sentinel param specs in
# build_server, src/mcp_skills/server.py L256–279 at base HEAD 2465cfc)
REQUIRED_PARAMS: dict[str, tuple[str, ...]] = {
    "propose_skill_change": ("action", "scope", "reason"),
    "apply_skill_change": ("proposal_id",),
    "discard_proposal": ("proposal_id",),
    "record_skill_run": ("scope", "skill_id", "outcome"),
}

# Full matrix on /mcp; spot subset on /sse (both wordings × both families).
_MCP_CASES = [
    (tool, param, mode)
    for tool, params in REQUIRED_PARAMS.items()
    for param in params
    for mode in ("omission", "explicit-null")
]
_SSE_SPOT_CASES = [
    ("propose_skill_change", "action", "omission"),       # sync family, omission wording
    ("propose_skill_change", "reason", "explicit-null"),  # sync family, null wording
    ("apply_skill_change", "proposal_id", "omission"),    # write-tool family, omission
    ("apply_skill_change", "proposal_id", "explicit-null"),  # write-tool family, null
]


class _ForcedInternalFault(RuntimeError):
    """Injected internal fault with caller-visible leak bait baked in."""

    DETAIL = "t054-fault-detail secret=/srv/t054/internal.py line 42"

    def __init__(self) -> None:
        super().__init__(self.DETAIL)


def _raiser(*args, **kwargs):
    raise _ForcedInternalFault()


# --- assertion helpers ---------------------------------------------------------
def _expect_boundary_error(result, tool: str, param: str, mode: str) -> None:
    """Assert the §2.1 one-round-trip shape with per-case T055 attribution."""
    raw = as_text(result)
    expected_msg = (REQUIRED_WORDING.format(name=param) if mode == "omission"
                    else NULL_WORDING.format(name=param))
    try:
        payload = json.loads(raw)
    except ValueError:
        payload = None
    shape_ok = (
        result.isError is True
        and isinstance(payload, dict)
        and set(payload) == {"ok", "error", "message"}
        and payload.get("ok") is False
        and payload.get("error") == "VALIDATION_ERROR"
        and payload.get("message") == expected_msg
    )
    assert shape_ok, (
        f"[T055 flip target — D-10/§2.1 over the wire] {tool} with '{param}' {mode} "
        f"must return in ONE round trip {{\"ok\": false, \"error\": \"VALIDATION_ERROR\", "
        f"\"message\": \"{expected_msg}\"}}; observed isError={result.isError} raw={raw!r}"
    )
    # SC-009: no sentinel/placeholder token user-visible, ever.
    assert "..." not in raw, (
        f"[SC-009] placeholder token '...' leaked into the wire message for "
        f"{tool}::{param}::{mode}: {raw!r}"
    )


# --- full matrix on /mcp (designed reds → T055) --------------------------------
@pytest.mark.parametrize("tool,param,mode", _MCP_CASES,
                         ids=[f"{t}::{p}::{m}" for t, p, m in _MCP_CASES])
def test_wire_matrix_mcp(tool, param, mode, tmp_path, monkeypatch):
    async def run():
        async with http_server(tmp_path, monkeypatch) as base:
            async with streamable_http_client(f"{base}/mcp") as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    # Fill every OTHER required param so the §2.1 refusal — once
                    # T055 lands — can only name `param` regardless of ordering.
                    kwargs = {p: "x" for p in REQUIRED_PARAMS[tool] if p != param}
                    if mode == "explicit-null":
                        kwargs[param] = None
                    result = await session.call_tool(tool, kwargs)
                    _expect_boundary_error(result, tool, param, mode)

    asyncio.run(run())


# --- spot subset on /sse (designed reds → T055) --------------------------------
@pytest.mark.parametrize("tool,param,mode", _SSE_SPOT_CASES,
                         ids=[f"{t}::{p}::{m}" for t, p, m in _SSE_SPOT_CASES])
def test_wire_spot_sse(tool, param, mode, tmp_path, monkeypatch):
    async def run():
        async with http_server(tmp_path, monkeypatch) as base:
            async with sse_client(f"{base}/sse") as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    kwargs = {p: "x" for p in REQUIRED_PARAMS[tool] if p != param}
                    if mode == "explicit-null":
                        kwargs[param] = None
                    result = await session.call_tool(tool, kwargs)
                    _expect_boundary_error(result, tool, param, mode)

    asyncio.run(run())


# --- forced internal fault over the wire (designed red → T056) -----------------
def test_forced_fault_internal_error_wire_mcp(tmp_path, monkeypatch, caplog):
    """§2.2 shape + leak negatives on the wire; full traceback logs-only."""
    async def run():
        # In-process fault injection (adjudication in module docstring): patch
        # BEFORE http_server builds the server so the registered wrapper binds
        # the raising method. Restored by monkeypatch at test end.
        monkeypatch.setattr(SkillsService, "propose", _raiser)
        with caplog.at_level(logging.DEBUG):
            async with http_server(tmp_path, monkeypatch) as base:
                async with streamable_http_client(f"{base}/mcp") as (read, write, _):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        result = await session.call_tool("propose_skill_change", {
                            "action": "create", "scope": "global",
                            "skill_id": "svc-x", "content": "x", "reason": "r"})
                        raw = as_text(result)
                        expected_msg = INTERNAL_MSG_TEMPLATE.format(
                            type_name=_ForcedInternalFault.__name__)
                        try:
                            payload = json.loads(raw)
                        except ValueError:
                            payload = None
                        shape_ok = (
                            result.isError is True
                            and isinstance(payload, dict)
                            and set(payload) == {"ok", "error", "message"}
                            and payload.get("ok") is False
                            and payload.get("error") == "INTERNAL_ERROR"
                            and payload.get("message") == expected_msg
                        )
                        assert shape_ok, (
                            f"[T056 flip target — D-09/§2.2 over the wire] forced fault "
                            f"must return {{\"ok\": false, \"error\": \"INTERNAL_ERROR\", "
                            f"\"message\": \"{expected_msg}\"}}; observed isError="
                            f"{result.isError} raw={raw!r}"
                        )
                        for bait in (_ForcedInternalFault.DETAIL, "/srv/t054",
                                     "Traceback"):
                            assert bait not in raw, (
                                f"[T056 flip target — FR-022] internal detail {bait!r} "
                                f"leaked into the caller-visible wire response: {raw!r}"
                            )
                        # SC-009 recoverability: in-process harness ⇒ caplog IS the
                        # server log capture; the full traceback must live there.
                        assert "Traceback (most recent call last)" in caplog.text, (
                            "[T056 flip target — SC-009] no full traceback recoverable "
                            f"from server logs for the forced fault; captured="
                            f"{caplog.text!r}"
                        )
                        assert _ForcedInternalFault.DETAIL in caplog.text, (
                            "[T056 flip target — SC-009] original exception detail absent "
                            f"from server logs; captured={caplog.text!r}"
                        )

    asyncio.run(run())


# --- green-first happy-path legs (fixture sanity + post-flip regression) -------
def test_happy_path_two_phase_mcp_stays_ok(tmp_path, monkeypatch):
    """A legitimate propose→apply still completes in one round trip each."""
    content = build_skill_content("svc", "A service skill", ["ops"], scope="global")

    async def run():
        async with http_server(tmp_path, monkeypatch) as base:
            async with streamable_http_client(f"{base}/mcp") as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    propose = await session.call_tool("propose_skill_change", {
                        "action": "create", "scope": "global", "skill_id": "svc",
                        "content": content, "reason": "t054 happy path"})
                    assert not propose.isError, propose.content
                    pid = as_json(propose)["proposal_id"]
                    applied = await session.call_tool("apply_skill_change",
                                                      {"proposal_id": pid})
                    assert not applied.isError, applied.content
                    assert as_json(applied)["version"] == 1

    asyncio.run(run())


def test_happy_path_two_phase_sse_stays_ok(tmp_path, monkeypatch):
    """Same happy path over the legacy /sse transport."""
    content = build_skill_content("svc", "A service skill", ["ops"], scope="global")

    async def run():
        async with http_server(tmp_path, monkeypatch) as base:
            async with sse_client(f"{base}/sse") as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    propose = await session.call_tool("propose_skill_change", {
                        "action": "create", "scope": "global", "skill_id": "svc",
                        "content": content, "reason": "t054 happy path"})
                    assert not propose.isError, propose.content
                    pid = as_json(propose)["proposal_id"]
                    applied = await session.call_tool("apply_skill_change",
                                                      {"proposal_id": pid})
                    assert not applied.isError, applied.content
                    assert as_json(applied)["version"] == 1

    asyncio.run(run())