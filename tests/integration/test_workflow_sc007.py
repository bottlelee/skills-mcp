"""SC-007 server-only lifecycle integration matrix (004/T023).

What SC-007 means here (spec L156 — the soul of this file)
----------------------------------------------------------
"Server-only lifecycle: an integration scenario completes a full run
lifecycle (dispatch → session bind → state transition → metrics backfill
→ commit landing → fold query) using only the new capabilities, with no
direct ledger-file editing by the caller at any step." This matrix drives
the quickstart §6 walk (L85–L91) — the exact step sequence named in
tasks.md L142 — through the wired three-tool surface on a real
filesystem, under BOTH storage backends:

1. ``workflow_record_event(run_dispatched)``      — step 1 (creates ledger)
2. ``workflow_record_event(session_bound)``       — step 2
3. ``workflow_record_event(state_transition pending→running)`` — step 3
4. ``workflow_record_event(metrics_backfilled)``  — step 4 (FULL tokens)
5. ``workflow_record_event(state_transition running→verified)`` — step 5
6. ``workflow_record_event(commit_landed)``       — step 6
7. ``workflow_query_metrics``                     — step 7 (the fold query)

Every step's ledger mutation rides ``WorkflowService.record_event`` —
the REAL production service (``wsf`` fixture wires it exactly as
``build_server()`` does, T011, on the isolated tmp workflow root). The
final fold query rides ``WorkflowService.query_metrics`` (T019).

Zero direct ledger-file edits (SC-007's soul — the caller discipline)
----------------------------------------------------------------------
The test module NEVER opens ``events.jsonl`` for writing — at ANY step,
the only mutation channel is the tool surface (the same server-only
construction discipline r070 established for the T021 golden fixture,
this file's module sibling). File READS in the assertions are
observation of the server's own output, never edits (the T021
``_ledger_bytes``/raw-read precedent). Additional evidence that the
caller left no trace of its own: after the walk, the feature directory
carries EXACTLY the two contracted operational artifacts of data-model
§8 (``events.jsonl`` + ``.workflow-events.lock``) and every stored line
carries EXACTLY the six-key server envelope (``event_id``/``at``/
``run_id``/``stage``/``type``/``payload`` — ledger-contract §1 key
order) with the server-assigned ``event_id``/``at`` echoing the captured
registration responses.

Server-assigned envelopes only (US1-AS10 / FR-003)
--------------------------------------------------
The wire contract has NO channel for ``event_id``/``at`` (ledger-
contract §1 L15 / §4 L43): envelope identity is server-owned. Three
legs pinned here: (i) STRUCTURAL — the service method's parameter set
carries no envelope fields at all (the service-boundary leg; the
over-the-wire leg is T024's e2e surface); (ii) BEHAVIORAL — envelope
keys smuggled through the payload are refused as unknown keys
(§1 L13 strict validation: "unknown keys refused") with a typed
``WORKFLOW_VALIDATION_ERROR`` naming the key, zero writes; (iii) BYTE
— no caller envelope sentinel value appears anywhere in the ledger,
and every stored ``event_id``/``at`` is server-assigned (contract
format, strictly monotonic, echoing the responses).

Duplicate ``run_dispatched`` ⇒ existing record, ``appended:false``
------------------------------------------------------------------
tasks.md L142: a duplicate dispatch AT ANY POINT returns the existing
record with ``appended:false`` (FR-004 idempotency carriage; ledger-
contract §5 L51: identical payload ⇒ ``{ok:true, appended:false,
event_id/at = existing record's, duplicate: {key, existing_event_id,
divergent_fields: []}}``, zero lines appended). Proven at THREE points
of the lifecycle — immediately after dispatch, mid-lifecycle (run
``running``, after the metrics backfill), and after commit landing
(run ``verified``, terminal — the idempotency lookup precedes the
enforcement hooks, ledger-contract §7 step order, so the hit is
terminal-state-safe; the SC-002 replay domain) — each with
byte-identity of the ledger and the final query STILL showing
``verified``/``resolved:true`` (duplicates perturbed nothing).

Normative sources (assertions encode these, nothing invented)
-------------------------------------------------------------
- spec.md — SC-007 (L156), FR-001 (L98), FR-003 (L100), US1-AS1 (L23),
  US1-AS2 (L24), US1-AS10 (L32).
- contracts/ledger-contract.md — §1 L11–L15 (wire params; NO
  event_id/at channel; unknown payload keys refused), §4 L40–L43 (id
  derivation; caller envelope never authoritative), §5 L45–L54
  (idempotency keys + hit shape), §6 (typed refusal catalog), §7
  (serialization boundary step order), §8 (replay semantics).
- contracts/workflow-surface-contracts.md — §1 (tool params), §2.2
  (query result shape), §3 (WORKFLOW_* error catalog).
- data-model.md — §1.2 (success envelope keys), §7 (RunFoldedView
  fields), §8 (operational artifacts: events.jsonl +
  .workflow-events.lock — nothing else is ever written).
- quickstart.md — §6 (the SC-007 walk, step-for-step).
- tasks.md — L142 (T023 full text).

Dual-backend: every test rides the conftest ``workflow`` fixture (T002),
which reuses the ``backend`` fixture's env ⇒ every case runs under BOTH
``local`` and ``sqlite`` configs — FR-024 parity is proven by
construction, never assumed (the workflow package never imports
``store/``).
"""
from __future__ import annotations

import inspect
import json
import re

import pytest

from mcp_skills.config import load_config
from mcp_skills.service import ServiceError
from mcp_skills.workflow.contract import EVENT_ID_RE, RUN_ID_RE
from mcp_skills.workflow.service import WorkflowService

# Operational artifacts (ledger-contract §1/§9; data-model §8 — the ONLY
# two files the workflow tools ever write under a feature directory).
LEDGER_NAME = "events.jsonl"
LOCK_NAME = ".workflow-events.lock"

# ``at`` format: UTC %Y-%m-%dT%H:%M:%SZ (ledger-contract §4 L42).
AT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

# The exact six-key server envelope every stored line carries (§1 key
# order) — the "server-assigned envelopes only" byte-level pin.
LINE_KEYS = {"event_id", "at", "run_id", "stage", "type", "payload"}

# Catalog code (surface §3 — the unknown-payload-key refusal).
CODE_VALIDATION = "WORKFLOW_VALIDATION_ERROR"

# Caller envelope sentinels — must NEVER appear in the ledger bytes
# (US1-AS10: caller-supplied envelope values are not authoritative).
CALLER_EVENT_ID = "e9999"
CALLER_AT = "2020-01-01T00:00:00Z"

# Lifecycle identity (one run, one feature — quickstart §6).
FEATURE = "specs/004-sc007-lifecycle"
RUN_ID = "r001"
STAGE = "implement"
SESSION_ID = "ses_sc007"
TASK_ID = "t-sc007"

# FULL four-field OTel GenAI semconv tokens (data-model §1.1 row 4) —
# distinctive values so the fold pass-through is unambiguous (FR-019).
TOKENS = {"input": 1500, "output": 250, "reasoning": 75, "cache_read": 125}
TOKEN_SUM = 1950   # 1500 + 250 + 75 + 125 — the labeled top_consumer sum
ENDED_AT = "2026-12-31T15:00:00Z"
DURATION_S = 96


# ---------------------------------------------------------------------------
# Payload builders (data-model §1.1 authoritative table — valid shapes only)
# ---------------------------------------------------------------------------

def _dp(task_id=TASK_ID, round_=1):
    """Valid ``run_dispatched`` payload (§1.1 row 1)."""
    return {
        "skill": "/speckit.implement",
        "task_id": task_id,
        "round": round_,
        "anchor": {"artifacts": ["specs/004-mcp-workflow-tools/tasks.md"],
                   "summary": "SC-007 lifecycle run anchor"},
        "constitution_hash": "9a1b2c3d4e5f",
        "skill_version": "v20",
        "agent": "test-agent",
        "model": "test-model",
    }


def _sb():
    """Valid ``session_bound`` payload (§1.1 row 2)."""
    return {"session_id": SESSION_ID, "named": True, "title": "r001·implement"}


def _st(frm, to):
    """Valid ``state_transition`` payload (§1.1 row 3). ``trigger``: required
    non-empty str, NO value enum (FR-002 note; ledger-contract §3.1)."""
    return {"from": frm, "to": to, "trigger": "gate adjudication"}


def _mb():
    """Valid ``metrics_backfilled`` payload (§1.1 row 4) — FULL tokens (the
    SC-007 walk backfills complete consumption figures, FR-019 pass-through)."""
    return {"session_id": SESSION_ID, "ended_at": ENDED_AT,
            "duration_s": DURATION_S, "tokens": dict(TOKENS),
            "notes": "source_table=session_v2"}


def _cl():
    """Valid ``commit_landed`` payload (§1.1 row 5; [ASSUMPTION P10] —
    sha + anchor both present)."""
    return {"sha": "b7c8d9e0f1a2", "anchor": "implement stage checkpoint"}


# ---------------------------------------------------------------------------
# Helpers — the ONLY mutation channel is the tool surface
# ---------------------------------------------------------------------------

def _rec(service, feature, run_id, etype, payload, stage=STAGE):
    """One registration through the service — the ONLY ledger mutation
    channel this module uses at ANY step (SC-007 zero-direct-edit
    discipline). File reads elsewhere are observation, never edits."""
    return service.record_event(feature=feature, run_id=run_id, stage=stage,
                                type=etype, payload=payload)


def _ledger_bytes(root, feature):
    """READ-ONLY observation of the server's output (never an edit)."""
    path = root / feature / LEDGER_NAME
    return path.read_bytes() if path.exists() else None


def _parse_lines(raw):
    if raw is None:
        return []
    return [json.loads(line) for line in raw.decode("utf-8").splitlines()
            if line.strip()]


def _files_under(root):
    """Sorted relative paths of every FILE under the root — the data-model
    §8 artifact-observation surface (only run_dispatched may create the
    feature directory; only the ledger + lock are ever written)."""
    if not root.exists():
        return []
    return sorted(str(p.relative_to(root)) for p in root.rglob("*")
                  if p.is_file())


# ---------------------------------------------------------------------------
# Fixture — wired exactly as production (r070 server-only fixture style)
# ---------------------------------------------------------------------------

@pytest.fixture
def wsf(workflow):
    """``(WorkflowService, workflow_root)`` wired exactly as production does:
    T011 — ``build_server()`` constructs ``WorkflowService(config.
    workflow_root)``; the ``workflow`` fixture (T002) has already pointed
    ``MCP_SKILLS_WORKFLOW_ROOT`` at the isolated tmp root, and
    ``load_config()`` canonicalizes it once (T001/data-model §8 L158).
    Construction is side-effect-free (D-16 pin) — the root stays uncreated
    until the first ``run_dispatched`` append."""
    _service, _root = workflow
    return WorkflowService(load_config().workflow_root), workflow[0]


# ---------------------------------------------------------------------------
# The quickstart §6 walk — steps 1–6, every envelope self-validated
# ---------------------------------------------------------------------------

#: (step #, event type, expected event_id, payload kind) — the six
#: registrations of the quickstart §6 walk. The seventh step (the fold
#: query) carries no envelope; it runs after the sequence below.
WALK_STEPS = (
    (1, "run_dispatched", "e0001", "dispatch"),
    (2, "session_bound", "e0002", "bind"),
    (3, "state_transition", "e0003", "p2r"),
    (4, "metrics_backfilled", "e0004", "backfill"),
    (5, "state_transition", "e0005", "r2v"),
    (6, "commit_landed", "e0006", "commit"),
)


def _step_payload(kind):
    """The walk step's payload (data-model §1.1 valid shapes)."""
    if kind == "dispatch":
        return _dp()
    if kind == "bind":
        return _sb()
    if kind == "p2r":
        return _st("pending", "running")
    if kind == "backfill":
        return _mb()
    if kind == "r2v":
        return _st("running", "verified")
    return _cl()          # commit


def _run_walk(service, feature, stop_after=6, start_at=1):
    """Drive the quickstart §6 walk through the tool surface ONLY — the
    steps in ``[start_at, stop_after]``, resumable across calls (the
    duplicate-dispatch test walks the lifecycle in segments). Returns the
    list of captured registration envelopes (step 7 is the query, run
    separately by the caller). Every step self-validates its server-
    assigned envelope: ``ok:true`` + ``appended:true`` + the hand-derived
    serial ``event_id`` (FR-003 serial derivation over single-threaded
    appends is deterministic — the r070 golden-build self-validation
    method) + UTC ``at`` + no duplicate/warning noise on a clean ledger."""
    captured = []
    for step_no, etype, expected_id, kind in WALK_STEPS:
        if step_no < start_at or step_no > stop_after:
            continue
        res = _rec(service, feature, RUN_ID, etype, _step_payload(kind))
        assert res["ok"] is True and res["appended"] is True, (
            f"SC-007 walk step {step_no} ({etype}) refused: {res}")
        assert res["event_id"] == expected_id, (
            f"SC-007 walk self-validation: server-assigned event_id "
            f"{res['event_id']!r} != hand-derived {expected_id!r} — the "
            f"FR-003 serial id derivation deviated")
        assert AT_RE.match(res["at"]), f"step {step_no}: bad at {res['at']!r}"
        assert res["run_id"] == RUN_ID
        assert res["stage"] == STAGE
        assert res["type"] == etype
        assert res["duplicate"] is None        # clean ledger: no idempotency hit
        assert res["warnings"] == []           # clean ledger: no warning tokens
        captured.append(res)
    assert len(captured) == stop_after - start_at + 1
    return captured


def test_sc007_full_lifecycle_server_only(wsf):
    """SC-007 (spec L156) / quickstart §6: the FULL lifecycle — dispatch →
    session bind → pending→running → metrics backfill → running→verified →
    commit landing → fold query — driven through the three tools ONLY, zero
    direct ledger-file edits by the caller at any step. The final query
    shows ``verified``/``resolved:true`` with FULL token fields (all four
    values present, exact pass-through — FR-019), and ``events.jsonl``
    carries server-assigned envelopes ONLY (US1-AS10/FR-003): exactly six
    lines, each the six-key server envelope with the ``event_id``/``at``
    echoing the captured registration responses."""
    service, root = wsf

    # Fresh root — the caller owns NOTHING before step 1 (the fixture
    # deliberately leaves the root uncreated; D-16 hermeticity).
    assert _files_under(root) == []

    # Steps 1–6 — every mutation rides the tool surface; envelopes
    # self-validate (server-assigned serial ids e0001–e0006).
    captured = _run_walk(service, FEATURE)

    # Step 7 — the fold query (read-only; the third tool).
    res = service.query_metrics(feature=FEATURE)
    assert res["ok"] is True
    assert res["feature"] == FEATURE           # caller value echoed verbatim
    assert res["ledger_present"] is True
    assert res["warnings"] == []               # success ⇒ always empty (T019)

    # The final state — SC-007's named verdict fields.
    assert len(res["runs"]) == 1
    run = res["runs"][0]
    assert run["run_id"] == RUN_ID
    assert run["stage"] == STAGE
    assert run["status"] == "verified"         # last transition to=verified
    assert run["resolved"] is True             # verified ∈ TERMINAL_STATES
    assert run["session_id"] == SESSION_ID     # from session_bound
    assert run["ended_at"] == ENDED_AT         # from the backfill
    assert run["duration_s"] == DURATION_S
    # FULL token fields — all four present with exact values (pass-through,
    # no conversion — FR-019); the run is "full"-class, notes never leak.
    assert set(run["tokens"]) == {"input", "output", "reasoning", "cache_read"}
    assert run["tokens"] == TOKENS
    assert run["backfill"] == "full"
    assert run["notes"] is None
    assert run["task_id"] == TASK_ID
    assert run["round"] == 1
    # The lifecycle is resolved — nothing unresolved, nothing degraded.
    assert res["unresolved"] == []
    assert res["degraded_backfills"] == []

    # Aggregate sanity (one run, verified): counts + labeled top consumer.
    by_feature = res["aggregates"]["by_feature"]
    assert by_feature["runs"] == 1
    assert by_feature["by_state"] == {"verified": 1}
    assert by_feature["terminal_runs"] == 1
    assert by_feature["failure_rate"] == 0.0
    assert by_feature["tokens"] == TOKENS      # single-run pass-through
    assert by_feature["duration_s"] == DURATION_S
    assert by_feature["top_consumers"] == [
        {"run_id": RUN_ID, "token_sum_reported": TOKEN_SUM}]

    # --- The ledger bytes: server-assigned envelopes ONLY (US1-AS10) -------
    lines = _parse_lines(_ledger_bytes(root, FEATURE))
    assert len(lines) == 6                     # exactly the six walk steps
    assert [ln["type"] for ln in lines] == [
        "run_dispatched", "session_bound", "state_transition",
        "metrics_backfilled", "state_transition", "commit_landed"]

    for res_i, ln in zip(captured, lines):
        # (a) EXACTLY the six-key server envelope — no caller envelope key
        #     can hide anywhere (ledger-contract §1 key order).
        assert set(ln) == LINE_KEYS
        # (b) The stored envelope ECHOES the server's own response —
        #     envelope identity is server-assigned, not caller-carried.
        assert ln["event_id"] == res_i["event_id"]
        assert ln["at"] == res_i["at"]
        # (c) Contract-format envelope values (FR-003/FR-010).
        assert EVENT_ID_RE.match(ln["event_id"])
        assert RUN_ID_RE.match(ln["run_id"])
        assert AT_RE.match(ln["at"])

    # Monotonic, unique, well-formed ids across the whole walk (FR-003).
    ids = [ln["event_id"] for ln in lines]
    assert ids == ["e0001", "e0002", "e0003", "e0004", "e0005", "e0006"]

    # The caller left no trace of its own: the feature directory carries
    # EXACTLY the two contracted operational artifacts (data-model §8 —
    # events.jsonl + .workflow-events.lock; nothing else is ever written).
    assert _files_under(root) == [
        f"{FEATURE}/{LOCK_NAME}", f"{FEATURE}/{LEDGER_NAME}"]


# ---------------------------------------------------------------------------
# US1-AS10 — server-assigned envelopes only; no caller channel
# ---------------------------------------------------------------------------

def test_sc007_envelope_only_no_caller_channel(wsf):
    """US1-AS10 (spec L32) + FR-003 (L100) + ledger-contract §1 L15/§4 L43:
    the wire contract has NO channel for ``event_id``/``at`` — envelope
    identity is server-owned. Three legs: (i) STRUCTURAL — the service
    boundary's parameter set carries no envelope fields (the service-level
    leg of "no caller channel"; the over-the-wire leg is T024's e2e
    surface); (ii) BEHAVIORAL — envelope keys smuggled through the payload
    are REFUSED as unknown keys (§1 L13 strict validation) with a typed
    WORKFLOW_VALIDATION_ERROR naming the key, zero writes; (iii) BYTE — no
    caller envelope sentinel value appears anywhere in the ledger, and
    every stored envelope is server-assigned (contract format, strictly
    monotonic)."""
    service, root = wsf

    # (i) STRUCTURAL — the record_event boundary carries NO event_id/at
    #     parameter: a caller literally cannot address the envelope.
    params = set(inspect.signature(WorkflowService.record_event).parameters)
    params.discard("self")
    assert params == {"feature", "run_id", "stage", "type", "payload"}
    assert "event_id" not in params and "at" not in params

    # Step 1 — a valid dispatch lands with the server's own envelope.
    res1 = _rec(service, FEATURE, RUN_ID, "run_dispatched", _dp())
    assert res1["ok"] is True and res1["appended"] is True
    assert res1["event_id"] == "e0001"

    # (ii) BEHAVIORAL — envelope fields smuggled through the payload are
    #     refused as unknown keys, naming the offending key, zero writes.
    snap = _ledger_bytes(root, FEATURE)
    smuggled = {**_dp(task_id="t-smuggle"), "event_id": CALLER_EVENT_ID,
                "at": CALLER_AT}
    with pytest.raises(ServiceError) as excinfo:
        _rec(service, FEATURE, "r002", "run_dispatched", smuggled)
    assert excinfo.value.code == CODE_VALIDATION
    assert "event_id" in excinfo.value.message
    assert _ledger_bytes(root, FEATURE) == snap   # byte-identical — zero writes

    # (iii) BYTE — no caller envelope value anywhere in the ledger; every
    #     stored envelope is server-assigned (contract format + monotonic).
    raw = _ledger_bytes(root, FEATURE).decode("utf-8")
    assert CALLER_EVENT_ID not in raw
    assert CALLER_AT not in raw
    lines = _parse_lines(snap)
    assert len(lines) == 1
    assert lines[0]["event_id"] == "e0001"
    assert AT_RE.match(lines[0]["at"])


# ---------------------------------------------------------------------------
# Duplicate run_dispatched at ANY point ⇒ existing record, appended:false
# ---------------------------------------------------------------------------

def _assert_duplicate_hit(res, original, label):
    """The §5 L51 hit shape, pinned at every duplicate point: existing
    record returned, zero appends, no divergence noise, no warning noise."""
    assert res["ok"] is True, f"{label}: duplicate dispatch must not error"
    assert res["appended"] is False, f"{label}: appended must be False"
    # The envelope IS the existing record's (server-owned — FR-003).
    assert res["event_id"] == original["event_id"]
    assert res["at"] == original["at"]
    assert res["run_id"] == RUN_ID
    assert res["type"] == "run_dispatched"
    # The duplicate block (ledger-contract §5 L51 / data-model §1.2 L51).
    dup = res["duplicate"]
    assert dup is not None, f"{label}: duplicate block must be present"
    assert dup["key"] == [RUN_ID]              # run_dispatched → (run_id)
    assert dup["existing_event_id"] == original["event_id"]
    assert dup["divergent_fields"] == []       # identical payload ⇒ no divergence
    assert res["warnings"] == []               # clean ledger: no warning tokens


def test_sc007_duplicate_dispatch_any_point_existing_record(wsf):
    """tasks.md L142: a duplicate ``run_dispatched`` AT ANY POINT returns
    the existing record with ``appended:false`` (FR-004 idempotency
    carriage; ledger-contract §5 L51). Proven at THREE points of the
    quickstart §6 walk — immediately after dispatch (step 1), mid-
    lifecycle after the metrics backfill (run ``running``), and after
    commit landing (run ``verified``, TERMINAL — the idempotency lookup
    precedes the enforcement hooks, §7 step order, so the hit is
    terminal-state-safe; the SC-002 replay domain). At every point: the
    ledger stays byte-identical (zero lines appended), and the FINAL fold
    query still shows ``verified``/``resolved:true`` with full tokens —
    the duplicates perturbed nothing."""
    service, root = wsf

    # Step 1 — dispatch.
    captured = _run_walk(service, FEATURE, stop_after=1)
    original = captured[0]
    assert original["event_id"] == "e0001"

    # --- Point A: immediately after dispatch (the crash-resume replay
    #     shape — US1-AS2, spec L24). --------------------------------------
    snap = _ledger_bytes(root, FEATURE)
    _assert_duplicate_hit(_rec(service, FEATURE, RUN_ID, "run_dispatched",
                               _dp()), original, "point A (post-dispatch)")
    assert _ledger_bytes(root, FEATURE) == snap      # zero lines appended

    # --- Point B: mid-lifecycle — steps 2–4, then duplicate while the run
    #     is RUNNING (after the metrics backfill). --------------------------
    _run_walk(service, FEATURE, start_at=2, stop_after=4)
    snap = _ledger_bytes(root, FEATURE)
    _assert_duplicate_hit(_rec(service, FEATURE, RUN_ID, "run_dispatched",
                               _dp()), original, "point B (running)")
    assert _ledger_bytes(root, FEATURE) == snap

    # --- Point C: after commit landing — steps 5–6, then duplicate while
    #     the run is VERIFIED (terminal). The hit returns the existing
    #     record regardless of the terminal state (idempotency lookup
    #     precedes enforcement — §7; SC-002 replay semantics §8 L91). -----
    _run_walk(service, FEATURE, start_at=5, stop_after=6)
    snap = _ledger_bytes(root, FEATURE)
    _assert_duplicate_hit(_rec(service, FEATURE, RUN_ID, "run_dispatched",
                               _dp()), original, "point C (verified)")
    assert _ledger_bytes(root, FEATURE) == snap

    # The ledger survived all three duplicates byte-identically: exactly
    # the six walk lines, the seventh-plus ids never allocated (FR-003:
    # a hit appends NOTHING, so no id is consumed).
    lines = _parse_lines(_ledger_bytes(root, FEATURE))
    assert len(lines) == 6
    assert [ln["event_id"] for ln in lines] == [
        "e0001", "e0002", "e0003", "e0004", "e0005", "e0006"]

    # The FINAL fold query — unaffected: verified/resolved:true, full
    # tokens, still exactly one run, nothing unresolved.
    res = service.query_metrics(feature=FEATURE)
    assert res["ok"] is True
    assert len(res["runs"]) == 1
    run = res["runs"][0]
    assert run["status"] == "verified"
    assert run["resolved"] is True
    assert run["tokens"] == TOKENS             # all four fields, exact
    assert res["unresolved"] == []