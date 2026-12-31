"""RED integration matrix for the US1 ledger lifecycle (004/T007; US1-AS1–AS10).

RED discipline (hyperdrive rule 12a)
------------------------------------
``src/mcp_skills/workflow/service.py`` (T010) and ``src/mcp_skills/workflow/ledger.py``
(T009) do not exist until Wave E. The top-level import of
``mcp_skills.workflow.service`` below is the intended red: pytest fails
collection of this file with ``ModuleNotFoundError: No module named
'mcp_skills.workflow.service'`` — SUBMODULE-level (the ``workflow`` package
itself exists: T005 ``contract.py`` + T006 ``paths.py`` landed). That
collection error IS the T007 delivery evidence; T009/T010 implement these
modules to these tests and flip them green — the tests themselves are NOT
touched (RED-first contract: this file pins the acceptance surface, the
implementers only write ``service.py``/``ledger.py``).

Import-path pins (contract basis, with line numbers)
----------------------------------------------------
- plan.md L89 — ``service.py  # WorkflowService: 3 tool methods, error mapping,
  envelope shaping`` (Project Structure) ⇒ module ``mcp_skills.workflow.service``,
  class ``WorkflowService``.
- plan.md L82 — ``__init__.py  # exports WorkflowService`` (package-level export
  lands with T010; this file imports the SUBMODULE path so the collection error
  names the missing submodule precisely).
- tasks.md L87 (T010) — ``__init__(workflow_root)`` **side-effect-free**
  (D-16 hermeticity pin: construction creates NO directory, writes NO file,
  touches NO store; FR-011 creation happens only at ``run_dispatched`` append).
- contracts/ledger-contract.md §1 L9–L15 — wire params ``feature``, ``run_id``
  (str|null, required for all types EXCEPT ``run_dispatched`` where it may be
  omitted ⇒ auto-allocation §4), ``stage``, ``type``, ``payload``; L15: the wire
  contract has NO channel for ``event_id``/``at`` — envelope identity is
  server-owned (FR-003, US1-AS10).
- contracts/workflow-surface-contracts.md §1 L11 — same five params for
  ``workflow_record_event``.
- data-model.md §1.2 L34–L51 — the success envelope shape
  (``ok``/``appended``/``event_id``/``at``/``run_id``/``stage``/``type``/
  ``ledger``/``duplicate``/``warnings``); refusals raise
  ``mcp_skills.service.ServiceError`` carrying a catalog ``WORKFLOW_*`` code
  (surface-contracts §3 L88–L102; the codebase's single typed-error mechanism —
  cf. contract.py L20–L25 and the existing ``_wrap`` mapping in server.py).

Pinned public surface (T009/T010 implement exactly this)
--------------------------------------------------------
    class WorkflowService:
        def __init__(self, workflow_root): ...      # SIDE-EFFECT-FREE (D-16/T010)
        def record_event(self, feature, run_id, stage, type, payload) -> dict:
            # success ⇒ dict per data-model §1.2 (``ok`` True, ``appended``,
            #   ``event_id``, ``at``, ``run_id``, ``stage``, ``type``, ``ledger``,
            #   ``duplicate``, ``warnings``)
            # refusal ⇒ raises ServiceError(code, message); code ∈ the §3 catalog;
            #   message names the offending field/line/value (§3 L90)

Normative sources (assertions encode these, nothing invented)
-------------------------------------------------------------
- spec.md US1-AS1…AS10 (L23–L32), FR-001…FR-012 (L98–L109), SC-002 (L147),
  SC-003 (L150).
- contracts/ledger-contract.md §2 (enums; 14-value stage set), §3 (per-type
  payload rules), §4 (ID allocation — overflow fail-closed both directions),
  §5 (idempotency keys + divergence), §6 (enforcement rows), §7 (serialization
  boundary — pre-lock step 0 stat, in-boundary order: read → corrupt scan →
  idempotency lookup → enforcement hooks → id derivation → append), §8 (replay
  semantics — SC-002 domain), §9 (documented limits).
- data-model.md §1 (line schema), §1.1 (payload table), §2 (state machine —
  six legal transitions exhaustive), §3 (dep gate + attempt discipline,
  ``max(∅) := 0`` T18), §5 (SC-002 equivalence predicate — N1 LOCKED), §8
  (root/containment; ledger creation only via ``run_dispatched``).
- tasks.md L81 (T007 full text) + §Absorb R2-F1 (L33–L37): dispatch-side
  refusal residue is EXPECTED operational state — directory + lock file remain
  (NO rollback/unlink/rmdir compensation — explicitly forbidden, L36); a
  subsequent valid ``run_dispatched`` reuses the directory idempotently.
- tasks.md L24 (global rule 4): stage enum = the 14-value set.

Coverage map (tasks.md L81 requirement → test function)
--------------------------------------------------------
  US1-AS1   server-assigned envelope + monotonic ids/at (FR-003)
            → test_as1_server_envelope_and_first_write_creation
            → test_as1_event_ids_strictly_monotonic_and_at_nondecreasing
            → test_fr003_id_derivation_restart_safe
  US1-AS2   idempotent hit ``appended:false`` existing record (FR-004)
            → test_as2_idempotent_hit_returns_existing_record
  US1-AS3   malformed payload ⇒ typed refusal + byte-identical ledger (FR-002)
            → test_as3_malformed_payload_typed_refusal_byte_identical (12 cases)
  US1-AS4   terminal verified→failed refused; ledger still shows verified
            (FR-005, SC-003)
            → test_as4_terminal_immutability_matrix (3 terminals × 5 targets)
            → test_as4_caller_from_mismatch_refused
  US1-AS5   pending→verified skip refused (FR-005)
            → test_as5_pending_to_verified_skip_refused
            → test_state_transition_unknown_run_refused (SC-003)
            → test_lifecycle_unknown_run_refused_not_found
  US1-AS6   blocked_by unmet ⇒ WORKFLOW_DEP_UNMET naming each unmet task, zero
            writes; all-verified ⇒ registers (FR-006)
            → test_as6_dependency_gate
  US1-AS7   round discipline: round=max+1, cap 3, first-dispatch round=1 (T18),
            message distinguishes causes (FR-007)
            → test_as7_first_dispatch_round_must_be_one_t18
            → test_as7_redispatch_round_is_max_plus_one
            → test_as7_attempt_cap_exceeded_message_distinguishes_cause
            → test_as7_round_discipline_does_not_apply_to_stage_level_runs
  US1-AS9   containment refusals (FR-009)
            → test_as9_containment_refusal_zero_creation (3 families)
  US1-AS10  caller-supplied event_id/at never authoritative (FR-003)
            → test_as10_caller_envelope_never_authoritative
  first-write creation / T17 / FR-011
            → test_t17_non_dispatch_nonexistent_ledger_zero_creation (6 types)
            → test_fr011_empty_existing_file_is_valid_empty_ledger
            → test_ledger_migrated_one_time
  divergence (FR-004)
            → test_divergent_run_dispatched_hit_names_key_and_field
            → test_divergent_session_bound_hit_names_key_and_field
            → test_divergent_commit_landed_hit_names_key_and_field
  FR-001 all seven types register
            → test_fr001_all_seven_types_register
  FR-003/FR-010 overflow fail-closed both directions
            → test_fr003_event_id_overflow_fails_closed
            → test_fr010_run_id_overflow_fails_closed
  FR-012 bounds via the service
            → test_fr012_size_bounds_via_service
  SC-002    50-step mixed keyed+state_transition sequence, crash at step k,
            replay full sequence ⇒ data-model §5 equivalence predicate
            → test_sc002_crash_resume_replay_equivalence
  recovery_scan repeatability OUTSIDE the equivalence domain (ledger-contract
  §8 L93; P-t4 — dedicated test function in this module)
            → test_recovery_scan_legitimately_repeatable
  R2-F1     dispatch-side refusal residue observation point
            → test_r2f1_dispatch_refusal_residue_is_expected_operational_state
  D-16/T010 hermeticity pin
            → test_constructor_hermeticity_d16

FR coverage (tasks.md L81 names 11 FRs + 2 SCs — the dispatch summary's "12 FR"
is a miscount; the authoritative list is FR-001/002/003/004/005/006/007/009/
010/011/012 + SC-002/SC-003, matching the tasks.md L207–L218 coverage matrix):
all 11 land in the tests above; SC-003 via the AS4/AS5/unknown-run matrices;
SC-002 via the replay test.

Dual-backend: every test uses the conftest ``workflow`` fixture (T002), which
reuses the ``backend`` fixture's env ⇒ every case runs under BOTH ``local`` and
``sqlite`` configs — FR-024 parity is proven by construction, never assumed.

Direct-file-edit boundary (tasks.md L81: "no direct file edits except fixture
seeding"): all ledger state changes ride ``WorkflowService.record_event``.
The ONLY fixture-side fs seeding is scenario construction the service itself
cannot produce: (1) the overflow tests seed well-formed contract-format lines
carrying ids the service would never allocate (e9999/r999 — FR-003/FR-010
overflow needs them); (2) the empty-file test seeds a zero-byte ledger; (3) the
symlink-containment case seeds the symlink itself. Seeded lines are
well-formed (pass all three corrupt checks, data-model §6) so no corrupt-scan
interaction is introduced — N2 corrupt-line semantics belong to T022's matrix.
"""
from __future__ import annotations

import errno
import json
import re
from collections import Counter
from datetime import datetime

import pytest

from mcp_skills.config import load_config
from mcp_skills.service import ServiceError
from mcp_skills.workflow.service import WorkflowService  # noqa: F401  (RED-first import — intended collection error: ModuleNotFoundError at submodule level; T009/T010 land service.py + ledger.py)
from mcp_skills.workflow.contract import (
    EVENT_ID_RE,
    EVENT_TYPES,
    MAX_ATTEMPTS_PER_TASK,
    META_MAX_BYTES,
    RUN_ID_RE,
    WARNING_DUPLICATE_DIVERGENT,
)

# Operational artifacts (ledger-contract §1/§9; plan naming ledger #5/#6).
LEDGER_NAME = "events.jsonl"
LOCK_NAME = ".workflow-events.lock"

# ``at`` format: UTC %Y-%m-%dT%H:%M:%SZ (ledger-contract §4 L42; plan naming
# ledger #12).
AT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

# Catalog codes (workflow-surface-contracts.md §3 L88–L102) — literals are the
# machine-matchable contract; the three constants contract.py exports are
# imported above (zero-invention).
CODE_VALIDATION = "WORKFLOW_VALIDATION_ERROR"
CODE_NOT_FOUND = "WORKFLOW_NOT_FOUND"
CODE_STATE_CONFLICT = "WORKFLOW_STATE_CONFLICT"
CODE_DEP_UNMET = "WORKFLOW_DEP_UNMET"
CODE_ROUND_VIOLATION = "WORKFLOW_ROUND_VIOLATION"
CODE_ROOT_ESCAPE = "WORKFLOW_ROOT_ESCAPE"
CODE_ID_EXHAUSTED = "WORKFLOW_ID_EXHAUSTED"

# The five run states + terminals (data-model §2 L55; ledger-contract §2 L20).
_ALL_STATES = ("pending", "running", "verified", "failed", "cancelled")
_TERMINALS = ("verified", "failed", "cancelled")

# Non-dispatch types — the T17 pre-lock stat matrix (FR-011; §7 step 0).
_NON_DISPATCH_TYPES = sorted(EVENT_TYPES - {"run_dispatched"})


# ============================================================================
# Payload builders (data-model §1.1 authoritative table — valid shapes only;
# malformed variants are constructed per-case in the AS3 matrix)
# ============================================================================

def _dp(task_id="T1", round_=1, blocked_by=None, **over):
    """Valid ``run_dispatched`` payload (§1.1 row 1)."""
    p = {
        "skill": "/speckit.implement",
        "task_id": task_id,
        "round": round_,
        "anchor": {"artifacts": ["specs/004-mcp-workflow-tools/plan.md"],
                   "summary": "run anchor summary"},
        "constitution_hash": "9a1b2c3d4e5f",
        "skill_version": "v20",
        "agent": "agent-1",
        "model": "model-1",
    }
    if blocked_by is not None:
        p["blocked_by"] = blocked_by
    p.update(over)
    return p


def _sb(session_id="ses_1", named=True, title="run session", **over):
    """Valid ``session_bound`` payload (§1.1 row 2)."""
    p = {"session_id": session_id, "named": named, "title": title}
    p.update(over)
    return p


def _st(frm, to, trigger="gate adjudication", **over):
    """Valid ``state_transition`` payload (§1.1 row 3). ``trigger``: required
    non-empty str, NO value enum — the server MUST NOT invent one (FR-002
    note; ledger-contract §3.1)."""
    p = {"from": frm, "to": to, "trigger": trigger}
    p.update(over)
    return p


_FULL_TOKENS = {"input": 100, "output": 20, "reasoning": 5, "cache_read": 50}


def _mb(session_id="ses_1", ended_at="2026-12-31T10:00:00Z", duration_s=42,
        tokens=None, notes="", **over):
    """Valid ``metrics_backfilled`` payload (§1.1 row 4). ``tokens`` default =
    the full four-field OTel GenAI semconv object; pass ``tokens=None``
    explicitly for the degraded record (A8) — here only full-token records are
    registered (degraded-fold semantics are T021's territory)."""
    p = {"session_id": session_id, "ended_at": ended_at, "duration_s": duration_s,
         "tokens": dict(_FULL_TOKENS) if tokens is None else tokens, "notes": notes}
    p.update(over)
    return p


def _cl(sha=None, anchor=None, **over):
    """Valid ``commit_landed`` payload (§1.1 row 5; [ASSUMPTION P10]: at least
    one of sha/anchor, non-empty str)."""
    p = {}
    if sha is not None:
        p["sha"] = sha
    if anchor is not None:
        p["anchor"] = anchor
    p.update(over)
    return p


def _rs(findings=("finding-1",), **over):
    """Valid ``recovery_scan`` payload (§1.1 row 6)."""
    p = {"findings": list(findings)}
    p.update(over)
    return p


def _lm(source="legacy-runs.jsonl", rows=7, **over):
    """Valid ``ledger_migrated`` payload (§1.1 row 7)."""
    p = {"source": source, "rows": rows}
    p.update(over)
    return p


# ============================================================================
# Helpers
# ============================================================================

def _rec(service, feature, run_id, etype, payload, stage="implement"):
    """One registration through the service — the ONLY mutation channel this
    matrix uses (tasks.md L81: no direct file edits except fixture seeding)."""
    return service.record_event(feature=feature, run_id=run_id, stage=stage,
                                type=etype, payload=payload)


def _dispatch(service, feature, run_id, task_id="T1", round_=1, blocked_by=None):
    return _rec(service, feature, run_id, "run_dispatched",
                _dp(task_id=task_id, round_=round_, blocked_by=blocked_by))


def _transition(service, feature, run_id, frm, to, trigger="gate adjudication"):
    return _rec(service, feature, run_id, "state_transition", _st(frm, to, trigger))


def _ledger_bytes(root, feature):
    path = root / feature / LEDGER_NAME
    return path.read_bytes() if path.exists() else None


def _parse_lines(raw):
    if raw is None:
        return []
    return [json.loads(line) for line in raw.decode("utf-8").splitlines()
            if line.strip()]


def _files_under(root):
    """Sorted relative paths of everything under the root — the zero-creation
    observation surface (T17: no feature directory, no lock file, no ledger)."""
    if not root.exists():
        return []
    return sorted(str(p.relative_to(root)) for p in root.rglob("*"))


def _envelope_line(event_id, run_id, etype, payload, stage="implement"):
    """A well-formed contract-format ledger line for fixture seeding (passes
    all three corrupt checks — data-model §6). Used ONLY where the scenario
    needs ids the service would never allocate (overflow tests)."""
    return {"event_id": event_id, "at": "2026-12-31T00:00:00Z", "run_id": run_id,
            "stage": stage, "type": etype, "payload": payload}


def _seed_line(root, feature, line):
    fdir = root / feature
    fdir.mkdir(parents=True, exist_ok=True)
    with (fdir / LEDGER_NAME).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(line, ensure_ascii=False) + "\n")


def _fold(lines, run_id):
    """Independent per-run fold (data-model §7: status = last
    ``state_transition.to`` defaulting pending; session from
    ``session_bound``; ended_at/duration_s/tokens from the last
    ``metrics_backfilled`` — last wins). Used by the SC-002 equivalence check
    and the AS4 terminal-still-shows assertion."""
    status, session_id, ended_at, duration_s, tokens = "pending", None, None, None, None
    for ln in lines:
        if ln.get("run_id") != run_id:
            continue
        etype, payload = ln.get("type"), ln.get("payload") or {}
        if etype == "session_bound":
            session_id = payload.get("session_id")
        elif etype == "state_transition":
            status = payload.get("to")
        elif etype == "metrics_backfilled":
            ended_at = payload.get("ended_at")
            duration_s = payload.get("duration_s")
            tokens = payload.get("tokens")
    return {"status": status, "session_id": session_id, "ended_at": ended_at,
            "duration_s": duration_s, "tokens": tokens}


def _idempotency_key(line):
    """The four idempotency keys (ledger-contract §5 L47); None for unkeyed
    types (state_transition / recovery_scan / ledger_migrated)."""
    etype = line["type"]
    if etype == "run_dispatched":
        return (etype, line["run_id"])
    if etype == "session_bound":
        return (etype, line["run_id"])
    if etype == "metrics_backfilled":
        return (etype, line["run_id"], line["payload"]["session_id"])
    if etype == "commit_landed":
        return (etype, line["run_id"], line["stage"])
    return None


def _canon_identity(line):
    """Canonical identity per data-model §5.2 L113: keyed records by
    (idempotency key + type-specific payload); ``state_transition`` by
    (run_id, stage, from, to) — ALL modulo the server-owned envelope fields
    ``event_id``/``at`` (excluded here by construction — FR-003)."""
    etype = line["type"]
    if etype == "state_transition":
        return (etype, line["run_id"], line["stage"],
                line["payload"]["from"], line["payload"]["to"])
    return (_idempotency_key(line), json.dumps(line["payload"], sort_keys=True))


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def wsf(workflow):
    """``(WorkflowService, workflow_root)`` wired exactly as production does:
    T011 (tasks.md L88) — ``build_server()`` constructs
    ``WorkflowService(config.workflow_root)``; the ``workflow`` fixture (T002)
    has already pointed ``MCP_SKILLS_WORKFLOW_ROOT`` at the isolated tmp root,
    and ``load_config()`` canonicalizes it once (T001/data-model §8 L158).
    Construction is side-effect-free (D-16 pin) — the root stays uncreated
    until the first ``run_dispatched`` append."""
    _service, _root = workflow
    return WorkflowService(load_config().workflow_root), workflow[0]


# ============================================================================
# D-16 / T010 hermeticity pin
# ============================================================================

def test_constructor_hermeticity_d16(workflow):
    """D-16 (plan L192) + tasks.md L87 (T010): ``__init__(workflow_root)`` is
    side-effect-free — construction creates NO directory, writes NO file,
    touches NO store. The T002 fixture leaves the root uncreated precisely so
    this is observable."""
    root, _kind = workflow
    assert not root.exists()          # fixture: root deliberately uncreated
    WorkflowService(root)             # construction must be hermetic
    assert not root.exists()          # still nothing — no dir, no file, no store


# ============================================================================
# US1-AS1 — server-assigned envelope + first-write creation + monotonicity
# ============================================================================

def test_as1_server_envelope_and_first_write_creation(wsf):
    """US1-AS1 (spec L23): a valid ``run_dispatched`` appends exactly one line
    with a server-assigned monotonic ``event_id`` + UTC ``at``; the response
    carries the assigned id and run identity. Also pins FR-011's positive
    direction: the ledger file is CREATED by this dispatch (only
    ``run_dispatched`` may create it — data-model §8 L160)."""
    service, root = wsf
    feature = "specs/004-as1"
    assert _files_under(root) == []          # fresh root — nothing exists yet

    res = _dispatch(service, feature, "r001", task_id="T1", round_=1)

    assert res["ok"] is True
    assert res["appended"] is True
    assert res["event_id"] == "e0001"        # first append: next past highest (∅) — FR-003/§4
    assert AT_RE.match(res["at"])            # UTC %Y-%m-%dT%H:%M:%SZ (§4 L42)
    datetime.strptime(res["at"], "%Y-%m-%dT%H:%M:%SZ")   # real timestamp, not just shape
    assert res["run_id"] == "r001"           # response carries run identity
    assert res["stage"] == "implement"
    assert res["type"] == "run_dispatched"
    assert res["warnings"] == []             # clean ledger: no warning tokens (surface §3)
    assert res["duplicate"] is None          # data-model §1.2 L46

    # exactly one line, server-assigned envelope, payload round-trips
    raw = _ledger_bytes(root, feature)
    assert raw is not None                   # file created by the dispatch (FR-011)
    lines = _parse_lines(raw)
    assert len(lines) == 1
    line = lines[0]
    assert line["event_id"] == res["event_id"]
    assert line["at"] == res["at"]
    assert line["run_id"] == "r001"
    assert line["stage"] == "implement"
    assert line["type"] == "run_dispatched"
    assert line["payload"] == _dp(task_id="T1", round_=1)
    assert EVENT_ID_RE.match(line["event_id"])
    assert RUN_ID_RE.match(line["run_id"])


def test_as1_event_ids_strictly_monotonic_and_at_nondecreasing(wsf):
    """US1-AS1 (spec L23) + FR-003 (L100): ``event_id`` strictly monotonic
    across appends; ``at`` non-decreasing (second granularity — equal stamps
    within one second are contract-legal); every envelope well-formed."""
    service, root = wsf
    feature = "specs/004-monotonic"
    _dispatch(service, feature, "r001")
    _rec(service, feature, "r001", "session_bound", _sb())
    _transition(service, feature, "r001", "pending", "running")
    _rec(service, feature, "r001", "metrics_backfilled", _mb())

    lines = _parse_lines(_ledger_bytes(root, feature))
    ids = [ln["event_id"] for ln in lines]
    ats = [ln["at"] for ln in lines]
    assert ids == ["e0001", "e0002", "e0003", "e0004"]   # strictly increasing
    assert ats == sorted(ats)                            # non-decreasing
    assert all(AT_RE.match(a) for a in ats)
    assert all(EVENT_ID_RE.match(i) for i in ids)


def test_fr003_id_derivation_restart_safe(wsf):
    """FR-003 (L100): ``event_id`` allocation is derived from the authoritative
    ledger — monotonicity survives process restarts; ids are never reused or
    rewound. A fresh ``WorkflowService`` instance stands in for the restart
    (D-06: "never a process-local counter")."""
    service, root = wsf
    feature = "specs/004-restart"
    _dispatch(service, feature, "r001")               # e0001
    restarted = WorkflowService(load_config().workflow_root)
    res = _rec(restarted, feature, "r001", "session_bound", _sb())
    assert res["event_id"] == "e0002"                 # ledger-derived, not e0001


# ============================================================================
# US1-AS10 — caller-supplied envelope never authoritative (FR-003)
# ============================================================================

def test_as10_caller_envelope_never_authoritative(wsf):
    """US1-AS10 (spec L32) + ledger-contract §1 L15/L43: the wire contract has
    NO channel for ``event_id``/``at``; caller-supplied envelope values are
    never accepted as authoritative. Service-level substance: (i) stored
    envelopes are always server-assigned; (ii) envelope fields smuggled
    through the payload are refused as unknown keys (R10/[P7] — strict
    contract); (iii) no caller envelope value appears anywhere in the ledger."""
    service, root = wsf
    feature = "specs/004-as10"
    res = _dispatch(service, feature, "r001")
    assert res["event_id"] == "e0001"

    raw = _ledger_bytes(root, feature).decode("utf-8")
    assert "e9999" not in raw                          # (i) no caller ids stored
    assert "2020-01-01T00:00:00Z" not in raw           #     no caller timestamps stored
    lines = _parse_lines(_ledger_bytes(root, feature))
    assert lines[0]["event_id"] == "e0001"
    assert AT_RE.match(lines[0]["at"])

    # (ii) envelope fields in the payload ⇒ typed refusal naming the key
    snap = _ledger_bytes(root, feature)
    smuggled = {**_dp(task_id="T2"), "event_id": "e9999",
                "at": "2020-01-01T00:00:00Z"}
    with pytest.raises(ServiceError) as excinfo:
        _rec(service, feature, "r002", "run_dispatched", smuggled)
    assert excinfo.value.code == CODE_VALIDATION
    assert "event_id" in excinfo.value.message
    assert _ledger_bytes(root, feature) == snap        # byte-identical — zero writes

    # (iii) no caller envelope value anywhere in the ledger (quickstart §6)
    raw = _ledger_bytes(root, feature).decode("utf-8")
    assert "e9999" not in raw
    assert "2020-01-01T00:00:00Z" not in raw


# ============================================================================
# FR-001 — all seven contract types register
# ============================================================================

def test_fr001_all_seven_types_register(wsf):
    """FR-001 (L98): the registration capability appends events of all seven
    ledger-contract types. One lifecycle drives every type; each append
    succeeds with a fresh server-assigned envelope."""
    service, root = wsf
    feature = "specs/004-fr001"
    results = [
        _dispatch(service, feature, "r001"),
        _rec(service, feature, "r001", "session_bound", _sb()),
        _transition(service, feature, "r001", "pending", "running"),
        _rec(service, feature, "r001", "metrics_backfilled", _mb()),
        _rec(service, feature, "r001", "commit_landed", _cl(sha="cafe1234")),
        _rec(service, feature, "r001", "recovery_scan", _rs(("r001 pending",))),
        _rec(service, feature, "r001", "ledger_migrated", _lm()),
        _transition(service, feature, "r001", "running", "verified"),
    ]
    assert all(r["ok"] is True and r["appended"] is True for r in results)

    lines = _parse_lines(_ledger_bytes(root, feature))
    assert [ln["type"] for ln in lines] == [
        "run_dispatched", "session_bound", "state_transition",
        "metrics_backfilled", "commit_landed", "recovery_scan",
        "ledger_migrated", "state_transition"]
    ids = [ln["event_id"] for ln in lines]
    assert ids == ["e0001", "e0002", "e0003", "e0004", "e0005", "e0006",
                   "e0007", "e0008"]                # monotonic, unique, well-formed
    assert all(EVENT_ID_RE.match(i) for i in ids)


# ============================================================================
# US1-AS2 + divergence — idempotency (FR-004)
# ============================================================================

def test_as2_idempotent_hit_returns_existing_record(wsf):
    """US1-AS2 (spec L24) + FR-004 (L101): the same ``run_id`` registered
    twice ⇒ no line appended; the response identifies the existing record
    (``appended:false``, envelope = the existing record's, ``duplicate`` block
    with empty ``divergent_fields``)."""
    service, root = wsf
    feature = "specs/004-as2"
    res1 = _dispatch(service, feature, "r001")
    snap = _ledger_bytes(root, feature)

    res2 = _dispatch(service, feature, "r001")       # crash-resume replay

    assert res2["ok"] is True
    assert res2["appended"] is False
    assert res2["event_id"] == res1["event_id"]      # existing record's envelope (§5 L51)
    assert res2["at"] == res1["at"]
    assert res2["duplicate"] is not None
    assert res2["duplicate"]["existing_event_id"] == res1["event_id"]
    assert res2["duplicate"]["divergent_fields"] == []   # identical payload
    assert _ledger_bytes(root, feature) == snap      # zero lines appended
    assert len(_parse_lines(snap)) == 1


def _assert_divergent_hit(res, existing_event_id, field_name, key_token):
    """Shared divergence assertions (FR-004 L101; data-model §1.2 L51;
    surface §3 L109): existing record returned, zero appends, typed warning
    naming the idempotency key and the divergent field(s)."""
    assert res["ok"] is True
    assert res["appended"] is False
    assert res["event_id"] == existing_event_id      # existing record returned
    assert res["duplicate"] is not None
    divergent = res["duplicate"]["divergent_fields"]
    assert isinstance(divergent, list) and divergent   # non-empty (L52)
    warnings = [w for w in res["warnings"]
                if w.startswith(WARNING_DUPLICATE_DIVERGENT)]
    assert warnings, res["warnings"]                 # typed warning present
    assert key_token in warnings[0]                  # names the key
    assert field_name in warnings[0]                 # names the divergent field


def test_divergent_run_dispatched_hit_names_key_and_field(wsf):
    """FR-004 divergence on the ``run_dispatched`` key (run_id): stored record
    NEVER modified (append-only); divergence fail-visible, not silent."""
    service, root = wsf
    feature = "specs/004-div-dp"
    res1 = _rec(service, feature, "r001", "run_dispatched",
                _dp(task_id="T1", round_=1, skill="/speckit.implement"))
    snap = _ledger_bytes(root, feature)

    res2 = _rec(service, feature, "r001", "run_dispatched",
                _dp(task_id="T1", round_=1, skill="/speckit.implement#v2"))

    _assert_divergent_hit(res2, res1["event_id"], "skill", "r001")
    assert _ledger_bytes(root, feature) == snap      # zero appends


def test_divergent_session_bound_hit_names_key_and_field(wsf):
    """FR-004 divergence on the ``session_bound`` key (run_id): field ``title``."""
    service, root = wsf
    feature = "specs/004-div-sb"
    _dispatch(service, feature, "r001")
    res1 = _rec(service, feature, "r001", "session_bound",
                _sb(session_id="ses_1", title="first title"))
    snap = _ledger_bytes(root, feature)

    res2 = _rec(service, feature, "r001", "session_bound",
                _sb(session_id="ses_1", title="second title"))

    _assert_divergent_hit(res2, res1["event_id"], "title", "r001")
    assert _ledger_bytes(root, feature) == snap


def test_divergent_commit_landed_hit_names_key_and_field(wsf):
    """FR-004 divergence on the composite ``commit_landed`` key
    (run_id, stage): field ``sha``."""
    service, root = wsf
    feature = "specs/004-div-cl"
    _dispatch(service, feature, "r001")
    res1 = _rec(service, feature, "r001", "commit_landed", _cl(sha="aaa111"))
    snap = _ledger_bytes(root, feature)

    res2 = _rec(service, feature, "r001", "commit_landed", _cl(sha="bbb222"))

    _assert_divergent_hit(res2, res1["event_id"], "sha", "r001")
    assert _ledger_bytes(root, feature) == snap


# ============================================================================
# US1-AS3 — malformed payload ⇒ typed refusal + byte-identical ledger (FR-002)
# ============================================================================

# (case_id, record_event kwargs, substrings the refusal message MUST name)
_MALFORMED_CASES = [
    ("missing-required-key",
     dict(run_id="r001", stage="implement", type="session_bound",
          payload={k: v for k, v in _sb().items() if k != "session_id"}),
     ["session_id"]),
    ("wrong-type-round",
     dict(run_id="r002", stage="implement", type="run_dispatched",
          payload=_dp(task_id="T2", round_="1")),
     ["round"]),
    ("wrong-type-named",
     dict(run_id="r001", stage="implement", type="session_bound",
          payload=_sb(named="yes")),
     ["named"]),
    ("unknown-status-value",
     dict(run_id="r001", stage="implement", type="state_transition",
          payload=_st("pending", "shipped")),
     ["to", "shipped"]),
    ("unknown-stage",
     dict(run_id="r001", stage="deploy", type="state_transition",
          payload=_st("pending", "running")),
     ["deploy"]),
    ("unknown-type",
     dict(run_id="r001", stage="implement", type="task_closed",
          payload=_sb()),
     ["task_closed"]),
    ("missing-run-id",
     dict(run_id=None, stage="implement", type="session_bound",
          payload=_sb()),
     ["run_id"]),
    ("bad-run-id-format",
     dict(run_id="r1", stage="implement", type="session_bound",
          payload=_sb()),
     ["r1"]),
    ("oversized-free-text",
     dict(run_id="r001", stage="implement", type="metrics_backfilled",
          payload=_mb(notes="x" * (META_MAX_BYTES + 1))),
     ["notes"]),
    ("unknown-payload-key",
     dict(run_id="r002", stage="implement", type="run_dispatched",
          payload={**_dp(task_id="T2"), "bogus": 1}),
     ["bogus"]),
    ("missing-trigger",
     dict(run_id="r001", stage="implement", type="state_transition",
          payload={k: v for k, v in _st("pending", "running").items()
                   if k != "trigger"}),
     ["trigger"]),
    ("empty-trigger",
     dict(run_id="r001", stage="implement", type="state_transition",
          payload=_st("pending", "running", trigger="")),
     ["trigger"]),
]


@pytest.mark.parametrize("case_id,call,needles", _MALFORMED_CASES,
                         ids=[c[0] for c in _MALFORMED_CASES])
def test_as3_malformed_payload_typed_refusal_byte_identical(wsf, case_id,
                                                            call, needles):
    """US1-AS3 (spec L25) + FR-002 (L99): missing field / wrong type / unknown
    status / unknown stage (plus the adjacent validation family: unknown type,
    missing/bad run_id, unknown payload key, missing/empty trigger, oversized
    free-text — FR-012) ⇒ typed ``WORKFLOW_VALIDATION_ERROR`` naming the
    offending field/value (surface §3 L90/L94), and the ledger is
    BYTE-IDENTICAL to before (zero writes)."""
    service, root = wsf
    feature = "specs/004-as3"
    _dispatch(service, feature, "r001")            # seed a valid ledger via the service
    snap = _ledger_bytes(root, feature)

    with pytest.raises(ServiceError) as excinfo:
        service.record_event(feature=feature, **call)

    assert excinfo.value.code == CODE_VALIDATION
    for needle in needles:
        assert needle in excinfo.value.message
    assert _ledger_bytes(root, feature) == snap    # byte-identical


# ============================================================================
# US1-AS4 / US1-AS5 — state machine (FR-005, SC-003)
# ============================================================================

def _drive_to_terminal(service, root, feature, run_id, terminal):
    """Dispatch + legal transitions driving the run into ``terminal``."""
    _dispatch(service, feature, run_id, task_id="T-term")
    if terminal == "verified":
        _transition(service, feature, run_id, "pending", "running")
        _transition(service, feature, run_id, "running", "verified")
    elif terminal == "failed":
        _transition(service, feature, run_id, "pending", "failed")
    elif terminal == "cancelled":
        _transition(service, feature, run_id, "pending", "cancelled")
    else:  # pragma: no cover — guard
        raise AssertionError(terminal)


@pytest.mark.parametrize("terminal", _TERMINALS)
@pytest.mark.parametrize("target", _ALL_STATES)
def test_as4_terminal_immutability_matrix(wsf, terminal, target):
    """US1-AS4 (spec L26) + SC-003 (L150): every transition OUT of each
    terminal state (verified/failed/cancelled) — to ANY target — is refused
    with ``WORKFLOW_STATE_CONFLICT``, zero writes (ledger byte-identical), and
    the ledger still shows the terminal state as the last transition."""
    service, root = wsf
    feature = f"specs/004-as4-{terminal}"
    _drive_to_terminal(service, root, feature, "r001", terminal)
    snap = _ledger_bytes(root, feature)

    with pytest.raises(ServiceError) as excinfo:
        _transition(service, feature, "r001", terminal, target)

    assert excinfo.value.code == CODE_STATE_CONFLICT
    assert _ledger_bytes(root, feature) == snap     # zero writes (SC-003)
    lines = _parse_lines(_ledger_bytes(root, feature))
    assert _fold(lines, "r001")["status"] == terminal   # still shows terminal


def test_as4_caller_from_mismatch_refused(wsf):
    """FR-005 (L102) + §6 L60: caller-supplied ``from`` disagreeing with the
    FOLD-derived state ⇒ refusal (fail-closed stale-caller/corrupted-replay
    signal), zero writes. The pair (running→verified) is itself legal — the
    refusal is purely the derived-state mismatch (derived = verified)."""
    service, root = wsf
    feature = "specs/004-as4-mismatch"
    _drive_to_terminal(service, root, feature, "r001", "verified")
    snap = _ledger_bytes(root, feature)

    with pytest.raises(ServiceError) as excinfo:
        _transition(service, feature, "r001", "running", "verified")

    assert excinfo.value.code == CODE_STATE_CONFLICT
    assert _ledger_bytes(root, feature) == snap
    lines = _parse_lines(_ledger_bytes(root, feature))
    assert _fold(lines, "r001")["status"] == "verified"


def test_as5_pending_to_verified_skip_refused(wsf):
    """US1-AS5 (spec L27): pending→verified (skipping running) refused — only
    the six legal transitions are accepted; after the refusal the legal path
    still works (pair-specific refusal, not a blanket block)."""
    service, root = wsf
    feature = "specs/004-as5"
    _dispatch(service, feature, "r001")
    snap = _ledger_bytes(root, feature)

    with pytest.raises(ServiceError) as excinfo:
        _transition(service, feature, "r001", "pending", "verified")

    assert excinfo.value.code == CODE_STATE_CONFLICT
    assert _ledger_bytes(root, feature) == snap     # zero writes

    # the six legal transitions remain accepted (data-model §2 L72)
    assert _transition(service, feature, "r001", "pending", "running")["appended"] is True
    assert _transition(service, feature, "r001", "running", "verified")["appended"] is True


def test_state_transition_unknown_run_refused(wsf):
    """SC-003 (L150): a transition referencing an unknown run is refused.
    Code pin: ``WORKFLOW_STATE_CONFLICT`` — ledger-contract §6 L60's state-
    machine row explicitly lists "unknown run_id" (the specific row governs
    ``state_transition``; spec FR-005 L102 places unknown-run refusal under
    state-machine enforcement). The general run-existence row (§6 L64) governs
    the OTHER lifecycle types — pinned separately below."""
    service, root = wsf
    feature = "specs/004-st-unknown"
    _dispatch(service, feature, "r001")
    snap = _ledger_bytes(root, feature)

    with pytest.raises(ServiceError) as excinfo:
        _transition(service, feature, "r999", "pending", "running")

    assert excinfo.value.code == CODE_STATE_CONFLICT
    assert _ledger_bytes(root, feature) == snap


def test_lifecycle_unknown_run_refused_not_found(wsf):
    """§6 L64 (run-existence row): a non-dispatch lifecycle event referencing
    an unknown run_id ⇒ ``WORKFLOW_NOT_FOUND``, zero writes."""
    service, root = wsf
    feature = "specs/004-life-unknown"
    _dispatch(service, feature, "r001")
    snap = _ledger_bytes(root, feature)

    with pytest.raises(ServiceError) as excinfo:
        _rec(service, feature, "r999", "session_bound", _sb())

    assert excinfo.value.code == CODE_NOT_FOUND
    assert _ledger_bytes(root, feature) == snap


# ============================================================================
# US1-AS6 — dependency gate (FR-006)
# ============================================================================

def test_as6_dependency_gate(wsf):
    """US1-AS6 (spec L28) + FR-006 (L103) + data-model §3 L76: ``blocked_by``
    tasks lacking a verified run ⇒ ``WORKFLOW_DEP_UNMET`` naming EACH unmet
    task, zero writes (a task with no runs at all is NOT verified — edge
    case); once all blocked tasks are verified, the dispatch registers."""
    service, root = wsf
    feature = "specs/004-as6"
    _dispatch(service, feature, "r001", task_id="T-A", round_=1)
    snap = _ledger_bytes(root, feature)

    # single unmet dependency — named
    with pytest.raises(ServiceError) as excinfo:
        _dispatch(service, feature, "r002", task_id="T-B", round_=1,
                  blocked_by=["T-A"])
    assert excinfo.value.code == CODE_DEP_UNMET
    assert "T-A" in excinfo.value.message
    assert _ledger_bytes(root, feature) == snap

    # multiple unmet — EACH named; an unknown task is unverified too (§3 L76)
    with pytest.raises(ServiceError) as excinfo:
        _dispatch(service, feature, "r002", task_id="T-B", round_=1,
                  blocked_by=["T-X", "T-Y"])
    assert excinfo.value.code == CODE_DEP_UNMET
    assert "T-X" in excinfo.value.message
    assert "T-Y" in excinfo.value.message
    assert _ledger_bytes(root, feature) == snap

    # complete T-A: pending → running → verified
    _transition(service, feature, "r001", "pending", "running")
    _transition(service, feature, "r001", "running", "verified")

    # now the blocked dispatch registers normally (US1-AS6 second clause)
    res = _dispatch(service, feature, "r002", task_id="T-B", round_=1,
                    blocked_by=["T-A"])
    assert res["ok"] is True and res["appended"] is True
    assert res["run_id"] == "r002"


# ============================================================================
# US1-AS7 — round/attempt discipline (FR-007; T18; A10)
# ============================================================================

def test_as7_first_dispatch_round_must_be_one_t18(wsf):
    """T18 (data-model §3 L77): a task with NO existing rounds MUST carry
    round 1 (``max(∅) := 0``); any other first-round value is refused as
    round≠max+1. The message carries the max+1 cause (and NOT the cap cause —
    the two causes are distinguished, §6 L62)."""
    service, root = wsf
    feature = "specs/004-as7-t18"
    _dispatch(service, feature, "r001", task_id="T1", round_=1)   # first dispatch ok
    snap = _ledger_bytes(root, feature)

    with pytest.raises(ServiceError) as excinfo:
        _dispatch(service, feature, "r002", task_id="T9", round_=2)   # T9 has no rounds

    assert excinfo.value.code == CODE_ROUND_VIOLATION
    msg = excinfo.value.message.lower()
    assert "expected" in msg                     # round≠max+1 cause
    assert "cap" not in msg                      # NOT the cap cause (distinguished)
    assert _ledger_bytes(root, feature) == snap  # zero writes

    # the corrected first dispatch registers
    res = _dispatch(service, feature, "r002", task_id="T9", round_=1)
    assert res["ok"] is True and res["appended"] is True


def test_as7_redispatch_round_is_max_plus_one(wsf):
    """FR-007 (L104): a re-dispatch for an existing task MUST carry
    round = max(existing) + 1 — skipping is refused; max+1 through the cap is
    accepted."""
    service, root = wsf
    feature = "specs/004-as7-max"
    _dispatch(service, feature, "r001", task_id="T1", round_=1)
    snap = _ledger_bytes(root, feature)

    # round 3 when max is 1 ⇒ skipped ⇒ refused
    with pytest.raises(ServiceError) as excinfo:
        _dispatch(service, feature, "r002", task_id="T1", round_=3)
    assert excinfo.value.code == CODE_ROUND_VIOLATION
    assert _ledger_bytes(root, feature) == snap

    # round = max+1 ⇒ accepted, twice (through the cap)
    assert _dispatch(service, feature, "r002", task_id="T1",
                     round_=2)["appended"] is True
    assert _dispatch(service, feature, "r003", task_id="T1",
                     round_=3)["appended"] is True


def test_as7_attempt_cap_exceeded_message_distinguishes_cause(wsf):
    """FR-007 + §6 L62: round > MAX_ATTEMPTS_PER_TASK (constant 3 — A10, not a
    knob) is refused EVEN when it equals max+1; the message carries the
    cap-exceeded cause (distinguished from round≠max+1)."""
    service, root = wsf
    feature = "specs/004-as7-cap"
    for i in range(1, MAX_ATTEMPTS_PER_TASK + 1):          # rounds 1..3
        _dispatch(service, feature, f"r{i:03d}", task_id="T2", round_=i)
    snap = _ledger_bytes(root, feature)

    with pytest.raises(ServiceError) as excinfo:
        _dispatch(service, feature, "r004", task_id="T2",
                  round_=MAX_ATTEMPTS_PER_TASK + 1)        # 4 = max+1 BUT > cap

    assert excinfo.value.code == CODE_ROUND_VIOLATION
    assert "cap" in excinfo.value.message.lower()    # the cap cause, named
    assert _ledger_bytes(root, feature) == snap      # zero writes


def test_as7_round_discipline_does_not_apply_to_stage_level_runs(wsf):
    """ledger-contract §3.2 L31: ``task_id`` null = stage-level run — round
    discipline applies ONLY when non-null. Two stage-level runs coexist with
    arbitrary round values (no task identity ⇒ no max+1/cap enforcement)."""
    service, root = wsf
    feature = "specs/004-as7-null"
    res1 = _dispatch(service, feature, None, task_id=None, round_=1)
    assert res1["ok"] is True and res1["appended"] is True
    res2 = _dispatch(service, feature, None, task_id=None, round_=5)
    assert res2["ok"] is True and res2["appended"] is True     # no discipline for null task
    lines = _parse_lines(_ledger_bytes(root, feature))
    assert len(lines) == 2
    assert {ln["payload"]["task_id"] for ln in lines} == {None}


# ============================================================================
# US1-AS9 — containment (FR-009)
# ============================================================================

@pytest.mark.parametrize("family", ("traversal", "absolute", "symlink"))
def test_as9_containment_refusal_zero_creation(wsf, family):
    """US1-AS9 (spec L31) + FR-009 (L106): traversal / absolute escape /
    symlink escape ⇒ ``WORKFLOW_ROOT_ESCAPE`` and NO file created or modified
    — tested on the ``run_dispatched`` path (the strongest case: the path that
    WOULD create files). Canonical comparison (data-model §8 L159): the
    symlink case dies at realpath-then-compare even though the unresolved path
    sits lexically inside."""
    service, root = wsf

    if family == "traversal":
        feature = "../../as9-outside-traversal"
    elif family == "absolute":
        feature = str(root.parent / "as9-outside-absolute")
    else:  # symlink — seed the escape link (scenario construction)
        root.mkdir(parents=True, exist_ok=True)
        outside = root.parent / "as9-outside-symlink"
        outside.mkdir()
        (root / "linked").symlink_to(outside)
        feature = "linked"

    with pytest.raises(ServiceError) as excinfo:
        _dispatch(service, feature, None, task_id="T9", round_=1)

    assert excinfo.value.code == CODE_ROOT_ESCAPE
    if family == "symlink":
        assert list(outside.iterdir()) == []               # nothing created through the escape
        assert (root / "linked").is_symlink()              # seed intact
    else:
        assert _files_under(root) == []                    # nothing created under the root


# ============================================================================
# FR-011 — ledger creation discipline (T17 zero-creation; empty file; migrated)
# ============================================================================

_T17_PAYLOADS = {
    "session_bound": _sb(),
    "state_transition": _st("pending", "running"),
    "metrics_backfilled": _mb(),
    "commit_landed": _cl(sha="abc123"),
    "recovery_scan": _rs(("f1",)),
    "ledger_migrated": _lm(),
}


@pytest.mark.parametrize("etype", _NON_DISPATCH_TYPES)
def test_t17_non_dispatch_nonexistent_ledger_zero_creation(wsf, etype):
    """FR-011 (L108) + §6 L63 + §7 step 0 (T17): a NON-``run_dispatched``
    type against a nonexistent ledger ⇒ ``WORKFLOW_NOT_FOUND`` with ZERO
    creation — decided by the pre-lock stat: NO feature directory, NO lock
    file, NO ledger anywhere under the root."""
    service, root = wsf
    feature = "specs/004-t17"

    with pytest.raises(ServiceError) as excinfo:
        _rec(service, feature, "r001", etype, _T17_PAYLOADS[etype])

    assert excinfo.value.code == CODE_NOT_FOUND
    assert _files_under(root) == []     # no dir, no lock, no ledger — zero creation


def test_fr011_empty_existing_file_is_valid_empty_ledger(wsf):
    """FR-011 (L108): an EMPTY existing file is a valid empty ledger — it
    passes the pre-lock stat (it is NOT "nonexistent"); the refusal for a
    session_bound against it is the honest run-existence ``WORKFLOW_NOT_FOUND``,
    and the empty file stays untouched."""
    service, root = wsf
    feature = "specs/004-empty"
    fdir = root / feature
    fdir.mkdir(parents=True)
    (fdir / LEDGER_NAME).write_bytes(b"")          # fixture seeding: zero-byte ledger

    with pytest.raises(ServiceError) as excinfo:
        _rec(service, feature, "r001", "session_bound", _sb())

    assert excinfo.value.code == CODE_NOT_FOUND    # run-existence refusal (§6 L64)
    assert _ledger_bytes(root, feature) == b""     # still a valid empty ledger — untouched


def test_ledger_migrated_one_time(wsf):
    """FR-011 (L108) + §6 L65: ``ledger_migrated`` is one-time — the second
    registration is refused ``WORKFLOW_STATE_CONFLICT`` with zero writes."""
    service, root = wsf
    feature = "specs/004-migrated"
    _dispatch(service, feature, "r001")
    res = _rec(service, feature, "r001", "ledger_migrated", _lm())
    assert res["ok"] is True and res["appended"] is True
    snap = _ledger_bytes(root, feature)

    with pytest.raises(ServiceError) as excinfo:
        _rec(service, feature, "r001", "ledger_migrated", _lm())

    assert excinfo.value.code == CODE_STATE_CONFLICT
    assert _ledger_bytes(root, feature) == snap


# ============================================================================
# FR-010 — run_id allocation / honoring / overflow (both directions fail closed)
# ============================================================================

def test_fr010_run_id_allocation_and_honoring(wsf):
    """FR-010 (L107) + §4 L41: omitted ``run_id`` on ``run_dispatched`` ⇒
    auto-allocation (next unused, scan-derived); an explicit ``run_id`` is
    honored — and remains subject to FR-004 idempotency."""
    service, root = wsf
    feature = "specs/004-fr010"
    res1 = _dispatch(service, feature, None, task_id="T1")     # omitted ⇒ auto
    assert res1["ok"] is True and res1["appended"] is True
    assert res1["run_id"] == "r001"
    res2 = _dispatch(service, feature, None, task_id="T2")
    assert res2["run_id"] == "r002"                             # scan-derived, never reused
    res3 = _dispatch(service, feature, "r007", task_id="T3")    # explicit honored
    assert res3["run_id"] == "r007"
    lines = _parse_lines(_ledger_bytes(root, feature))
    assert lines[2]["run_id"] == "r007"                         # stored identity = honored id

    res4 = _dispatch(service, feature, "r007", task_id="T3")    # explicit id subject to FR-004
    assert res4["appended"] is False                            # identical payload ⇒ hit


def test_fr003_event_id_overflow_fails_closed(wsf):
    """FR-003 (L100) + §4 L40: next event_id past ``e9999`` ⇒
    ``WORKFLOW_ID_EXHAUSTED`` — fail closed, no wrapping, no format extension,
    zero writes. Seeded fixture line (well-formed) carries e9999 — an id the
    service would never allocate, hence fixture seeding (module docstring
    boundary note)."""
    service, root = wsf
    feature = "specs/004-ovf-event"
    _seed_line(root, feature, _envelope_line(
        "e9999", "r001", "run_dispatched", _dp(task_id="T-ovf")))
    snap = _ledger_bytes(root, feature)

    with pytest.raises(ServiceError) as excinfo:
        _rec(service, feature, "r001", "session_bound", _sb())

    assert excinfo.value.code == CODE_ID_EXHAUSTED
    assert _ledger_bytes(root, feature) == snap      # zero writes — fail closed


def test_fr010_run_id_overflow_fails_closed(wsf):
    """FR-010 (L107) + §4 L41: auto-allocation past ``r999`` ⇒
    ``WORKFLOW_ID_EXHAUSTED`` — fail closed, zero writes."""
    service, root = wsf
    feature = "specs/004-ovf-run"
    _seed_line(root, feature, _envelope_line(
        "e0001", "r999", "run_dispatched", _dp(task_id="T-ovf-r")))
    snap = _ledger_bytes(root, feature)

    with pytest.raises(ServiceError) as excinfo:
        _dispatch(service, feature, None, task_id="T-new", round_=1)   # auto ⇒ r999+1

    assert excinfo.value.code == CODE_ID_EXHAUSTED
    assert _ledger_bytes(root, feature) == snap


# ============================================================================
# FR-012 — size bounds through the service
# ============================================================================

def test_fr012_size_bounds_via_service(wsf):
    """FR-012 (L109) + D-14: free-text bounded at META_MAX_BYTES (2 KB,
    reused zero-invention) — exactly-at-bound accepted (the bound is ``>``);
    one byte over refused naming the field; zero writes on refusal."""
    service, root = wsf
    feature = "specs/004-fr012"
    _dispatch(service, feature, "r001")

    ok = _rec(service, feature, "r001", "metrics_backfilled",
              _mb(session_id="ses_1", notes="x" * META_MAX_BYTES))
    assert ok["ok"] is True and ok["appended"] is True     # exact bound accepted
    snap = _ledger_bytes(root, feature)                    # snapshot AFTER the accepted append

    with pytest.raises(ServiceError) as excinfo:
        _rec(service, feature, "r001", "metrics_backfilled",
             _mb(session_id="ses_2", notes="x" * (META_MAX_BYTES + 1)))
    assert excinfo.value.code == CODE_VALIDATION
    assert "notes" in excinfo.value.message
    assert _ledger_bytes(root, feature) == snap            # refusal wrote nothing


# ============================================================================
# recovery_scan — legitimately repeatable (ledger-contract §8 L93; P-t4)
# ============================================================================

def test_recovery_scan_legitimately_repeatable(wsf):
    """ledger-contract §8 L93: ``recovery_scan`` is legitimately repeatable —
    each registration appends a fresh well-formed event (findings reflect
    ledger state at scan time); EXCLUDED from the SC-002 equivalence domain.
    Keyed idempotency is untouched by repeated scans."""
    service, root = wsf
    feature = "specs/004-rscan"
    _dispatch(service, feature, "r001")

    res1 = _rec(service, feature, "r001", "recovery_scan", _rs(("r001 pending",)))
    assert res1["ok"] is True and res1["appended"] is True
    res2 = _rec(service, feature, "r001", "recovery_scan",
                _rs(("r001 pending", "r002 not seen yet")))
    assert res2["ok"] is True and res2["appended"] is True     # fresh line appended
    assert res2["event_id"] != res1["event_id"]                # each append gets its own id

    lines = _parse_lines(_ledger_bytes(root, feature))
    scans = [ln for ln in lines if ln["type"] == "recovery_scan"]
    assert len(scans) == 2
    for scan in scans:
        assert EVENT_ID_RE.match(scan["event_id"])
        assert AT_RE.match(scan["at"])
        assert RUN_ID_RE.match(scan["run_id"])

    # keyed idempotency untouched by the repeated scans
    res3 = _dispatch(service, feature, "r001")                 # identical payload ⇒ hit
    assert res3["appended"] is False


# ============================================================================
# R2-F1 — dispatch-side refusal residue is EXPECTED operational state
# (tasks.md §Absorb L33–L37; T009 implementation rule L86)
# ============================================================================

def test_r2f1_dispatch_refusal_residue_is_expected_operational_state(wsf):
    """R2-F1 observation point (tasks.md L37 test obligation) — a
    ``run_dispatched`` refused IN-BOUNDARY (fold-dependent dep gate) on a
    FRESH directory:
      (a) directory + lock residue EXISTS — expected operational state
          (mkdir + lock acquisition precede the in-boundary refusal,
          ledger-contract §7);
      (b) NO rollback was attempted — the files REMAIN (no unlink/rmdir
          compensation; explicitly forbidden — tasks.md L36: the unlink race
          is more dangerous than the harmless residue);
      (c) a subsequent VALID ``run_dispatched`` reuses the directory
          idempotently and succeeds."""
    service, root = wsf
    feature = "specs/004-r2f1"
    fdir = root / feature
    assert not fdir.exists()                     # fresh directory

    # in-boundary refusal: blocked_by unmet (fold-dependent dep gate runs
    # INSIDE the serialization boundary — D-09)
    with pytest.raises(ServiceError) as excinfo:
        _dispatch(service, feature, None, task_id="T2", round_=1,
                  blocked_by=["T-NEVER-VERIFIED"])
    assert excinfo.value.code == CODE_DEP_UNMET
    assert "T-NEVER-VERIFIED" in excinfo.value.message

    # (a) residue EXISTS — expected operational state
    assert fdir.is_dir()
    assert (fdir / LOCK_NAME).is_file()
    assert not (fdir / LEDGER_NAME).is_file()    # zero ledger lines — refusal precedes any append

    # (b) NO rollback attempted — the files REMAIN (persistence IS the
    #     no-rollback assertion; a rollback would have removed them)
    assert fdir.is_dir()
    assert (fdir / LOCK_NAME).is_file()

    # (c) subsequent valid registration reuses the directory idempotently
    res = _dispatch(service, feature, "r001", task_id="T1", round_=1)
    assert res["ok"] is True and res["appended"] is True
    assert (fdir / LEDGER_NAME).is_file()        # same directory — reused, ledger now exists


# ============================================================================
# SC-002 — crash-resume replay equivalence (N1 domain; data-model §5)
# ============================================================================

def _sc002_sequence():
    """The 50-step mixed keyed + ``state_transition`` sequence (SC-002 L147;
    N1 domain — data-model §5 L110: keyed types + state_transition ONLY;
    recovery_scan/ledger_migrated excluded). 8 full task lifecycles (6 steps
    each = 48) + run r009's dispatch+bind (2) = 50. Every ``run_dispatched``
    carries an EXPLICIT ``run_id`` — replay determinism requires it (an
    auto-allocated id would diverge on replay; FR-010 honors explicit ids)."""
    steps = []
    for i in range(1, 9):                                    # tasks T1..T8
        rid = f"r{i:03d}"
        sid = f"ses_{i:03d}"
        steps.extend([
            ("run_dispatched", rid, _dp(task_id=f"T{i}", round_=1)),
            ("session_bound", rid, _sb(session_id=sid)),
            ("state_transition", rid, _st("pending", "running",
                                          trigger="dispatch acknowledged")),
            ("metrics_backfilled", rid,
             _mb(session_id=sid, ended_at=f"2026-12-31T10:{i:02d}:00Z",
                 duration_s=100 + i)),
            ("state_transition", rid, _st("running", "verified",
                                          trigger="gate PASS")),
            ("commit_landed", rid, _cl(sha=f"deadbeef{i:03d}")),
        ])
    steps.extend([                                            # run r009: dispatch + bind only
        ("run_dispatched", "r009", _dp(task_id="T9", round_=1)),
        ("session_bound", "r009", _sb(session_id="ses_009")),
    ])
    assert len(steps) == 50
    return steps


def test_sc002_crash_resume_replay_equivalence(wsf):
    """SC-002 (L147) + data-model §5 (N1 LOCKED): a 50-step mixed sequence
    registered into feature A uninterrupted; feature B registers steps[:k]
    then CRASHES; the FULL sequence is replayed through the same tools. The
    replayed ledger B ≡ A under the §5 predicate:
      §5.1 per-run fold state identical (status/session/ended_at/duration_s/tokens);
      §5.2 canonical-identity multiset identical (keyed by idempotency key +
           payload; state_transition by (run_id, stage, from, to); MODULO
           server-owned event_id/at — FR-003);
      §5.3 zero duplicate keyed lines (line count per idempotency key = 1);
      §5.4 equal line counts.
    Response-level behavior (NOT part of the predicate — §5 L116): keyed
    replays below k return the existing record (appended:false — the SC-002
    "100% of repeat registrations" clause); replayed state_transitions below k
    refuse WORKFLOW_STATE_CONFLICT (state already moved — §8 L92); everything
    at/above k appends fresh (the crash prevented it)."""
    service, root = wsf
    feat_a = "specs/004-sc002-a"
    feat_b = "specs/004-sc002-b"
    steps = _sc002_sequence()
    k = 30                                       # crash after step 30 (5 full lifecycles done)

    # A: uninterrupted full sequence — every step appends
    for etype, rid, payload in steps:
        res = _rec(service, feat_a, rid, etype, payload)
        assert res["ok"] is True and res["appended"] is True

    # B: crash at step k — only steps[:k] registered
    for etype, rid, payload in steps[:k]:
        res = _rec(service, feat_b, rid, etype, payload)
        assert res["ok"] is True and res["appended"] is True
    assert len(_parse_lines(_ledger_bytes(root, feat_b))) == k

    # replay the FULL sequence through the same tools (crash-resume)
    for idx, (etype, rid, payload) in enumerate(steps):
        if etype == "state_transition" and idx < k:
            with pytest.raises(ServiceError) as excinfo:
                _rec(service, feat_b, rid, etype, payload)
            assert excinfo.value.code == CODE_STATE_CONFLICT   # state already moved (§8 L92)
        else:
            res = _rec(service, feat_b, rid, etype, payload)
            assert res["ok"] is True
            if idx < k:
                assert res["appended"] is False                # keyed idempotency hit
                assert res["duplicate"] is not None            # existing record returned
                assert res["duplicate"]["divergent_fields"] == []   # identical payload
            else:
                assert res["appended"] is True                 # crash prevented it — fresh append

    # ---- §5 equivalence predicate ----
    a_lines = _parse_lines(_ledger_bytes(root, feat_a))
    b_lines = _parse_lines(_ledger_bytes(root, feat_b))

    # §5.4 equal line counts
    assert len(a_lines) == 50
    assert len(b_lines) == 50

    # §5.1 per-run fold state identical
    run_ids = sorted({ln["run_id"] for ln in a_lines})
    assert run_ids == sorted({ln["run_id"] for ln in b_lines})
    for rid in run_ids:
        assert _fold(a_lines, rid) == _fold(b_lines, rid)

    # §5.2 canonical-identity multiset identical (modulo event_id/at — excluded
    # from _canon_identity by construction)
    assert Counter(_canon_identity(ln) for ln in a_lines) == \
        Counter(_canon_identity(ln) for ln in b_lines)

    # §5.3 zero duplicate keyed lines (per idempotency key, line count = 1)
    for lines in (a_lines, b_lines):
        keyed = Counter(k for k in (_idempotency_key(ln) for ln in lines) if k)
        for key, count in keyed.items():
            assert count == 1, f"duplicate keyed line for {key}"

# ============================================================================
# T24 findings — r088 A5 fix batch (post-delivery; RED-first per dispatch)
# ============================================================================

def test_t24_f1_trailing_newline_run_id_refused_at_wire(wsf):
    """T24/F1 (caller-side leg, third anchor beyond the two _classify_line
    anchors): a caller-supplied run_id carrying a trailing newline
    ("r001\\n") passed ``_validate_params``' ``RUN_ID_RE.match()`` —
    Python's ``$`` matches before a trailing newline — and would have been
    STORED, where the fold-side fullmatch then refused the SAME line (the
    tool would be self-seeding a corrupt line — violating the F1 finding's
    own premise that the tool never produces one). Post-fix the wire
    boundary uses the same fullmatch discipline: the injection is refused
    as WORKFLOW_VALIDATION_ERROR and NOTHING is written.
    """
    service, root = wsf
    feature = "specs/004-t24-f1-wire"
    with pytest.raises(ServiceError) as excinfo:
        _rec(service, feature, "r001\n", "run_dispatched", _dp())
    assert excinfo.value.code == CODE_VALIDATION
    assert not _ledger_bytes(root, feature)      # zero writes on refusal


def test_t24_f2_recovery_scan_unknown_run_accepted_ghost_fold(wsf):
    """T24/F2 pin (correction-of-record — ZERO behavior change): the
    ``recovery_scan`` run-existence exemption is BY DESIGN — a recovery-
    time event's job is recording findings about runs whose records are
    incomplete or MISSING, so a scan referencing an unknown run_id is
    legitimate; adding the §6 run-existence check there would break
    recovery semantics (ledger-contract §6 clarification line, T24/F2).

    Pinned: (a) unknown-run recovery_scan registers cleanly (current
    behavior — no WORKFLOW_NOT_FOUND), while the contrast type
    (session_bound) + the SAME unknown run IS refused (the exemption is
    recovery_scan-specific — the §6 run-existence row governs the other
    lifecycle types); (b) the fold shows the scanned run as a documented
    GHOST — a pending entry with every identity field null (honest
    visibility of a run that was only ever scanned, never dispatched).
    """
    service, root = wsf
    feature = "specs/004-t24-f2"
    _dispatch(service, feature, "r001")            # ledger scaffold

    # (a) unknown-run recovery_scan — accepted (the exemption)
    res = _rec(service, feature, "r999", "recovery_scan",
               _rs(("r999: records incomplete — dispatch line missing",)))
    assert res["ok"] is True and res["appended"] is True
    assert res["warnings"] == []

    # contrast: another lifecycle type + the SAME unknown run ⇒ refused
    with pytest.raises(ServiceError) as excinfo:
        _rec(service, feature, "r999", "session_bound", _sb())
    assert excinfo.value.code == CODE_NOT_FOUND

    # (b) fold ghost shape — documented expected (contract §6 clarification)
    q = service.query_metrics(feature)
    assert q["ok"] is True
    ghost = next(r for r in q["runs"] if r["run_id"] == "r999")
    assert ghost["status"] == "pending"
    assert ghost["resolved"] is False
    for field in ("stage", "task_id", "round", "skill", "agent", "model",
                  "constitution_hash", "skill_version", "anchor"):
        assert ghost[field] is None, f"ghost field {field} must be null"
    assert ghost["blocked_by"] == []
    assert ghost["session_id"] is None
    assert ghost["backfill"] == "missing"
    assert ghost["last_event"]["type"] == "recovery_scan"


def test_t24_f3_dep_gate_refusal_echo_truncated(wsf):
    """T24/F3: the dep-gate refusal message echoes caller-controlled task
    names — pre-fix a blocked_by element was echoed VERBATIM into the
    refusal message (an unbounded element echoed up to the full payload;
    even within the post-F3 2 KB element bound, a 2 KB unmet name echoed
    2 KB into the message). Post-fix each echoed value is truncated to
    ≤200 chars with an explicit marker — the refusal message is no longer
    an amplification surface for caller-controlled sizes (the truncation
    is explicit, never silent).
    """
    service, root = wsf
    feature = "specs/004-t24-f3-dep"
    _dispatch(service, feature, "r001")            # scaffold; T1 pending
    long_name = "x" * 2000                         # ≤2 KB element (F3 bound)
    with pytest.raises(ServiceError) as excinfo:
        _dispatch(service, feature, "r002", task_id="T2", round_=1,
                  blocked_by=[long_name])
    assert excinfo.value.code == CODE_DEP_UNMET
    msg = excinfo.value.message
    assert long_name not in msg                    # NOT echoed verbatim
    assert "[echo truncated" in msg                # explicit truncation marker
    # the refusal still names the fact: unmet task(s), no verified run
    assert "blocked_by" in msg


def test_t24_f6_model_null_dispatch_roundtrip(wsf):
    """T24/F6 end-to-end: the live orchestrator's actual dispatch shape
    (``model: null`` — 77/77 of 004's own ledger lines) registers cleanly
    through the service and the fold reports model null. Pre-fix this was
    a hard WORKFLOW_VALIDATION_ERROR on the first mechanical dispatch —
    the tool would have refused 100% of live orchestrator traffic.
    """
    service, root = wsf
    feature = "specs/004-t24-f6"
    res = _rec(service, feature, "r001", "run_dispatched", _dp(model=None))
    assert res["ok"] is True and res["appended"] is True

    lines = _parse_lines(_ledger_bytes(root, feature))
    assert lines[-1]["payload"]["model"] is None

    q = service.query_metrics(feature)
    run = next(r for r in q["runs"] if r["run_id"] == "r001")
    assert run["model"] is None


def test_t24_f7_null_byte_feature_typed_at_service(wsf):
    """T24/F7 (service-level — the dispatch's RED test): a null-byte
    feature arrives as a typed WORKFLOW_VALIDATION_ERROR, NOT a raw
    ValueError — pre-fix the raw ValueError escaped to the wiring layer's
    blanket branch (FR-021-compliant but untyped: no catalog code). Pinned
    on BOTH tool methods that resolve the feature (record_event pre-lock
    containment + query_metrics step 1). Zero creation on the refusal.
    """
    service, root = wsf
    for call in (
        lambda: _rec(service, "bad\0feature", "r001", "run_dispatched",
                     _dp()),
        lambda: service.query_metrics("bad\0feature"),
    ):
        with pytest.raises(ServiceError) as excinfo:
            call()
        assert excinfo.value.code == CODE_VALIDATION
    # zero creation: the root was never populated (refusal is pre-lock)
    assert not root.exists()


def test_t24_f8_empty_and_dot_feature_refused_zero_creation(wsf):
    """T24/F8: an empty-string or ``.`` feature resolves to the workflow
    root ITSELF — pre-fix that was ACCEPTED and the ledger (plus lock
    file) would be written at the root, outside any feature directory.
    Post-fix: degenerate features are refused (WORKFLOW_VALIDATION_ERROR)
    on BOTH tool methods, with ZERO creation — nothing is written at the
    root (the pre-fix write target stays absent).
    """
    service, root = wsf
    for feature in ("", "."):
        with pytest.raises(ServiceError) as excinfo:
            _rec(service, feature, "r001", "run_dispatched", _dp())
        assert excinfo.value.code == CODE_VALIDATION
        with pytest.raises(ServiceError) as excinfo:
            service.query_metrics(feature)
        assert excinfo.value.code == CODE_VALIDATION
    # zero creation: no events.jsonl / lock file at the root
    assert not (root / LEDGER_NAME).exists()
    assert not (root / LOCK_NAME).exists()


# ============================================================================
# T24/F7 addendum (r090) — ENAMETOOLONG: the boundary's stat/mkdir surfaces
# ============================================================================
# r088 (52f71b4) closed the F7 raw-escape at the RESOLVE boundary: an
# ENAMETOOLONG feature that ``resolve()`` surfaces becomes a typed
# WORKFLOW_VALIDATION_ERROR. Measured (r088: 3.11/3.12/3.14; r090:
# 3.12.16 container + 3.14.10 host): ``resolve()`` never surfaces it —
# non-strict resolve stats NOTHING, missing trailing components pass
# through untouched, containment holds. The FIRST syscalls that actually
# surface ENAMETOOLONG are INSIDE the boundary:
#   * the append-time ``feature_dir.mkdir`` — ALL measured runtimes raise
#     (regardless of whether the root exists: a missing ancestor takes
#     the parents-recursion and the retry still hits the over-long leaf);
#   * the §7 step-0 / query presence ``Path.exists()`` — ≤3.12 raises
#     the OSError, 3.14+ returns False (measured r090) — BUT only when
#     the ancestor chain exists: a MISSING root short-circuits stat to
#     ENOENT (ignored → False) on every runtime (measured r090 — the
#     RED phase of this very batch caught it). The escape therefore
#     needs the post-first-dispatch state (root exists), which is the
#     standing state of a live server.
# Both were raw OSErrors (wire-safe via the FR-021 blanket, but UNTYPED —
# the same defect class the F7 finding names). This subsection pins the
# closure: ENAMETOOLONG on either surface is a typed refusal; every OTHER
# errno stays raw (environment failures are not caller input — masking
# them would be wrong).

LONG_FEATURE = "a" * 300   # > NAME_MAX (255) — measured r090: resolve
                           # passes, stat (≤3.12) and mkdir raise


def _runtime_stat_raises_enametoolong(existing_dir) -> bool:
    """Probe THIS runtime's ``Path.exists()`` answer for an over-long name
    under an EXISTING ancestor dir (the r088 F7 symlink-loop pattern —
    assert against the behavior the RUNNING runtime actually has, never
    against a version assumption). The ancestor MUST exist: a missing one
    short-circuits stat to ENOENT → ``False`` on every runtime (measured
    r090 — the probe must mirror the escaped state, not the hermetic one).
    """
    try:
        (existing_dir / LONG_FEATURE / LEDGER_NAME).exists()
    except OSError:
        return True
    return False


def test_t24_f7_addendum_enametoolong_dispatch_typed_not_raw(wsf):
    """T24 F7 addendum (r090) — the dispatch's RED test: a feature name
    longer than NAME_MAX passes containment (resolve() is non-strict —
    measured 3.11/3.12/3.14) and the FIRST syscall that surfaces
    ENAMETOOLONG is the append-time ``feature_dir.mkdir`` (measured: host
    3.14.10 + container 3.12.16) — pre-fix a RAW OSError escaped the
    service layer (FR-021-compliant via the blanket branch, but untyped:
    no catalog code for clients to branch on). Post-fix: typed
    WORKFLOW_VALIDATION_ERROR on EVERY runtime (mkdir surfaces
    ENAMETOOLONG on both measured versions — no version split on this
    leg). Zero ledger bytes; the only possible residue is the empty root
    itself (``mkdir(parents=True)`` creates it before the over-long leaf
    fails — measured r090).
    """
    service, root = wsf
    with pytest.raises(ServiceError) as excinfo:
        _rec(service, LONG_FEATURE, "r001", "run_dispatched", _dp())
    assert excinfo.value.code == CODE_VALIDATION
    # zero creation: no feature directory, no lock file, no ledger — the
    # root itself may exist but stays EMPTY (parents-then-fail, above)
    assert not root.exists() or list(root.iterdir()) == []


def test_t24_f7_addendum_enametoolong_nondispatch_typed_not_raw(wsf):
    """T24 F7 addendum (r090): the step-0 STAT leg — version-aware (the
    r088 symlink-loop probe-then-assert pattern), in the ESCAPED state
    (root exists — the standing state of a live server; with a missing
    root every runtime answers ENOENT→False and the typed NOT_FOUND
    refusal fires instead — measured r090):
    * ≤3.12: ``Path.exists()`` raises ``OSError(ENAMETOOLONG)`` on the
      pre-lock stat (measured container 3.12.16) — pre-fix a RAW OSError
      escaped; post-fix typed WORKFLOW_VALIDATION_ERROR.
    * 3.14+: ``exists()`` returns False (measured host 3.14.10) — the
      PRE-EXISTING typed WORKFLOW_NOT_FOUND refusal (ledger absent — a
      legal, typed answer for a feature that can never have one).
    Either way the invariant is the same: NEVER a raw OSError. Zero
    creation: the root stays EMPTY (no feature dir, no lock, no ledger).
    """
    service, root = wsf
    root.mkdir(parents=True)        # post-first-dispatch state (above)
    stat_raises = _runtime_stat_raises_enametoolong(root)

    with pytest.raises(ServiceError) as excinfo:
        _rec(service, LONG_FEATURE, "r001", "session_bound", _sb())
    expected = CODE_VALIDATION if stat_raises else CODE_NOT_FOUND
    assert excinfo.value.code == expected
    assert list(root.iterdir()) == []   # ZERO creation under the root


def test_t24_f7_addendum_enametoolong_query_typed_or_empty(wsf):
    """T24 F7 addendum (r090): the QUERY leg — the same version skew on
    ``query_metrics``'s presence stat, in the escaped state (root exists
    — with a missing root every runtime answers ENOENT→False and the P5
    empty result fires instead — measured r090):
    * ≤3.12: raw ``OSError(ENAMETOOLONG)`` escape (measured container
      3.12.16) — post-fix typed WORKFLOW_VALIDATION_ERROR (the SAME
      mapping as the containment step above: caller input, never raw).
    * 3.14+: ``exists()`` returns False (measured host 3.14.10) — the P5
      empty-result path (``ledger_present: false``, zeroed aggregates):
      NOT an escape, unchanged behavior, nothing to close.
    Zero creation either way (the query path never creates — FR-018).
    """
    service, root = wsf
    root.mkdir(parents=True)        # post-first-dispatch state (above)
    stat_raises = _runtime_stat_raises_enametoolong(root)

    if stat_raises:
        with pytest.raises(ServiceError) as excinfo:
            service.query_metrics(LONG_FEATURE)
        assert excinfo.value.code == CODE_VALIDATION
    else:
        res = service.query_metrics(LONG_FEATURE)
        assert res["ok"] is True
        assert res["ledger_present"] is False
        assert res["runs"] == []
    assert list(root.iterdir()) == []   # query is read-only (FR-018)


def test_t24_f7_addendum_other_oserror_stays_raw(wsf):
    """T24 F7 addendum (r090) — the boundary-discipline pin: ONLY
    ENAMETOOLONG is typed. An ENOTDIR mkdir failure (a caller feature
    path whose parent component is a REGULAR FILE — structural, not a
    name-length problem) must stay a RAW OSError: EACCES/ENOSPC/EROFS/
    ENOTDIR-class failures are ENVIRONMENT failures, NOT caller input —
    masking them as WORKFLOW_VALIDATION_ERROR would hide system errors
    behind caller mistakes (the FR-021 blanket branch is their correct
    path). Runtime-independent (pathlib + kernel agree on both measured
    versions: os.mkdir surfaces ENOTDIR, parents-recursion is NOT taken
    because ENOTDIR is not FileNotFoundError).
    """
    service, root = wsf
    root.mkdir(parents=True)                    # seed (fixture: uncreated)
    (root / "blocker").write_text("not a directory")
    with pytest.raises(OSError) as excinfo:
        _rec(service, "blocker/sub", "r001", "run_dispatched", _dp())
    assert excinfo.value.errno == errno.ENOTDIR
    # (a ServiceError — typed — would NOT match pytest.raises(OSError);
    #  the two error families are unrelated, so the pin above suffices)


def test_t24_f7_addendum_containment_untouched(wsf):
    """T24 F7 addendum (r090) — containment no-regression pin: the new
    stat/mkdir wraps live INSIDE the boundary, AFTER containment —
    ``WorkflowRootEscapeError`` must keep propagating untouched. A
    traversal feature still refuses WORKFLOW_ROOT_ESCAPE (not
    VALIDATION — the over-long CONTAINED feature of test 1 is refused
    VALIDATION, proving the two classes stay disjoint), zero creation.
    """
    service, root = wsf
    with pytest.raises(ServiceError) as excinfo:
        _rec(service, "../escape", "r001", "run_dispatched", _dp())
    assert excinfo.value.code == CODE_ROOT_ESCAPE
    assert not root.exists()                    # pre-lock refusal
