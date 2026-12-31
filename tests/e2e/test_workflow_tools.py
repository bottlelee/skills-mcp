"""T024 — 004 workflow tools e2e over the REAL HTTP transports (``/mcp`` + ``/sse``).

FR-023 (spec L129) requires the three new tools to be available over every
transport from the one codebase with the EXISTING authentication semantics
(``MCP_SKILLS_HTTP_TOKEN`` Bearer, unauthenticated ``/health``) unchanged, and
to be exercised by end-to-end tests that start a REAL server over REAL ports
and drive BOTH ``/mcp`` and ``/sse`` with the REAL MCP SDK client (transport
never mocked). This module is the HTTP leg of that obligation (the stdio leg is
T025's); it rides the ``tests/_e2eutil.py`` real-uvicorn harness via the
ADDITIVE ``workflow_http_server`` helper (existing harness functions untouched
— SC-005: the pre-feature e2e suites stay UNMODIFIED and keep passing on the
extended harness; subset-style assertions throughout).

What is pinned here (wire truth, per the contract sources)
----------------------------------------------------------
- surface §1 (three-tool family registered through the existing
  ``_register_tool`` machinery; single-JSON envelope; no new resources):
  ``test_workflow_tools_listed_over_wire`` — the three names join the
  advertised tool set and their inputSchema properties match the wire params.
- SC-007 (server-only lifecycle: dispatch → session bind → state transition →
  metrics backfill → commit landing → fold query, NO direct ledger-file edits
  by the caller at any step) + US1-AS10 (no wire channel for ``event_id``/``at``
  — envelope identity is server-assigned; caller-smuggled envelope values are
  never authoritative): ``test_sc007_lifecycle_over_wire`` — the whole lifecycle
  over the wire, ledger-bytes truth, and the fold-query result shape
  (surface §2.2) with the FR-018 read-only byte-identity of the query path.
- gate-verdict §1/§3 (``workflow_parse_gate`` is a PURE function; ``ok: true``
  ALWAYS for in-bound input — a malformed verdict is a successful parse with a
  FAIL-equivalent RESULT; the ``isError`` channel is reserved for input-size
  refusal and internal faults): ``test_parse_gate_over_wire``.
- surface §3 + error-and-config §2.1 (error envelopes over the wire):
  ``test_error_envelopes_over_wire`` — boundary refusals (``VALIDATION_ERROR``
  two wordings, one round trip), service-layer typed refusals (``WORKFLOW_*``
  codes pass through ``_fail`` UNCHANGED over the wire; message names the
  offending field/line/value — FR-021 "service-layer refusals do not deform"),
  zero-write discipline on every refusal path, the [ASSUMPTION P5] missing-
  ledger EMPTY result (not an error), and the ``top_n`` 1..100 bound refusal.
- FR-023 auth clause (semantics UNCHANGED): ``test_workflow_tools_bearer_gated_
  mcp`` / ``_sse`` — the bearer gate still guards the transports, ``/health``
  stays open unauthenticated, and all three tools ride the gate identically.

POST-IMPL posture (RED-first waived per dispatch): the implementation landed
with T011/T015/T019; any failure observable here against the landed
implementation is a REAL implementation bug (report — do not paper over); a
failure against this file's own expectations is a test bug (iterate).

Normative sources (assertions encode these, nothing invented)
-------------------------------------------------------------
- spec.md — FR-023 (L129), SC-005 (L152), SC-006 (L155), SC-007 (L156),
  US1-AS10 (L32).
- contracts/workflow-surface-contracts.md — §1 (tool params + envelope),
  §2.1/§2.2 (query behavior + result shape), §3 (error catalog + zero-write
  discipline), §4 (``MCP_SKILLS_WORKFLOW_ROOT``), §6 (pre-feature e2e suites
  keep passing unmodified; new e2e coverage rides the same harness).
- contracts/gate-verdict-contract.md — §1 (256 KB bound → tool error),
  §2 (fail-closed rules), §3 (result shape; ``ok`` always true in-bound;
  ``isError`` reserved), §4 (reason-code catalog).
- contracts/ledger-contract.md — §2 (seven types), §3 (payload rules), §4
  (``at`` format), §7 (T17 pre-lock stat — ZERO creation).
- contracts/error-and-config-contracts.md — §2.1 (boundary ``VALIDATION_ERROR``
  wordings; pinned verbatim in tests/e2e/test_error_quality_wire.py — the two
  wording constants are duplicated here by the same design).
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import re
from contextlib import asynccontextmanager

import httpx
import pytest
from mcp.client.session import ClientSession
from mcp.client.sse import sse_client
from mcp.client.streamable_http import streamable_http_client

from mcp_skills.workflow.contract import EVENT_ID_RE, RUN_ID_RE

from tests._e2eutil import workflow_http_server, as_json, as_text

# --- contract-pinned constants ------------------------------------------------
# ``at`` format: UTC %Y-%m-%dT%H:%M:%SZ (ledger-contract §4; same pin as the
# US1 lifecycle matrix).
AT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

# Boundary code + wordings (error-and-config §2.1 / FR-021 D-10; duplicated
# verbatim from tests/e2e/test_error_quality_wire.py by the same design).
BOUNDARY_CODE = "VALIDATION_ERROR"
REQUIRED_WORDING = "required parameter '{name}' was not provided"
NULL_WORDING = "parameter '{name}' must not be null"

# Service-layer catalog codes (workflow-surface-contracts §3).
CODE_VALIDATION = "WORKFLOW_VALIDATION_ERROR"
CODE_NOT_FOUND = "WORKFLOW_NOT_FOUND"
CODE_ROOT_ESCAPE = "WORKFLOW_ROOT_ESCAPE"

# Bearer token for the auth-semantics legs (FR-023 unchanged-auth clause).
TOKEN = "t024-workflow-bearer"

# Feature identities under the isolated workflow root (FR-009 containment:
# relative feature paths resolve under the canonical root).
FEATURE = "specs/004-t024-wire"
NEVER_FEATURE = "specs/004-t024-never"      # never dispatched — P5 / T17 cases

# The transport matrix FR-023 pins for this task: /mcp AND /sse (the stdio leg
# is T025's). Both are driven with the real SDK client over real ports.
TRANSPORTS = ("mcp", "sse")

# A valid PASS gate report (gate-verdict §3 result shape; block terminal).
_PASS_REPORT = (
    "validator verdict\n```gate-json\n"
    + json.dumps({"gate": "PASS", "blocking": 0, "findings": []})
    + "\n```\n"
)


# ============================================================================
# Payload builders (data-model §1.1 valid shapes only — mirrored from the US1
# lifecycle matrix; this module's scope is the WIRE, not the payload matrix)
# ============================================================================

_FULL_TOKENS = {"input": 111, "output": 22, "reasoning": 3, "cache_read": 44}


def _dp(**over):
    """Valid ``run_dispatched`` payload (§1.1 row 1)."""
    p = {
        "skill": "/speckit.implement",
        "task_id": "T1",
        "round": 1,
        "anchor": {"artifacts": ["specs/004-t024-wire/plan.md"],
                   "summary": "wire lifecycle anchor"},
        "constitution_hash": "9a1b2c3d4e5f",
        "skill_version": "v20",
        "agent": "agent-wire",
        "model": "model-wire",
    }
    p.update(over)
    return p


def _sb(**over):
    """Valid ``session_bound`` payload (§1.1 row 2)."""
    p = {"session_id": "ses_wire1", "named": True, "title": "wire session"}
    p.update(over)
    return p


def _st(frm, to, trigger="gate adjudication", **over):
    """Valid ``state_transition`` payload (§1.1 row 3; trigger required,
    no value enum — the server MUST NOT invent one)."""
    p = {"from": frm, "to": to, "trigger": trigger}
    p.update(over)
    return p


def _mb(**over):
    """Valid ``metrics_backfilled`` payload (§1.1 row 4; full four-field tokens)."""
    p = {"session_id": "ses_wire1", "ended_at": "2026-12-31T12:34:56Z",
         "duration_s": 91, "tokens": dict(_FULL_TOKENS), "notes": ""}
    p.update(over)
    return p


def _cl(**over):
    """Valid ``commit_landed`` payload (§1.1 row 5)."""
    p = {"sha": "cafe1234"}
    p.update(over)
    return p


# ============================================================================
# Wire helpers
# ============================================================================

@asynccontextmanager
async def _wire_session(base, transport):
    """Initialized real MCP SDK ``ClientSession`` over the given transport.

    ``mcp`` → ``streamable_http_client`` (yields read/write/managers);
    ``sse`` → ``sse_client`` (legacy transport, yields read/write). Never
    mocked — same client classes the pre-feature suites drive.
    """
    if transport == "mcp":
        async with streamable_http_client(f"{base}/mcp") as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session
    elif transport == "sse":
        async with sse_client(f"{base}/sse") as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session
    else:  # pragma: no cover — guard
        raise AssertionError(f"unknown transport {transport!r}")


async def _record(session, feature, run_id, etype, payload, **smuggled):
    """One ``workflow_record_event`` call over the wire.

    ``smuggled`` carries EXTRA top-level call arguments (US1-AS10 probe: the
    wire has no channel for ``event_id``/``at`` — FastMCP's argument model /
    kwargs filter drops undeclared keys, so they never reach the service).
    """
    args = {"feature": feature, "run_id": run_id, "stage": "implement",
            "type": etype, "payload": payload}
    args.update(smuggled)
    return await session.call_tool("workflow_record_event", args)


def _tree_digest(root) -> dict:
    """relpath → sha256 of EVERY file under ``root`` (missing root ⇒ ``{}``).

    Whole-tree scan (the r065 smoke method T021 adopted): the zero-write
    observation surface for wire refusals and the read-only query guarantee.
    The flock lock file is an operational artifact with no content writes, so
    it participates stably.
    """
    if not root.exists():
        return {}
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*")) if p.is_file()
    }


def _expect_boundary_error(result, code, message):
    """FR-021/D-10 §2.1 boundary shape: ONE round trip, exact keys, isError."""
    raw = as_text(result)
    assert result.isError is True, f"boundary refusal must set isError: {raw!r}"
    payload = as_json(result)
    assert set(payload) == {"ok", "error", "message"}, raw
    assert payload["ok"] is False, raw
    assert payload["error"] == code, raw
    assert payload["message"] == message, raw


def _expect_typed_error(result, code, *needles):
    """Surface §3 typed refusal over the wire: isError + the three-key envelope
    with the catalog code, and the message naming every offending value
    (FR-021: service-layer refusals pass through ``_fail`` unchanged — the wire
    shows the SAME code + message the service raised, never a deformed copy).
    """
    raw = as_text(result)
    assert result.isError is True, f"typed refusal must set isError: {raw!r}"
    payload = as_json(result)
    assert set(payload) == {"ok", "error", "message"}, raw
    assert payload["ok"] is False, raw
    assert payload["error"] == code, raw
    for needle in needles:
        assert needle in payload["message"], (
            f"refusal message must name {needle!r}: {payload['message']!r}")


# ============================================================================
# 1. Tool surface over the wire (surface §1 — additive-safe subset assertions)
# ============================================================================

@pytest.mark.parametrize("transport", TRANSPORTS)
def test_workflow_tools_listed_over_wire(transport, tmp_path, monkeypatch):
    """All three workflow tools join the advertised tool set over BOTH
    transports, with the wire params of surface §1 in their inputSchema.
    Subset-style (``<=``) so the pre-feature surface stays untouched (SC-005);
    property NAMES are frozen for this feature's tools. ``required``-ness is
    deliberately NOT asserted: the FR-021/D-10 sentinel relaxation pins
    sentinel params as optional marker-default fields (disclosed mechanism)."""
    async def run():
        async with workflow_http_server(tmp_path, monkeypatch) as (base, _root):
            async with _wire_session(base, transport) as session:
                tools = await session.list_tools()
                names = {t.name for t in tools.tools}
                assert {"workflow_record_event", "workflow_parse_gate",
                        "workflow_query_metrics"} <= names
                by_name = {t.name: t for t in tools.tools}
                assert set(by_name["workflow_record_event"]
                           .inputSchema.get("properties", {})) == {
                    "feature", "run_id", "stage", "type", "payload"}
                assert set(by_name["workflow_parse_gate"]
                           .inputSchema.get("properties", {})) == {"report"}
                assert set(by_name["workflow_query_metrics"]
                           .inputSchema.get("properties", {})) == {
                    "feature", "top_n"}

    asyncio.run(run())


# ============================================================================
# 2. SC-007 lifecycle over the wire (server-only; US1-AS10 envelope truth)
# ============================================================================

@pytest.mark.parametrize("transport", TRANSPORTS)
def test_sc007_lifecycle_over_wire(transport, tmp_path, monkeypatch):
    """SC-007 (spec L156): the FULL run lifecycle — dispatch → session bind →
    state transition → metrics backfill → commit landing → fold query — using
    ONLY the new capabilities, with NO direct ledger-file editing by the caller
    at any step. Every step is one real tool call over the wire.

    US1-AS10 (spec L32) rides step 1: the dispatch carries caller-smuggled
    ``event_id``/``at`` top-level arguments — there is NO wire channel for them,
    so the response envelope must be SERVER-ASSIGNED (``e0001``, real clock),
    and no caller envelope value may appear in any response or in the ledger.

    The fold query (step terminus) pins surface §2.2's result shape and the
    FR-018 read-only guarantee (whole-tree byte-identity across the query).
    """
    async def run():
        async with workflow_http_server(tmp_path, monkeypatch) as (base, root):
            async with _wire_session(base, transport) as session:
                # --- 1. dispatch (creates the ledger — FR-011) ---------------
                res = await _record(session, FEATURE, "r001", "run_dispatched",
                                    _dp(), event_id="e9999",
                                    at="2020-01-01T00:00:00Z")
                assert not res.isError, res.content
                env1 = as_json(res)
                assert env1["ok"] is True and env1["appended"] is True
                assert env1["event_id"] == "e0001"   # server-assigned, NOT e9999
                assert env1["run_id"] == "r001"      # run identity echoed
                assert env1["stage"] == "implement"
                assert env1["type"] == "run_dispatched"
                assert AT_RE.match(env1["at"]), env1["at"]   # server clock
                raw1 = as_text(res)
                assert "e9999" not in raw1                    # US1-AS10
                assert "2020-01-01T00:00:00Z" not in raw1     # US1-AS10

                # --- 2–5. session bind → transition → backfill → commit ------
                res = await _record(session, FEATURE, "r001", "session_bound", _sb())
                assert not res.isError, res.content
                assert as_json(res)["event_id"] == "e0002"

                res = await _record(session, FEATURE, "r001", "state_transition",
                                    _st("pending", "running"))
                assert not res.isError, res.content
                assert as_json(res)["event_id"] == "e0003"

                res = await _record(session, FEATURE, "r001", "metrics_backfilled", _mb())
                assert not res.isError, res.content
                assert as_json(res)["event_id"] == "e0004"

                res = await _record(session, FEATURE, "r001", "commit_landed", _cl())
                assert not res.isError, res.content
                assert as_json(res)["event_id"] == "e0005"

                # --- lifecycle completes: running → verified (terminal) ------
                res = await _record(session, FEATURE, "r001", "state_transition",
                                    _st("running", "verified"))
                assert not res.isError, res.content
                assert as_json(res)["event_id"] == "e0006"

                # --- ledger truth: six lines, server-owned envelope ----------
                raw = (root / FEATURE / "events.jsonl").read_text(encoding="utf-8")
                assert "e9999" not in raw                    # no caller ids stored
                assert "2020-01-01T00:00:00Z" not in raw     # no caller stamps
                lines = [json.loads(ln) for ln in raw.splitlines() if ln.strip()]
                assert [ln["type"] for ln in lines] == [
                    "run_dispatched", "session_bound", "state_transition",
                    "metrics_backfilled", "commit_landed", "state_transition"]
                assert [ln["event_id"] for ln in lines] == [
                    f"e{i:04d}" for i in range(1, 7)]        # monotonic, unique
                assert all(EVENT_ID_RE.match(ln["event_id"])
                           and RUN_ID_RE.match(ln["run_id"]) for ln in lines)
                ats = [ln["at"] for ln in lines]
                assert all(AT_RE.match(a) for a in ats)
                assert ats == sorted(ats)                    # non-decreasing

                # --- 6. fold query (SC-007 terminus; strictly read-only) -----
                snap = _tree_digest(root)
                res = await session.call_tool("workflow_query_metrics",
                                              {"feature": FEATURE})
                assert not res.isError, res.content
                q = as_json(res)
                assert q["ok"] is True
                assert q["feature"] == FEATURE
                assert q["ledger_present"] is True
                assert q["unresolved"] == []                 # terminal run
                assert q["degraded_backfills"] == []
                assert q["warnings"] == []
                assert len(q["runs"]) == 1
                run0 = q["runs"][0]
                # identity + dispatch-side fields round-trip the fold
                assert run0["run_id"] == "r001"
                assert run0["stage"] == "implement"
                assert run0["task_id"] == "T1"
                assert run0["round"] == 1
                # fold semantics (surface §2.1 step 5 / data-model §7):
                # status = last state_transition.to; session from session_bound;
                # ended_at/duration_s/tokens from the last metrics_backfilled.
                assert run0["status"] == "verified"
                assert run0["session_id"] == "ses_wire1"
                assert run0["ended_at"] == "2026-12-31T12:34:56Z"
                assert run0["duration_s"] == 91
                assert run0["tokens"] == _FULL_TOKENS
                assert run0["backfill"] == "full"
                assert run0["last_event"]["event_id"] == "e0006"   # server id
                assert run0["last_event"]["type"] == "state_transition"
                assert run0["last_event"]["at"] == lines[5]["at"]
                # aggregates (surface §2.2): per-stage AND feature-wide
                for scope in (q["aggregates"]["by_stage"]["implement"],
                              q["aggregates"]["by_feature"]):
                    assert scope["runs"] == 1
                    assert scope["by_state"] == {"verified": 1}
                    assert scope["failure_rate"] == 0.0
                    assert scope["terminal_runs"] == 1
                    assert scope["tokens"] == _FULL_TOKENS
                    assert scope["duration_s"] == 91
                    assert scope["top_consumers"] == [
                        {"run_id": "r001", "token_sum_reported": 180}]
                # FR-018/US3-AS5: the query path byte-identical (whole tree)
                assert _tree_digest(root) == snap

    asyncio.run(run())


# ============================================================================
# 3. workflow_parse_gate over the wire (pure function; ok/valid split)
# ============================================================================

@pytest.mark.parametrize("transport", TRANSPORTS)
def test_parse_gate_over_wire(transport, tmp_path, monkeypatch):
    """gate-verdict §1/§3 over the wire: a valid PASS verdict; a malformed
    verdict that is a SUCCESSFUL parse with a FAIL-equivalent RESULT
    (``ok: true`` + ``valid: false`` — clients branch on ``valid``, never
    ``ok``; declared values are NEVER echoed as trusted); a missing-block
    report; and the ONE tool-error case — oversized input (> 256 KB) refused
    through the ``isError`` channel with ``WORKFLOW_VALIDATION_ERROR``. The
    parser touches NOTHING: whole-tree byte-identity across every call."""
    async def run():
        async with workflow_http_server(tmp_path, monkeypatch) as (base, root):
            snap = _tree_digest(root)          # root not even created (D-16)
            async with _wire_session(base, transport) as session:
                # 1. valid PASS verdict — full result shape (§3)
                res = await session.call_tool("workflow_parse_gate",
                                              {"report": _PASS_REPORT})
                assert not res.isError, res.content
                v = as_json(res)
                assert v["ok"] is True and v["valid"] is True
                assert v["gate"] == "PASS" and v["blocking"] == 0
                assert v["findings"] == []
                assert v["reason"] is None and v["reason_code"] is None
                assert v["raw_fragment"] is None and v["warnings"] == []

                # 2. FAIL-equivalent malformed verdict — arithmetic mismatch:
                #    gate PASS + blocking 2 + zero confirmed CRITICAL/HIGH.
                #    A SUCCESSFUL parse (ok true, NO isError) carrying a
                #    FAIL-equivalent RESULT (valid false); the declared
                #    gate/blocking values are suspect and never echoed.
                bad = {"gate": "PASS", "blocking": 2, "findings": []}
                res = await session.call_tool("workflow_parse_gate", {
                    "report": "r\n```gate-json\n" + json.dumps(bad) + "\n```\n"})
                assert not res.isError, res.content
                v = as_json(res)
                assert v["ok"] is True               # parse SUCCEEDED
                assert v["valid"] is False           # FAIL-equivalent RESULT
                assert v["gate"] is None and v["blocking"] is None
                assert v["reason_code"] == "BLOCKING_ARITHMETIC_MISMATCH"
                assert v["reason"]                   # human-readable, non-empty
                assert v["raw_fragment"]             # offending block embedded

                # 3. missing block — MISSING_BLOCK; raw_fragment null (no
                #    block exists to embed); still a successful parse
                res = await session.call_tool("workflow_parse_gate",
                                              {"report": "no verdict block here"})
                assert not res.isError, res.content
                v = as_json(res)
                assert v["ok"] is True and v["valid"] is False
                assert v["reason_code"] == "MISSING_BLOCK"
                assert v["raw_fragment"] is None

                # 4. oversized input — the tool's ERROR channel (§1 L11):
                #    typed refusal, NOT a verdict; refused before parsing.
                res = await session.call_tool("workflow_parse_gate",
                                              {"report": "x" * (256 * 1024 + 1)})
                assert res.isError is True
                v = as_json(res)
                assert set(v) == {"ok", "error", "message"}
                assert v["ok"] is False
                assert v["error"] == CODE_VALIDATION
                assert "GATE_REPORT_MAX_BYTES" in v["message"]

                # purity (gate-verdict §6): zero writes — nothing created,
                # nothing modified, root still absent
                assert _tree_digest(root) == snap

    asyncio.run(run())


# ============================================================================
# 4. Error envelopes + isError over the wire (surface §3 / §2.1)
# ============================================================================

@pytest.mark.parametrize("transport", TRANSPORTS)
def test_error_envelopes_over_wire(transport, tmp_path, monkeypatch):
    """The wire-visible error contract (FR-021), one server per transport:

    - BOUNDARY refusals (error-and-config §2.1): missing required param and
      explicit null each return the named ``VALIDATION_ERROR`` wording in ONE
      round trip with ``isError``;
    - SERVICE-LAYER typed refusals (surface §3): unknown event type, root
      escape, lifecycle event against a never-dispatched ledger (T17 ZERO
      creation), and the ``top_n`` 1..100 bound refusal — each with its catalog
      code and a message naming the offending value, passing through ``_fail``
      UNCHANGED over the wire (no deformation);
    - [ASSUMPTION P5] (surface §2.1 step 2): querying a feature whose ledger
      does not exist is an EMPTY RESULT (``ledger_present: false``), NOT an
      error;
    - zero-write discipline (surface §3 / FR-002): whole-tree byte-identity
      across every refusal;
    - pair-specific refusals, not a blanket block: the seeded feature still
      queries fine afterwards.
    """
    async def run():
        async with workflow_http_server(tmp_path, monkeypatch) as (base, root):
            async with _wire_session(base, transport) as session:
                # Seed a valid ledger over the wire (only run_dispatched
                # creates — FR-011); refusals then observe byte-identity.
                res = await _record(session, FEATURE, "r001", "run_dispatched", _dp())
                assert not res.isError, res.content
                snap = _tree_digest(root)

                # --- boundary refusals (§2.1 two wordings, one round trip) ---
                res = await session.call_tool("workflow_query_metrics", {})
                _expect_boundary_error(
                    res, BOUNDARY_CODE, REQUIRED_WORDING.format(name="feature"))

                res = await _record(session, FEATURE, "r001", None, _sb())
                _expect_boundary_error(
                    res, BOUNDARY_CODE, NULL_WORDING.format(name="type"))

                # --- service-layer typed refusals (surface §3) ---------------
                # unknown event type — names the offending value
                res = await _record(session, FEATURE, "r001", "task_closed", _sb())
                _expect_typed_error(res, CODE_VALIDATION, "task_closed")

                # containment escape — names the offending feature (FR-009;
                # refused at resolution, before ANY fs effect)
                res = await _record(session, "../../t024-outside", "r001",
                                    "run_dispatched", _dp())
                _expect_typed_error(res, CODE_ROOT_ESCAPE, "../../t024-outside")

                # lifecycle event against a never-dispatched ledger —
                # WORKFLOW_NOT_FOUND with T17 ZERO creation (no dir, no lock,
                # no ledger — pre-lock stat, §7 step 0)
                res = await _record(session, NEVER_FEATURE, "r001",
                                    "session_bound", _sb())
                _expect_typed_error(res, CODE_NOT_FOUND, NEVER_FEATURE)
                assert not (root / NEVER_FEATURE).exists()

                # top_n out of bound (1..100) — service/fold validation
                # (surface §2.2 L84), naming the offending value
                res = await session.call_tool("workflow_query_metrics",
                                              {"feature": FEATURE, "top_n": 101})
                _expect_typed_error(res, CODE_VALIDATION, "101")

                # --- P5: missing ledger is an EMPTY RESULT, not an error ----
                res = await session.call_tool("workflow_query_metrics",
                                              {"feature": NEVER_FEATURE})
                assert not res.isError, res.content
                q = as_json(res)
                assert q["ok"] is True
                assert q["feature"] == NEVER_FEATURE
                assert q["ledger_present"] is False
                assert q["runs"] == [] and q["unresolved"] == []
                assert q["aggregates"]["by_stage"] == {}
                agg = q["aggregates"]["by_feature"]
                assert agg["runs"] == 0
                assert agg["by_state"] == {}
                assert agg["failure_rate"] == 0.0     # no division (T19)
                assert agg["terminal_runs"] == 0
                assert agg["tokens"] == {"input": 0, "output": 0,
                                         "reasoning": 0, "cache_read": 0}
                assert agg["duration_s"] == 0
                assert agg["top_consumers"] == []

                # --- zero-write discipline over the wire ---------------------
                assert _tree_digest(root) == snap

                # pair-specific, not a blanket block: the seeded feature
                # still folds fine after every refusal above
                res = await session.call_tool("workflow_query_metrics",
                                              {"feature": FEATURE})
                assert not res.isError, res.content
                q = as_json(res)
                assert q["ok"] is True and q["ledger_present"] is True
                assert len(q["runs"]) == 1
                assert q["runs"][0]["status"] == "pending"   # dispatch only

    asyncio.run(run())


# ============================================================================
# 5. Auth semantics unchanged (FR-023: bearer gate + open /health)
# ============================================================================

def test_workflow_tools_bearer_gated_mcp(tmp_path, monkeypatch):
    """``MCP_SKILLS_HTTP_TOKEN`` semantics UNCHANGED with the workflow tools
    present: ``/mcp`` rejects unauthenticated traffic (401), ``/health`` stays
    open (200), and an authenticated session drives all three tools over the
    real streamable-HTTP wire. Mirrors test_sse.py's gate pins — additive,
    nothing weakened."""
    async def run():
        async with workflow_http_server(tmp_path, monkeypatch, token=TOKEN) as (base, _root):
            async with httpx.AsyncClient() as client:
                # /health is an open JSON probe (no auth configured) even when
                # a token IS set (container HEALTHCHECK obligation).
                health = await client.get(f"{base}/health")
                assert health.status_code == 200
                assert health.json() == {"status": "ok"}
                # The transport endpoints reject unauthenticated traffic.
                assert (await client.get(f"{base}/mcp")).status_code == 401
                assert (await client.get(f"{base}/sse")).status_code == 401

            # With the right bearer all three tools work over the wire.
            authed = httpx.AsyncClient(
                headers={"Authorization": f"Bearer {TOKEN}"})
            async with streamable_http_client(
                    f"{base}/mcp", http_client=authed) as (read, write, _):
                async with ClientSession(read, write) as session:
                    init = await session.initialize()
                    assert init.protocolVersion

                    res = await _record(session, FEATURE, "r001",
                                        "run_dispatched", _dp())
                    assert not res.isError, res.content
                    assert as_json(res)["appended"] is True

                    res = await session.call_tool("workflow_parse_gate",
                                                  {"report": _PASS_REPORT})
                    assert not res.isError, res.content
                    assert as_json(res)["valid"] is True

                    res = await session.call_tool("workflow_query_metrics",
                                                  {"feature": FEATURE})
                    assert not res.isError, res.content
                    q = as_json(res)
                    assert q["ok"] is True and q["ledger_present"] is True
                    assert len(q["runs"]) == 1

    asyncio.run(run())


def test_workflow_tools_bearer_gated_sse(tmp_path, monkeypatch):
    """Same auth-semantics pins on the LEGACY ``/sse`` transport: unauthenticated
    ``/sse`` 401, open ``/health``, and the three tools ride the bearer-gated
    legacy wire identically (FR-023: one codebase, every transport, unchanged
    auth)."""
    async def run():
        async with workflow_http_server(tmp_path, monkeypatch, token=TOKEN) as (base, _root):
            async with httpx.AsyncClient() as client:
                health = await client.get(f"{base}/health")
                assert health.status_code == 200
                assert health.json() == {"status": "ok"}
                assert (await client.get(f"{base}/sse")).status_code == 401
                assert (await client.get(f"{base}/mcp")).status_code == 401

            async with sse_client(f"{base}/sse",
                                  headers={"Authorization": f"Bearer {TOKEN}"}) as (read, write):
                async with ClientSession(read, write) as session:
                    init = await session.initialize()
                    assert init.protocolVersion

                    res = await _record(session, FEATURE, "r001",
                                        "run_dispatched", _dp())
                    assert not res.isError, res.content
                    env = as_json(res)
                    assert env["appended"] is True
                    assert env["event_id"] == "e0001"   # server-assigned

                    res = await session.call_tool("workflow_parse_gate",
                                                  {"report": _PASS_REPORT})
                    assert not res.isError, res.content
                    assert as_json(res)["valid"] is True

                    res = await session.call_tool("workflow_query_metrics",
                                                  {"feature": FEATURE})
                    assert not res.isError, res.content
                    q = as_json(res)
                    assert q["ok"] is True and q["ledger_present"] is True
                    assert len(q["runs"]) == 1

    asyncio.run(run())
