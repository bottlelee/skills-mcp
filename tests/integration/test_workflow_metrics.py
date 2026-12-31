"""Integration matrix for the US3 metrics query (004/T021).

POST-IMPL posture (tasks.md L123/L129 — RED-first WAIVED, boxer-check-tasks
F3 adjudication, tasks.md §"RED-first waiver adjudication" L165–L167):
T021 drives the fully-wired three-tool surface, so any failure observable
before its deps (T018 ``fold.py`` / T019 ``service.query_metrics``) landed
could only be ImportError/AttributeError — evidence of absence, not of an
acceptance criterion failing for its intended behavioral reason. The
intended-red evidence for the underlying logic is carried where it IS
producible: T017 (fold-unit RED) for the metrics logic. This matrix's
acceptance weight is the eventual green dual-backend runs feeding the
SC-004/SC-008 mapping and T030/T031. A failure here against the landed
implementation is a REAL implementation bug (report, do not paper over);
a failure against the fixture derivation is a test bug (iterate the
fixture).

What SC-004 means here (spec L151 — the soul of this file)
----------------------------------------------------------
"Fold fidelity: on golden fixture ledgers covering all seven event types
plus degraded backfills and unresolved runs, the server-side fold agrees
100% with an independent manual replay of the same ledger (state,
session, metrics, aggregates)." T017 pinned the PURE fold against an
in-memory corpus; this matrix proves the WIRED surface — the ledger bytes
are produced by the real registration path (``WorkflowService.
record_event``) and folded by the real query path (``WorkflowService.
query_metrics``), on a real filesystem, under BOTH storage backends.
Agreement is proven THREE independent ways:

1. GOLDEN LITERALS — ``_expected_runs`` / ``EXPECTED_BY_STAGE`` /
   ``EXPECTED_BY_FEATURE`` are hand-computed from the ``GOLDEN_STEPS``
   step table per data-model §7 (derivation arithmetic in comments);
   never derived from the fold implementation.
2. INDEPENDENT REPLAY — ``_independent_replay()`` is a SECOND fold
   implementation written directly from data-model §7 + surface §2.2
   semantics, sharing NO code with ``mcp_skills.workflow.fold``; it
   replays the raw ``events.jsonl`` lines the query itself read and the
   comparison is FULL equality (every run — state/session/ended_at/
   duration/tokens + identity — and every aggregate).
3. SUM-CONSISTENCY (SC-004/US3-AS4) — aggregates recomputed from the
   service's OWN per-run entries, summed with NULLS SKIPPED, over the
   T16 participation set.

The T16 contradiction-triggering class (triage-log r1/T16 + tasks.md
§Absorb; data-model §7 L152 participation rule)
---------------------------------------------------------------
The golden fixture carries at least one degraded record with NON-NULL
``duration_s`` (r003: 42.5; r006's superseded degraded#1: 30) — the
record class that proved the old "degraded contributes NO data" sentence
contradicted sum-consistency. All three participation properties are
asserted (``test_t16_degraded_participation_and_sum_consistency``):
(a) token sums take EVERY non-null value — the degraded run's zero token
    contribution is an AUTOMATIC consequence (null skipped), per-run
    ``tokens`` preserved null (FR-019: never a silent zero);
(b) duration sums include EVERY non-null ``duration_s`` INCLUDING the
    degraded run (feature 297.5 = 120+90+42.5+45; stage ``implement``
    42.5 — the degraded run is that stage's only duration data);
(c) the ``token_sum_reported`` ranking metric requires all four token
    fields ⇒ the degraded run is NATURALLY absent from every
    ``top_consumers`` list — its absence is evidenced ONLY by the
    ``degraded_backfills`` entry + the labeled metric (R2-F3 carrier —
    NO additional field expresses it; exact-shape assertions in
    ``test_r2_f3_exact_shapes_no_absence_field``, tasks.md §Absorb
    L43–L45).

Server-only fixture construction (SC-007 discipline)
----------------------------------------------------
The golden ledger is built ENTIRELY through ``WorkflowService.
record_event`` — ZERO direct file edits at any step. The first line is a
``run_dispatched`` (the only type that may create the ledger — FR-011),
so ``ledger_migrated`` rides as the second line (one-time; no run-
existence enforcement — ledger.py), and every later type references an
existing run. Server-assigned ``event_id``s follow the hand-derived serial
sequence e0001–e0026 (FR-003: next past highest well-formed id; serial
single-threaded appends are deterministic) and are SELF-VALIDATED at
build time; only the server-owned envelope ``at`` (wall clock) echoes the
captured registration response — the lifecycle-matrix echo precedent
(``line["at"] == res["at"]``).

Other T021 obligations (tasks.md L129 → tests below)
-----------------------------------------------------
- SC-008 unresolved completeness (100%, ONE query suffices, each with its
  last known event — spec L157/US3-AS3): ``test_sc008_unresolved_complete_one_query``
- FR-018/US3-AS5 read-only byte-identity — sha256 of EVERY file under the
  root before/after ANY query, success AND refusal paths alike (the r065
  smoke method: whole-tree scan, not one or two files): every query in
  this module rides ``_query_ro`` (per-call envelope) + the dedicated
  ``test_fr018_us3_as5_readonly_byte_identity``
- missing-ledger empty result ([ASSUMPTION P5] — surface §2.1 step 2):
  ``test_p5_missing_ledger_empty_result``
- ``top_n`` bound refusal (1..100 ⇒ else WORKFLOW_VALIDATION_ERROR;
  boundary 1/100 accepted; N=100 invents no entries beyond qualifying
  runs; ``None`` ⇒ default 3): ``test_top_n_bound_refusal_and_boundaries``
- zero-terminal stage ⇒ ``failure_rate: 0.0``, NO division, never
  INTERNAL_ERROR (T19 — data-model §7 L150): ``test_t19_zero_terminal_stage_failure_rate``
- FR-019 degraded honesty (backfilled-without-data — never missing, never
  silent zero; pass-through without conversion; last-wins; full-backfill
  notes never leak): ``test_fr019_degraded_reported_backfilled_without_data``
- R2-F3 exact-shape assertions (tasks.md §Absorb L43–L45 — T021 leg; the
  T017 unit leg is ``test_exact_key_sets_r2_f3``):
  ``test_r2_f3_exact_shapes_no_absence_field``

Normative sources (assertions encode these, nothing invented)
-------------------------------------------------------------
- spec.md — SC-004 (L151), SC-008 (L157), US3-AS1…AS5 (L67–L71),
  FR-016 (L119), FR-017 (L120), FR-018 (L121), FR-019 (L122).
- data-model.md — §7 (RunFoldedView field table L140–L148; Aggregates
  L150; T16 participation rule L152; read-only guarantee L154), §1.1
  (payload contracts), §6 (corrupt-line model — the golden ledger is
  well-formed by construction; corrupt-past semantics are T022's), §8
  (operational artifacts: events.jsonl + .workflow-events.lock).
- contracts/ledger-contract.md — §2 (the SEVEN event types), §3.3
  (tokens null + notes = the valid degraded record — A8), §3.4
  (metrics_backfilled does NOT require a prior session_bound).
- contracts/workflow-surface-contracts.md — §2.1 steps 1–7, §2.2 (result
  shape + semantics pins: degraded, sum participation, unresolved
  completeness, labeled token_sum_reported, top-N scoping,
  sum-consistency), §3 (error catalog: WORKFLOW_VALIDATION_ERROR /
  WORKFLOW_LEDGER_CORRUPT codes).
- tasks.md — L129 (T021 full text), §Absorb R2-F3 (L43–L45), §Absorb
  header (L29–L31), F3 waiver adjudication (L165–L167).
- triage-log.md — T16 ruling (participation rule (a)/(b)/(c); the
  golden fixtures MUST cover the contradiction-triggering record class).

Dual-backend: every test rides the conftest ``workflow`` fixture (T002),
which reuses the ``backend`` fixture's env ⇒ every case runs under BOTH
``local`` and ``sqlite`` configs — FR-024 parity is proven by
construction, never assumed (the workflow package never imports
``store/``).
"""
from __future__ import annotations

import hashlib
import json

import pytest

from mcp_skills.config import load_config
from mcp_skills.service import ServiceError

# Shared contract enums — zero-invention: this matrix consumes the
# canonical definitions from contract.py (T005) exactly as the fold
# implementation does; it never re-invents a set.
from mcp_skills.workflow.contract import (
    EVENT_TYPES,
    STAGES,
    STATES,
    TERMINAL_STATES,
)
from mcp_skills.workflow.service import WorkflowService

LEDGER_NAME = "events.jsonl"
LOCK_NAME = ".workflow-events.lock"

# Catalog code (surface §3 L94: "top_n out of bound").
CODE_VALIDATION = "WORKFLOW_VALIDATION_ERROR"

# ---------------------------------------------------------------------------
# Exact key sets — R2-F3 carrier pin (tasks.md §Absorb L43–L45; surface §2.2
# + data-model §7 tables). NO additional field anywhere expresses degraded
# absence: no ``degraded`` flag, no ranking-absence marker, nothing beyond
# the two tables. The T017 unit leg is test_exact_key_sets_r2_f3; this is
# the T021 integration leg (same universe, asserted against the WIRED
# service result).
# ---------------------------------------------------------------------------

#: Top level — EXACTLY the surface §2.2 example keys (L37–L77).
RESULT_KEYS = {"ok", "feature", "ledger_present", "runs", "unresolved",
               "aggregates", "degraded_backfills", "warnings"}

#: Per-run entry — EVERY field of the data-model §7 table (L140–L148) as
#: materialized in the surface §2.2 example (L43–L54); T21: the two shape
#: documents agree, incl. ``notes`` — 20 keys, no more and no less.
RUN_ENTRY_KEYS = {
    "run_id", "stage", "task_id", "round", "skill", "agent", "model",
    "constitution_hash", "skill_version", "anchor", "blocked_by",
    "status", "resolved", "session_id", "ended_at", "duration_s", "tokens",
    "backfill", "notes", "last_event",
}

UNRESOLVED_ENTRY_KEYS = {"run_id", "stage", "status", "last_event"}
LAST_EVENT_KEYS = {"event_id", "type", "at"}
AGGREGATES_KEYS = {"by_stage", "by_feature"}
SCOPE_KEYS = {
    "runs", "by_state", "failure_rate", "terminal_runs",
    "tokens", "duration_s", "top_consumers",
}
TOKENS_KEYS = {"input", "output", "reasoning", "cache_read"}
TOP_CONSUMER_KEYS = {"run_id", "token_sum_reported"}
DEGRADED_ENTRY_KEYS = {"run_id", "notes", "backfill"}

#: Every key the result shape may ever carry (R2-F3 universe): the union
#: of the contracted sets above + the two dynamic-key families the shape
#: documents contract for: ``by_state``'s keys ARE the five contracted
#: states (ledger-contract §2 L20) and ``aggregates.by_stage``'s keys ARE
#: stage names (the 14-value STAGES set); the ``anchor`` pass-through
#: carries its contracted value sub-shape {artifacts, summary} (data-model
#: §1.1 — the §7 ``anchor`` field's value shape). Any key outside this
#: universe anywhere in the result ⇒ an invented field ⇒ R2-F3 violation.
#: (A degraded-absence marker — ``degraded`` flag, ranking-absence marker
#: — is in NO contracted set: it would be caught.)
ANCHOR_SHAPE_KEYS = {"artifacts", "summary"}
CONTRACT_KEY_UNIVERSE = (RESULT_KEYS | RUN_ENTRY_KEYS | UNRESOLVED_ENTRY_KEYS
                         | LAST_EVENT_KEYS | AGGREGATES_KEYS | SCOPE_KEYS
                         | TOKENS_KEYS | TOP_CONSUMER_KEYS
                         | DEGRADED_ENTRY_KEYS | STATES | STAGES
                         | ANCHOR_SHAPE_KEYS)

# ---------------------------------------------------------------------------
# Fixture identity constants (shared between the step table and the expected
# values — the golden corpus is hand-built, never read back from the fold)
# ---------------------------------------------------------------------------

HASH = "9a1b2c3d4e5f"
VERSION = "v20"
AGENT = "test-agent"
MODEL = "test-model"
SKILL_DEFAULT = "/speckit.test"

DEGRADED_NOTES = "session lookup failed — degraded backfill (A8)"

TOKENS_R1 = {"input": 1000, "output": 200, "reasoning": 50, "cache_read": 100}
TOKENS_R2 = {"input": 500, "output": 100, "reasoning": 25, "cache_read": 25}
TOKENS_R6 = {"input": 10, "output": 5, "reasoning": 0, "cache_read": 0}
TOKENS_ZERO = {"input": 0, "output": 0, "reasoning": 0, "cache_read": 0}

ANCHOR_R1 = {"artifacts": ["specs/004-mcp-workflow-tools/spec.md"],
             "summary": "specify run anchor"}
ANCHOR_R2 = {"artifacts": ["specs/004-mcp-workflow-tools/plan.md"],
             "summary": "plan run anchor"}
ANCHOR_R3 = {"artifacts": ["specs/004-mcp-workflow-tools/tasks.md"],
             "summary": "implement run anchor (stage-level)"}
ANCHOR_R4 = {"artifacts": ["specs/004-mcp-workflow-tools/tasks.md"],
             "summary": "implement run anchor"}
ANCHOR_R5 = {"artifacts": [], "summary": "metrics run anchor"}
ANCHOR_R6 = {"artifacts": [], "summary": "retro run anchor"}


# ---------------------------------------------------------------------------
# Payload builders (data-model §1.1 authoritative table — valid shapes only)
# ---------------------------------------------------------------------------

def _dp(task_id, anchor, *, skill=SKILL_DEFAULT, round_=1, blocked_by=None):
    """Valid ``run_dispatched`` payload (§1.1 row 1). ``blocked_by`` ABSENT
    ⇒ fold normalizes to [] (the explicit-null variant is refused by the
    contract validator — ``blocked_by must be a list[str]`` — and is T017
    unit territory; the integration fixture exercises absent + list)."""
    p = {
        "skill": skill, "task_id": task_id, "round": round_,
        "anchor": anchor, "constitution_hash": HASH, "skill_version": VERSION,
        "agent": AGENT, "model": MODEL,
    }
    if blocked_by is not None:
        p["blocked_by"] = list(blocked_by)
    return p


def _sb(session_id, title):
    """Valid ``session_bound`` payload (§1.1 row 2)."""
    return {"session_id": session_id, "named": True, "title": title}


def _st(frm, to, trigger):
    """Valid ``state_transition`` payload (§1.1 row 3). ``trigger``:
    required non-empty str, NO value enum (FR-002 note)."""
    return {"from": frm, "to": to, "trigger": trigger}


def _mb(session_id, ended_at, duration_s, tokens, notes):
    """Valid ``metrics_backfilled`` payload (§1.1 row 4). ``tokens`` None =
    the valid degraded record (A8 — null tokens + non-empty notes);
    ``duration_s`` may be null per contract (this fixture's degraded records
    carry NON-NULL durations — the T16 class)."""
    return {"session_id": session_id, "ended_at": ended_at,
            "duration_s": duration_s, "tokens": tokens, "notes": notes}


def _cl(sha, anchor):
    """Valid ``commit_landed`` payload (§1.1 row 5; [ASSUMPTION P10])."""
    return {"sha": sha, "anchor": anchor}


def _rs(findings):
    """Valid ``recovery_scan`` payload (§1.1 row 6)."""
    return {"findings": list(findings)}


def _lm(source, rows):
    """Valid ``ledger_migrated`` payload (§1.1 row 7)."""
    return {"source": source, "rows": rows}


# ---------------------------------------------------------------------------
# The golden step table — 26 registrations, 6 runs, ALL SEVEN event types.
# Hand-designed; ``event_id`` hand-derived (serial FR-003 derivation over
# single-threaded appends — self-validated at build time). Run-level view:
#
# | run | stage     | lifecycle                                        | backfill class | status (folded) |
# |-----|-----------|--------------------------------------------------|----------------|-----------------|
# | r001| specify   | dispatch → migrated → bind → running → FULL bf → | full           | verified        |
# |     |           | verified → commit_landed (last line)             |                |                 |
# | r002| plan      | dispatch (blocked_by t-specify) → bind → running | full           | failed          |
# |     |           | → FULL bf → failed                               |                |                 |
# | r003| implement | dispatch (stage-level) → DEGRADED bf w/ NON-NULL | degraded       | pending (default)|
# |     |           | duration 42.5, NO bind (T16 class + degraded-    |                |                 |
# |     |           | unbound edge)                                    |                |                 |
# | r004| implement | dispatch → bind → running; NO backfill at all    | missing        | running         |
# | r005| metrics   | dispatch → cancelled → recovery_scan (last line) | missing        | cancelled       |
# | r006| retro     | dispatch → bind → DEGRADED#1 → running → FULL#2  | full (degraded#1| verified        |
# |     |           | (different session key — legal supersede) →      | superseded)    |                 |
# |     |           | verified                                         |                |                 |
#
# Unresolved: r003 + r004 (SC-008 — two runs, completeness testable).
# Zero-terminal stage: ``implement`` (T19). Superseded-degraded: r006
# (last-wins drops degraded#1 from degraded_backfills).
# ---------------------------------------------------------------------------

GOLDEN_STEPS = (
    # --- r001 · specify · full lifecycle → verified --------------------------
    ("e0001", "r001", "specify", "run_dispatched",
     _dp("t-specify", ANCHOR_R1, skill="/speckit.specify")),
    # ledger_migrated — the ONLY type that may follow a fresh dispatch as
    # the second line: pre-lock stat requires an existing ledger (T17), and
    # only run_dispatched creates one (FR-011). No run-existence enforcement
    # (ledger.py — one-time check only).
    ("e0002", "r001", "specify", "ledger_migrated",
     _lm("legacy-runs.jsonl (pre-ledger)", 0)),
    ("e0003", "r001", "specify", "session_bound", _sb("ses_001", "r001·specify")),
    ("e0004", "r001", "specify", "state_transition",
     _st("pending", "running", "session-bound")),
    ("e0005", "r001", "specify", "metrics_backfilled",
     _mb("ses_001", "2026-12-31T12:00:00Z", 120, TOKENS_R1,
         "source_table=session_v2")),
    ("e0006", "r001", "specify", "state_transition",
     _st("running", "verified", "gate-pass")),
    ("e0007", "r001", "specify", "commit_landed",
     _cl("a1b2c3d4e5f6", "specify stage checkpoint")),
    # --- r002 · plan · blocked_by satisfied (r001 verified) → failed ---------
    ("e0008", "r002", "plan", "run_dispatched",
     _dp("t-plan", ANCHOR_R2, blocked_by=["t-specify"])),
    ("e0009", "r002", "plan", "session_bound", _sb("ses_002", "r002·plan")),
    ("e0010", "r002", "plan", "state_transition",
     _st("pending", "running", "session-bound")),
    ("e0011", "r002", "plan", "metrics_backfilled",
     _mb("ses_002", "2026-12-31T12:30:00Z", 90, TOKENS_R2,
         "source_table=session_v2")),
    ("e0012", "r002", "plan", "state_transition",
     _st("running", "failed", "gate-fail")),
    # --- r003 · implement · stage-level dispatch + DEGRADED-unbound backfill --
    # The T16 contradiction-triggering record: tokens null + NON-NULL
    # duration_s 42.5 + non-empty notes (A8). No prior session_bound
    # (ledger-contract §3.4 — the degraded-unbound edge ⇒ folded session
    # null; the backfill-carried session id is NEVER promoted, §7 L145).
    ("e0013", "r003", "implement", "run_dispatched", _dp(None, ANCHOR_R3)),
    ("e0014", "r003", "implement", "metrics_backfilled",
     _mb("ses_x_degraded", "2026-12-31T13:00:00Z", 42.5, None,
         DEGRADED_NOTES)),
    # --- r004 · implement · → running, NO backfill (the missing class) -------
    ("e0015", "r004", "implement", "run_dispatched", _dp("t-impl", ANCHOR_R4)),
    ("e0016", "r004", "implement", "session_bound", _sb("ses_004", "r004·implement")),
    ("e0017", "r004", "implement", "state_transition",
     _st("pending", "running", "session-bound")),
    # --- r005 · metrics · → cancelled + recovery_scan as the last line -------
    ("e0018", "r005", "metrics", "run_dispatched", _dp(None, ANCHOR_R5)),
    ("e0019", "r005", "metrics", "state_transition",
     _st("pending", "cancelled", "orchestrator-cancel")),
    ("e0020", "r005", "metrics", "recovery_scan",
     _rs(["r005 cancelled by orchestrator decision"])),
    # --- r006 · retro · degraded#1 superseded by full#2 ----------------------
    # Different (run_id, session_id) idempotency keys ⇒ both append legally
    # (ledger-contract §3.3: superseding retries are forbidden for the SAME
    # pair only). Fold: last backfill wins ⇒ full; session from session_bound
    # ⇒ ses_006 (NEVER the backfill-carried ses_006a/ses_006b).
    ("e0021", "r006", "retro", "run_dispatched", _dp(None, ANCHOR_R6)),
    ("e0022", "r006", "retro", "session_bound", _sb("ses_006", "r006·retro")),
    ("e0023", "r006", "retro", "metrics_backfilled",
     _mb("ses_006a", "2026-12-31T14:00:00Z", 30, None,
         "first attempt degraded")),
    ("e0024", "r006", "retro", "state_transition",
     _st("pending", "running", "session-bound")),
    ("e0025", "r006", "retro", "metrics_backfilled",
     _mb("ses_006b", "2026-12-31T14:20:00Z", 45, TOKENS_R6,
         "retry succeeded (different session key — legal supersede)")),
    ("e0026", "r006", "retro", "state_transition",
     _st("running", "verified", "gate-pass")),
)

assert len(GOLDEN_STEPS) == 26


# ---------------------------------------------------------------------------
# Hand-derived golden expectations — the SC-004 INDEPENDENT manual replay
# (spec L151), static artifact. Values computed by hand from GOLDEN_STEPS
# per data-model §7; ``last_event.at`` echoes the server-captured append
# time (envelope identity is server-owned — FR-003; the lifecycle-matrix
# echo discipline).
# ---------------------------------------------------------------------------

def _expected_entry(run_id, stage, task_id, blocked_by, anchor, skill,
                    status, resolved, session_id, ended_at, duration_s,
                    tokens, backfill, notes, last_eid, last_type, captured):
    return {
        "run_id": run_id, "stage": stage, "task_id": task_id, "round": 1,
        "skill": skill, "agent": AGENT, "model": MODEL,
        "constitution_hash": HASH, "skill_version": VERSION,
        "anchor": anchor, "blocked_by": blocked_by,
        "status": status, "resolved": resolved,
        "session_id": session_id,
        "ended_at": ended_at, "duration_s": duration_s, "tokens": tokens,
        "backfill": backfill, "notes": notes,
        "last_event": {"event_id": last_eid, "type": last_type,
                       "at": captured[last_eid]},
    }


def _expected_runs(captured):
    """Per-run entries ascending by run_id (the fold's determinism pin)."""
    return [
        # r001: last transition running→verified; FULL backfill (last wins —
        # nothing supersedes e0005); session ses_001; blocked_by ABSENT ⇒ [];
        # last line = e0007 commit_landed.
        _expected_entry("r001", "specify", "t-specify", [], ANCHOR_R1,
                        "/speckit.specify",
                        "verified", True, "ses_001", "2026-12-31T12:00:00Z",
                        120, TOKENS_R1, "full", None, "e0007",
                        "commit_landed", captured),
        # r002: running→failed; blocked_by ["t-specify"] verbatim; last line
        # = e0012 state_transition.
        _expected_entry("r002", "plan", "t-plan", ["t-specify"], ANCHOR_R2,
                        SKILL_DEFAULT,
                        "failed", True, "ses_002", "2026-12-31T12:30:00Z",
                        90, TOKENS_R2, "full", None, "e0012",
                        "state_transition", captured),
        # r003: NO transition ⇒ status DEFAULTS pending (FR-016); degraded
        # backfill (null tokens + notes surfaced) with non-null duration 42.5;
        # NO bind ⇒ session null (degraded-unbound edge); last line = e0014.
        _expected_entry("r003", "implement", None, [], ANCHOR_R3,
                        SKILL_DEFAULT,
                        "pending", False, None, "2026-12-31T13:00:00Z", 42.5,
                        None, "degraded", DEGRADED_NOTES, "e0014",
                        "metrics_backfilled", captured),
        # r004: → running; NO backfill at all ⇒ class "missing" (distinct
        # from degraded — FR-019), metrics all null; last line = e0017.
        _expected_entry("r004", "implement", "t-impl", [], ANCHOR_R4,
                        SKILL_DEFAULT,
                        "running", False, "ses_004", None, None, None,
                        "missing", None, "e0017", "state_transition",
                        captured),
        # r005: → cancelled; no backfill ⇒ missing; last line = e0020
        # recovery_scan (the recovery-visibility aid).
        _expected_entry("r005", "metrics", None, [], ANCHOR_R5,
                        SKILL_DEFAULT,
                        "cancelled", True, None, None, None, None,
                        "missing", None, "e0020", "recovery_scan",
                        captured),
        # r006: degraded#1 SUPERSEDED by full#2 (last-wins, §7 L146–L147) ⇒
        # backfill "full", notes null (a full backfill's own notes never leak
        # into the entry — §7 L147); session ses_006 (from session_bound
        # ONLY); last line = e0026 state_transition.
        _expected_entry("r006", "retro", None, [], ANCHOR_R6, SKILL_DEFAULT,
                        "verified", True, "ses_006", "2026-12-31T14:20:00Z",
                        45, TOKENS_R6, "full", None, "e0026",
                        "state_transition", captured),
    ]


def _expected_unresolved(captured):
    """SC-008 — the COMPLETE unresolved list (r003 + r004), each with its
    last known event (recovery-scan aid; surface §2.2 L58–L59/L83)."""
    return [
        {"run_id": "r003", "stage": "implement", "status": "pending",
         "last_event": {"event_id": "e0014", "type": "metrics_backfilled",
                        "at": captured["e0014"]}},
        {"run_id": "r004", "stage": "implement", "status": "running",
         "last_event": {"event_id": "e0017", "type": "state_transition",
                        "at": captured["e0017"]}},
    ]


def _expected_degraded():
    """Exactly ONE degraded entry: r006's degraded#1 is superseded (last-wins
    drops it — §7 L146–L147); r003's degraded notes surface here AND in the
    per-run entry, SAME value (T21)."""
    return [{"run_id": "r003", "notes": DEGRADED_NOTES, "backfill": "degraded"}]


# by_feature derivation (hand arithmetic over the 6 runs):
#   runs 6; states: verified 2 (r001, r006) / failed 1 (r002) /
#   cancelled 1 (r005) / pending 1 (r003) / running 1 (r004);
#   terminal 4 (2 verified + 1 failed + 1 cancelled);
#   failure_rate = failed/terminal = 1/4 = 0.25 (denominator reported);
#   tokens (T16(a) — every non-null value, nulls skipped):
#     input  1000 + 500 + 10        = 1510
#     output  200 + 100 +  5        =  305
#     reasoning  50 +  25 +  0      =   75
#     cache_read 100 +  25 +  0     =  125
#     (r003 degraded null + r004/r005 missing null ⇒ zero contribution as an
#      AUTOMATIC consequence — not an exclusion rule)
#   duration_s (T16(b) — EVERY non-null, degraded INCLUDED):
#     120 + 90 + 42.5 + 45 = 297.5   (r004/r005 null ⇒ skipped)
#   top_consumers default N=3 by labeled token_sum_reported (T16(c)):
#     r001 1350 (1000+200+50+100) > r002 650 (500+100+25+25) > r006 15
#     (10+5+0+0) — r003/r004/r005 NATURALLY absent (no complete token set).
EXPECTED_BY_FEATURE = {
    "runs": 6,
    "by_state": {"verified": 2, "failed": 1, "cancelled": 1, "pending": 1,
                 "running": 1},
    "failure_rate": 0.25,
    "terminal_runs": 4,
    "tokens": {"input": 1510, "output": 305, "reasoning": 75,
               "cache_read": 125},
    "duration_s": 297.5,
    "top_consumers": [
        {"run_id": "r001", "token_sum_reported": 1350},
        {"run_id": "r002", "token_sum_reported": 650},
        {"run_id": "r006", "token_sum_reported": 15},
    ],
}

# by_stage derivation: only stages carrying runs appear (surface §2.2
# L61–L67). ``implement`` is the T19 case: 2 runs, ZERO terminal (pending +
# running) ⇒ terminal_runs 0, failure_rate 0.0 — NO division performed; and
# its duration sum (42.5) IS the degraded run's non-null duration — T16(b)
# at stage scope.
EXPECTED_BY_STAGE = {
    "specify": {"runs": 1, "by_state": {"verified": 1}, "failure_rate": 0.0,
                "terminal_runs": 1, "tokens": TOKENS_R1, "duration_s": 120,
                "top_consumers": [{"run_id": "r001",
                                   "token_sum_reported": 1350}]},
    "plan": {"runs": 1, "by_state": {"failed": 1}, "failure_rate": 1.0,
             "terminal_runs": 1, "tokens": TOKENS_R2, "duration_s": 90,
             "top_consumers": [{"run_id": "r002", "token_sum_reported": 650}]},
    "implement": {"runs": 2, "by_state": {"pending": 1, "running": 1},
                  "failure_rate": 0.0, "terminal_runs": 0,
                  "tokens": TOKENS_ZERO, "duration_s": 42.5,
                  "top_consumers": []},
    "metrics": {"runs": 1, "by_state": {"cancelled": 1}, "failure_rate": 0.0,
                "terminal_runs": 1, "tokens": TOKENS_ZERO, "duration_s": 0,
                "top_consumers": []},
    "retro": {"runs": 1, "by_state": {"verified": 1}, "failure_rate": 0.0,
              "terminal_runs": 1, "tokens": TOKENS_R6, "duration_s": 45,
              "top_consumers": [{"run_id": "r006", "token_sum_reported": 15}]},
}


# ---------------------------------------------------------------------------
# The INDEPENDENT manual replay (SC-004 mechanism, spec L151)
# ---------------------------------------------------------------------------

def _independent_replay(lines, top_n=3):
    """A SECOND fold implementation, written directly from data-model §7 +
    surface §2.2 semantics, sharing NO code with ``mcp_skills.workflow.
    fold`` (the module under test) — deliberately naive: one pass in file
    order, per-run accumulators, literal fold rules:

    * status = last ``state_transition.to``, defaulting ``pending`` (§7
      L143; FR-016); session from ``session_bound`` ONLY (§7 L145 —
      backfill-carried session ids are never promoted);
    * ended_at/duration_s/tokens/notes from the LAST ``metrics_backfilled``
      — last wins (§7 L146); tokens null ⇒ class ``degraded`` (notes
      surfaced); no backfill ⇒ class ``missing`` (all metrics null);
    * aggregates per stage AND feature-wide (FR-017) with the T16
      participation rule: token sums take every non-null value (nulls
      skipped — degraded/missing contribute zero AUTOMATICALLY), duration
      sums include every non-null ``duration_s`` INCLUDING degraded,
      top-N ranks runs with a COMPLETE token set by the labeled
      ``token_sum_reported`` (descending; run_id ascending breaks ties —
      determinism);
    * failure_rate = failed/terminal, 0.0 when terminal_runs == 0 — NO
      division (T19); denominator reported alongside (``terminal_runs``);
    * unresolved = every run whose status is non-terminal, COMPLETE with
      its last known event (SC-008/US3-AS3);
    * degraded_backfills = one entry per run whose LAST backfill is
      degraded (a superseded degraded#1 drops out — last-wins).

    Returns the four core keys in the SAME shape the fold produces, so the
    comparison against the service result is full equality.
    """
    runs: dict[str, dict] = {}
    for raw in lines:
        rec = json.loads(raw)
        st = runs.setdefault(rec["run_id"], {})
        typ = rec["type"]
        if typ == "run_dispatched":
            st["stage"] = rec["stage"]
            st["dispatch"] = rec["payload"]
        elif typ == "session_bound":
            st["session"] = rec["payload"]["session_id"]
        elif typ == "state_transition":
            st["to"] = rec["payload"]["to"]
        elif typ == "metrics_backfilled":
            st["backfill"] = rec["payload"]
        st["last"] = {"event_id": rec["event_id"], "type": typ,
                      "at": rec["at"]}

    entries = []
    for run_id in sorted(runs):
        st = runs[run_id]
        dispatch = st.get("dispatch") or {}
        bf = st.get("backfill")
        status = st.get("to") or "pending"
        if bf is None:
            ended_at = duration_s = tokens = notes = None
            backfill = "missing"
        elif bf["tokens"] is None:
            ended_at = bf["ended_at"]
            duration_s = bf["duration_s"]
            tokens, notes = None, bf["notes"]
            backfill = "degraded"
        else:
            ended_at = bf["ended_at"]
            duration_s = bf["duration_s"]
            tokens, notes = bf["tokens"], None
            backfill = "full"
        entries.append({
            "run_id": run_id, "stage": st.get("stage"),
            "task_id": dispatch.get("task_id"),
            "round": dispatch.get("round"),
            "skill": dispatch.get("skill"), "agent": dispatch.get("agent"),
            "model": dispatch.get("model"),
            "constitution_hash": dispatch.get("constitution_hash"),
            "skill_version": dispatch.get("skill_version"),
            "anchor": dispatch.get("anchor"),
            "blocked_by": dispatch.get("blocked_by") or [],
            "status": status,
            "resolved": status in TERMINAL_STATES,
            "session_id": st.get("session"),
            "ended_at": ended_at, "duration_s": duration_s,
            "tokens": tokens, "backfill": backfill, "notes": notes,
            "last_event": st["last"],
        })

    def _scope(scope_runs):
        by_state: dict = {}
        terminal = 0
        tokens = {"input": 0, "output": 0, "reasoning": 0, "cache_read": 0}
        duration = 0
        for run in scope_runs:
            by_state[run["status"]] = by_state.get(run["status"], 0) + 1
            if run["status"] in TERMINAL_STATES:
                terminal += 1
            if run["tokens"] is not None:          # T16(a): nulls skipped
                for field in ("input", "output", "reasoning", "cache_read"):
                    tokens[field] += run["tokens"][field]
            if run["duration_s"] is not None:      # T16(b): degraded included
                duration += run["duration_s"]
        failed = by_state.get("failed", 0)
        rate = (failed / terminal) if terminal else 0.0   # T19: no division
        ranked = sorted((r for r in scope_runs if r["tokens"] is not None),
                        key=lambda r: (-sum(r["tokens"].values()),
                                       r["run_id"]))
        top = [{"run_id": r["run_id"],
                "token_sum_reported": sum(r["tokens"].values())}
               for r in ranked[:top_n]]
        return {"runs": len(scope_runs), "by_state": by_state,
                "failure_rate": rate, "terminal_runs": terminal,
                "tokens": tokens, "duration_s": duration,
                "top_consumers": top}

    by_stage: dict = {}
    for run in entries:
        by_stage.setdefault(run["stage"], []).append(run)
    return {
        "runs": entries,
        "unresolved": [
            {"run_id": r["run_id"], "stage": r["stage"], "status": r["status"],
             "last_event": r["last_event"]}
            for r in entries if not r["resolved"]
        ],
        "aggregates": {
            "by_stage": {stage: _scope(scope) for stage, scope
                         in by_stage.items()},
            "by_feature": _scope(entries),
        },
        "degraded_backfills": [
            {"run_id": r["run_id"], "notes": r["notes"],
             "backfill": r["backfill"]}
            for r in entries if r["backfill"] == "degraded"
        ],
    }


# ---------------------------------------------------------------------------
# Read-only envelope (FR-018/US3-AS5) — EVERY query in this module rides it
# ---------------------------------------------------------------------------

def _snapshot(root):
    """Whole-tree sha256 snapshot — EVERY file under the workflow root (the
    r065 smoke method: full ``rglob`` scan, not one or two files). The key
    set doubles as the creation/deletion detector (FR-018: no query path may
    create, modify, or delete ANY file). A non-existent root yields {}."""
    snap = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            snap[str(path.relative_to(root))] = hashlib.sha256(
                path.read_bytes()).hexdigest()
    return snap


def _assert_readonly(root, before, label):
    after = _snapshot(root)
    assert after == before, (
        f"{label}: FR-018/US3-AS5 read-only violation — a query created, "
        f"modified, or deleted a file. before: {sorted(before)}; "
        f"after: {sorted(after)}")


def _query_ro(service, root, feature, **kwargs):
    """One ``query_metrics`` call under a whole-tree read-only envelope:
    the sha256 snapshot is taken before and after the call and asserted
    byte-identical — success AND refusal paths alike (FR-018: "no QUERY
    path may create, modify, or delete any file"). Returns the result; a
    typed refusal is re-raised AFTER the byte-identity check held."""
    before = _snapshot(root)
    try:
        res = service.query_metrics(feature=feature, **kwargs)
    except ServiceError:
        _assert_readonly(root, before, f"refused query {feature!r} {kwargs}")
        raise
    _assert_readonly(root, before, f"query {feature!r} {kwargs}")
    return res


# ---------------------------------------------------------------------------
# Fixtures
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


def _build_golden_ledger(service, feature):
    """Build the golden ledger ENTIRELY through ``record_event`` (server-only
    construction — zero direct file edits, SC-007 discipline). Self-validates
    the hand-derived event_id sequence at build time (FR-003 serial
    derivation over single-threaded appends is deterministic) and captures
    the server-owned ``at`` stamps for the expected ``last_event`` entries.
    Returns {event_id: at}."""
    captured = {}
    for expected_id, run_id, stage, etype, payload in GOLDEN_STEPS:
        res = service.record_event(feature=feature, run_id=run_id,
                                   stage=stage, type=etype, payload=payload)
        assert res["ok"] is True and res["appended"] is True, (
            f"golden fixture step {expected_id} ({etype} {run_id}) refused: "
            f"{res}")
        assert res["event_id"] == expected_id, (
            f"golden fixture self-validation: server-assigned event_id "
            f"{res['event_id']!r} != hand-derived {expected_id!r} — the "
            f"FR-003 serial id derivation deviated")
        assert res["run_id"] == run_id
        assert res["duplicate"] is None       # no idempotency hit on a clean build
        assert res["warnings"] == []          # clean ledger: no corrupt-past / divergence
        captured[expected_id] = res["at"]
    return captured


@pytest.fixture
def golden(wsf):
    """``(service, root, feature, captured)`` — the SC-004 golden fixture
    ledger (26 lines, 6 runs, all seven event types), built server-side."""
    service, root = wsf
    feature = "specs/004-metrics-golden"
    captured = _build_golden_ledger(service, feature)
    assert len(captured) == 26
    return service, root, feature, captured


# ===========================================================================
# A. Golden fixture self-validation (the SC-004 corpus precondition)
# ===========================================================================

def test_golden_fixture_covers_all_seven_event_types(golden):
    """tasks.md L129 / spec L151: the fixture covers ALL SEVEN ledger-
    contract event types (ledger-contract §2 L19) — the SC-004 corpus
    precondition. Asserted against the ledger bytes the registration path
    actually wrote (server-only construction)."""
    _service, root, feature, _captured = golden
    raw = (root / feature / LEDGER_NAME).read_text(encoding="utf-8")
    lines = raw.splitlines()
    assert len(lines) == 26
    types = {json.loads(line)["type"] for line in lines}
    assert types == set(EVENT_TYPES)          # shared enum — zero invention


# ===========================================================================
# B. SC-004 — golden fixtures vs INDEPENDENT manual replay
# ===========================================================================

def test_sc004_per_run_entries_match_hand_derivation(golden):
    """SC-004 (spec L151) / FR-016 / US3-AS1 (spec L67): every run's
    reconstructed state/session/ended_at/duration/tokens match the
    independent manual replay exactly — the full 20-field per-run entry
    equality (identity pass-through, blocked_by normalization absent ⇒ [],
    backfill class, degraded-unbound null session, default pending,
    last_event tracking) PLUS the five SC-004-named fields spelled out
    per run."""
    service, root, feature, captured = golden
    res = _query_ro(service, root, feature)
    assert res["ok"] is True
    assert res["feature"] == feature          # caller-supplied value echoed verbatim
    assert res["ledger_present"] is True
    assert res["warnings"] == []              # success ⇒ always empty (T019 contract)

    # Full per-run equality against the hand-derived golden.
    assert res["runs"] == _expected_runs(captured)

    # The five fields SC-004 names explicitly — state / session / ended_at /
    # duration / tokens — spelled out per run (the equality above covers the
    # remaining 15 identity/lifecycle fields).
    spot = {r["run_id"]: (r["status"], r["session_id"], r["ended_at"],
                          r["duration_s"], r["tokens"])
            for r in res["runs"]}
    assert spot == {
        "r001": ("verified", "ses_001", "2026-12-31T12:00:00Z", 120,
                 TOKENS_R1),
        "r002": ("failed", "ses_002", "2026-12-31T12:30:00Z", 90, TOKENS_R2),
        "r003": ("pending", None, "2026-12-31T13:00:00Z", 42.5, None),
        "r004": ("running", "ses_004", None, None, None),
        "r005": ("cancelled", None, None, None, None),
        "r006": ("verified", "ses_006", "2026-12-31T14:20:00Z", 45,
                 TOKENS_R6),
    }


def test_sc004_aggregates_match_hand_derivation(golden):
    """SC-004 (spec L151) / FR-017 / US3-AS4 (spec L70): EVERY aggregate —
    per-stage AND feature-wide — equals the hand-derived manual replay:
    counts by state, failure rate + terminal_runs denominator, per-field
    token sums (pass-through, no conversion — FR-019), duration sums,
    top-3 by the labeled token_sum_reported."""
    service, root, feature, _captured = golden
    res = _query_ro(service, root, feature)
    assert res["aggregates"] == {"by_stage": EXPECTED_BY_STAGE,
                                 "by_feature": EXPECTED_BY_FEATURE}
    assert res["degraded_backfills"] == _expected_degraded()


def test_sc004_independent_replay_full_agreement(golden):
    """SC-004's mechanism (spec L151): the server-side fold agrees 100%
    with an INDEPENDENT manual replay of the SAME ledger.
    ``_independent_replay()`` is a second fold implementation written
    directly from data-model §7 / surface §2.2, sharing no code with
    ``mcp_skills.workflow.fold``; it replays the raw ``events.jsonl``
    bytes the query itself read. Agreement is FULL equality over every
    run (state/session/ended_at/duration/tokens + identity) and every
    aggregate."""
    service, root, feature, _captured = golden
    res = _query_ro(service, root, feature)
    raw = (root / feature / LEDGER_NAME).read_text(encoding="utf-8")
    replay = _independent_replay(raw.splitlines())
    assert res["runs"] == replay["runs"]
    assert res["unresolved"] == replay["unresolved"]
    assert res["aggregates"] == replay["aggregates"]
    assert res["degraded_backfills"] == replay["degraded_backfills"]


def test_t16_degraded_participation_and_sum_consistency(golden):
    """The T16 contradiction-triggering class (triage-log r1/T16 ruling;
    data-model §7 L152) — all three participation properties asserted on
    the degraded record with non-null duration_s (r003: 42.5):

    (a) token contribution ZERO as an AUTOMATIC consequence — per-run
        ``tokens`` preserved null (FR-019: never a silent zero) and the
        aggregate token sums equal the full-backfill runs' tokens exactly;
    (b) duration participation — the degraded 42.5 IS in every duration
        sum it belongs to (feature 297.5; implement stage 42.5);
    (c) natural absence from ``top_consumers`` — every ranked list omits
        the degraded run (no complete token set ⇒ naturally unranked);
        its absence is evidenced ONLY by degraded_backfills + the labeled
        metric (R2-F3 carrier).

    Plus sum-consistency (SC-004/US3-AS4): aggregates equal the per-run
    fold values summed, NULLS SKIPPED — recomputed from the service's OWN
    per-run entries, independent of the fold's aggregation code."""
    service, root, feature, _captured = golden
    res = _query_ro(service, root, feature)
    runs = res["runs"]
    by_feature = res["aggregates"]["by_feature"]
    r003 = next(r for r in runs if r["run_id"] == "r003")

    # (a) zero token contribution — automatic, never an exclusion rule.
    assert r003["tokens"] is None                      # preserved null (FR-019)
    assert by_feature["tokens"] == {
        "input": 1000 + 500 + 10,                      # 1510 — r003/r004/r005
        "output": 200 + 100 + 5,                       #  305 contribute nothing
        "reasoning": 50 + 25 + 0,                      #   75 (nulls skipped)
        "cache_read": 100 + 25 + 0}                    #  125
    # (b) duration participation — degraded non-null duration IS in the sums.
    assert r003["duration_s"] == 42.5
    assert by_feature["duration_s"] == 120 + 90 + 42.5 + 45   # 297.5
    assert res["aggregates"]["by_stage"]["implement"]["duration_s"] == 42.5

    # (c) natural absence from EVERY ranked list (feature + all stages).
    for scope in [by_feature, *res["aggregates"]["by_stage"].values()]:
        ranked_ids = [tc["run_id"] for tc in scope["top_consumers"]]
        assert "r003" not in ranked_ids
    # absence carrier (R2-F3): degraded_backfills entry + labeled metric —
    # nothing else.
    assert res["degraded_backfills"] == [
        {"run_id": "r003", "notes": DEGRADED_NOTES, "backfill": "degraded"}]
    assert {"run_id", "token_sum_reported"} == set(
        by_feature["top_consumers"][0])                # explicitly labeled

    # Sum-consistency (SC-004/US3-AS4): aggregates == per-run fold values
    # summed, NULLS SKIPPED — recomputed from the service's own entries.
    assert by_feature["tokens"] == {
        field: sum(r["tokens"][field] for r in runs if r["tokens"] is not None)
        for field in ("input", "output", "reasoning", "cache_read")}
    assert by_feature["duration_s"] == sum(
        r["duration_s"] for r in runs if r["duration_s"] is not None)
    for stage, scope in res["aggregates"]["by_stage"].items():
        stage_runs = [r for r in runs if r["stage"] == stage]
        assert scope["tokens"] == {
            field: sum(r["tokens"][field] for r in stage_runs
                       if r["tokens"] is not None)
            for field in ("input", "output", "reasoning", "cache_read")}
        assert scope["duration_s"] == sum(
            r["duration_s"] for r in stage_runs if r["duration_s"] is not None)


# ===========================================================================
# C. SC-008 — unresolved completeness
# ===========================================================================

def test_sc008_unresolved_complete_one_query(golden):
    """SC-008 (spec L157) / US3-AS3 (spec L69): after an interrupted run
    sequence, ONE fold query lists 100% of runs lacking terminal state,
    each with its last known event — the recovery-scan aid is COMPLETE,
    not sample-based."""
    service, root, feature, captured = golden
    # ONE query suffices (US3-AS3: "one query suffices to see them all").
    res = _query_ro(service, root, feature)

    # 100% completeness: EVERY run lacking terminal state is listed — and
    # only those (set equality against the non-terminal run ids).
    non_terminal = {r["run_id"] for r in res["runs"] if not r["resolved"]}
    assert non_terminal == {"r003", "r004"}
    assert [u["run_id"] for u in res["unresolved"]] == ["r003", "r004"]
    assert res["unresolved"] == _expected_unresolved(captured)

    # Each entry carries its LAST KNOWN EVENT (recovery-scan aid; the
    # event the fold tracked as the run's last line).
    for u in res["unresolved"]:
        run = next(r for r in res["runs"] if r["run_id"] == u["run_id"])
        assert u["last_event"] == run["last_event"]
        assert set(u) == UNRESOLVED_ENTRY_KEYS


# ===========================================================================
# D. FR-019 — degraded honesty + pass-through (no conversion)
# ===========================================================================

def test_fr019_degraded_reported_backfilled_without_data(golden):
    """FR-019 (spec L122) / US3-AS2 (spec L68): a run whose only backfill
    is a degraded null+notes record is reported as BACKFILLED-WITHOUT-DATA
    — backfill "degraded", null tokens PRESERVED (never zero-filled),
    notes surfaced in BOTH the per-run entry AND degraded_backfills (SAME
    value — T21). Distinct from ``missing`` (no backfill at all). Last-wins
    supersede drops the degraded class; a full backfill's own notes never
    leak into the entry. Token/duration values pass through unconverted
    (FR-019 — exact ints, float 42.5 preserved)."""
    service, root, feature, _captured = golden
    res = _query_ro(service, root, feature)
    by_id = {r["run_id"]: r for r in res["runs"]}

    # r003 — degraded (only backfill): backfilled-without-data, never
    # missing, never silent zero.
    assert by_id["r003"]["backfill"] == "degraded"
    assert by_id["r003"]["tokens"] is None          # preserved — NOT zero
    assert by_id["r003"]["notes"] == DEGRADED_NOTES
    assert by_id["r003"]["duration_s"] == 42.5      # float preserved verbatim
    assert res["degraded_backfills"] == [
        {"run_id": "r003", "notes": DEGRADED_NOTES, "backfill": "degraded"}]
    # T21: the notes value is the SAME string in both places.
    db = res["degraded_backfills"][0]
    assert db["notes"] == by_id["r003"]["notes"]

    # r004/r005 — missing is its OWN class (§7 L146): distinct from degraded.
    assert by_id["r004"]["backfill"] == "missing"
    assert by_id["r005"]["backfill"] == "missing"
    assert by_id["r004"]["tokens"] is None
    assert by_id["r004"]["ended_at"] is None

    # r006 — degraded#1 superseded by full#2 (last-wins): backfill "full",
    # exact token pass-through, notes null (the full backfill's own notes
    # never leak into the entry — §7 L147; the superseded degraded#1 notes
    # are gone).
    assert by_id["r006"]["backfill"] == "full"
    assert by_id["r006"]["tokens"] == TOKENS_R6     # exact ints, no conversion
    assert by_id["r006"]["duration_s"] == 45
    assert by_id["r006"]["notes"] is None

    # r001/r002 — full backfills with carried notes: notes NEVER surface.
    assert by_id["r001"]["notes"] is None
    assert by_id["r002"]["notes"] is None
    # Degraded runs are absent from degraded_backfills unless their LAST
    # backfill is degraded (only r003).
    assert [d["run_id"] for d in res["degraded_backfills"]] == ["r003"]


# ===========================================================================
# E. P5 — missing-ledger empty result (surface §2.1 step 2)
# ===========================================================================

def test_p5_missing_ledger_empty_result(wsf):
    """[ASSUMPTION P5] (surface §2.1 step 2, L25): a feature whose first
    query legitimately precedes any dispatch ⇒ the EXACT zeroed empty
    result — NOT an error. Containment still applies (the feature path is
    under the root; it simply does not exist yet). The query creates
    NOTHING — not even the feature directory (FR-018)."""
    service, root = wsf
    feature = "specs/004-never-dispatched"
    res = _query_ro(service, root, feature)
    assert res == {
        "ok": True,
        "feature": feature,
        "ledger_present": False,
        "runs": [],
        "unresolved": [],
        "aggregates": {
            "by_stage": {},
            "by_feature": {"runs": 0, "by_state": {}, "failure_rate": 0.0,
                           "terminal_runs": 0,
                           "tokens": {"input": 0, "output": 0,
                                      "reasoning": 0, "cache_read": 0},
                           "duration_s": 0, "top_consumers": []},
        },
        "degraded_backfills": [],
        "warnings": [],
    }
    # P5 + FR-018: still NO creation — no feature directory, no ledger.
    assert not (root / feature).exists()


# ===========================================================================
# F. top_n bounds (surface §2.2 L84/L94; FR-017 default 3)
# ===========================================================================

def test_top_n_bound_refusal_and_boundaries(golden):
    """``top_n`` out of 1..100 ⇒ WORKFLOW_VALIDATION_ERROR naming top_n
    (surface §3 L94 — the bound lives in fold's single check; the service
    re-checks nothing). Boundary values 1 and 100 are ACCEPTED; N=100 does
    NOT invent entries beyond the qualifying runs; omission/None ⇒ the
    default 3 (FR-017/rule 16). Every query here rides the read-only
    envelope — refusals write nothing either (FR-018)."""
    service, root, feature, _captured = golden

    for bad in (0, 101, -1, 1000):
        with pytest.raises(ServiceError) as excinfo:
            _query_ro(service, root, feature, top_n=bad)
        assert excinfo.value.code == CODE_VALIDATION
        assert "top_n" in excinfo.value.message

    # Boundary 1 — exactly the top one.
    res1 = _query_ro(service, root, feature, top_n=1)
    assert res1["aggregates"]["by_feature"]["top_consumers"] == [
        {"run_id": "r001", "token_sum_reported": 1350}]

    # Boundary 100 — ALL qualifying runs (3 here); N=100 invents nothing
    # beyond the runs with a complete token set.
    res100 = _query_ro(service, root, feature, top_n=100)
    assert res100["aggregates"]["by_feature"]["top_consumers"] == [
        {"run_id": "r001", "token_sum_reported": 1350},
        {"run_id": "r002", "token_sum_reported": 650},
        {"run_id": "r006", "token_sum_reported": 15},
    ]

    # None ⇒ the declared default 3 (the service's None guard covers direct
    # calls; the wire boundary null-fills to 3 — same result either way).
    # With exactly three qualifying runs, default-3 and N=100 rank the
    # same three runs in the same order.
    res_none = _query_ro(service, root, feature, top_n=None)
    assert [tc["run_id"] for tc
            in res_none["aggregates"]["by_feature"]["top_consumers"]] == [
        "r001", "r002", "r006"]
    assert res_none["aggregates"] == res100["aggregates"]


# ===========================================================================
# G. T19 — zero-terminal stage ⇒ failure_rate 0.0, NO division
# ===========================================================================

def test_t19_zero_terminal_stage_failure_rate(golden):
    """T19 (data-model §7 L150): a stage whose runs ALL lack terminal state
    (``implement``: pending + running) ⇒ ``terminal_runs`` 0 reported
    alongside and ``failure_rate`` 0.0 — NO division performed. An early
    workflow legitimately looks like this; the normal state must NEVER
    route to INTERNAL_ERROR — the query succeeds (ok: true). The
    denominator IS reported alongside wherever terminal runs exist
    (plan: 1 failed / 1 terminal = 1.0; feature-wide: 1/4 = 0.25)."""
    service, root, feature, _captured = golden
    res = _query_ro(service, root, feature)
    assert res["ok"] is True                       # never INTERNAL_ERROR

    impl = res["aggregates"]["by_stage"]["implement"]
    assert impl["terminal_runs"] == 0
    assert impl["failure_rate"] == 0.0
    assert impl["runs"] == 2                       # the stage is NOT empty —
    assert impl["by_state"] == {"pending": 1, "running": 1}

    # Denominator reported alongside + non-zero-terminal rates.
    assert res["aggregates"]["by_stage"]["plan"]["failure_rate"] == 1.0
    assert res["aggregates"]["by_feature"]["failure_rate"] == 0.25
    assert res["aggregates"]["by_feature"]["terminal_runs"] == 4


# ===========================================================================
# H. R2-F3 — exact-shape assertions (tasks.md §Absorb L43–L45, T021 leg)
# ===========================================================================

def _collect_keys(obj, acc):
    """Every dict key appearing anywhere in the result tree (lists walked
    through; leaves ignored)."""
    if isinstance(obj, dict):
        for key, value in obj.items():
            acc.add(key)
            _collect_keys(value, acc)
    elif isinstance(obj, list):
        for value in obj:
            _collect_keys(value, acc)
    return acc


def test_r2_f3_exact_shapes_no_absence_field(golden):
    """R2-F3 (tasks.md §Absorb L43–L45 — the T021 leg; T017's unit leg is
    ``test_exact_key_sets_r2_f3``): the result carries EXACTLY the keys of
    surface §2.2 + data-model §7 tables — per-run entry EVERY §7 field
    incl. ``notes`` (T21), 20 keys; NO additional field anywhere expresses
    degraded absence (no ``degraded`` flag, no ranking-absence marker,
    nothing beyond the two tables). The degraded run's absence from
    ``top_consumers`` is evidenced ONLY by the ``degraded_backfills``
    entry + the labeled ``token_sum_reported`` metric."""
    service, root, feature, _captured = golden
    res = _query_ro(service, root, feature)

    # Top level — EXACTLY the surface §2.2 example keys.
    assert set(res) == RESULT_KEYS

    # Per-run — EXACTLY the 20 §7 fields, for EVERY backfill class:
    # full / degraded / missing — the degraded run's entry shape is
    # INDISTINGUISHABLE from a full run's (absence is never a field).
    for run in res["runs"]:
        assert set(run) == RUN_ENTRY_KEYS
    by_id = {r["run_id"]: r for r in res["runs"]}
    assert (set(by_id["r001"]) == set(by_id["r003"])
            == set(by_id["r004"]) == RUN_ENTRY_KEYS)
    assert len(RUN_ENTRY_KEYS) == 20               # §7 table = 20 fields

    # Unresolved entries + last_event.
    for u in res["unresolved"]:
        assert set(u) == UNRESOLVED_ENTRY_KEYS
        assert set(u["last_event"]) == LAST_EVENT_KEYS

    # degraded_backfills entries — EXACTLY {run_id, notes, backfill}.
    for d in res["degraded_backfills"]:
        assert set(d) == DEGRADED_ENTRY_KEYS

    # Aggregates — by_stage + by_feature; each scope EXACTLY the §2.2 key
    # set; tokens EXACTLY the four semconv fields; top_consumers entries
    # EXACTLY {run_id, token_sum_reported} (the labeled metric — no OTel
    # composite invented, no absence marker).
    assert set(res["aggregates"]) == AGGREGATES_KEYS
    for scope in [res["aggregates"]["by_feature"],
                  *res["aggregates"]["by_stage"].values()]:
        assert set(scope) == SCOPE_KEYS
        assert set(scope["tokens"]) == TOKENS_KEYS
        for tc in scope["top_consumers"]:
            assert set(tc) == TOP_CONSUMER_KEYS

    # The mechanical R2-F3 pin: NO key outside the contracted universe
    # appears ANYWHERE in the result — an invented field expressing
    # degraded absence is structurally impossible to hide.
    extra = _collect_keys(res, set()) - CONTRACT_KEY_UNIVERSE
    assert extra == set(), f"invented key(s) outside the contract: {extra}"

    # The carrier itself: degraded absence evidenced by the
    # degraded_backfills entry + the labeled metric.
    assert res["degraded_backfills"] == _expected_degraded()
    assert by_id["r003"]["backfill"] == "degraded"
    assert "token_sum_reported" in TOP_CONSUMER_KEYS   # labeled, not composite


# ===========================================================================
# I. FR-018 / US3-AS5 — read-only byte-identity (dedicated walk)
# ===========================================================================

def test_fr018_us3_as5_readonly_byte_identity(wsf, golden):
    """FR-018 (spec L121) / US3-AS5 (spec L71): after ANY fold or
    aggregation query, EVERY file in the feature directory is
    byte-identical to before. The dedicated walk exercises the query
    surface the task names — the golden fold query, a top_n=1 variant, the
    P5 missing-ledger query (creates NOTHING — not even the feature
    directory), and an out-of-bound refusal (refusal paths write nothing
    either) — against a WHOLE-TREE sha256 snapshot taken before and after
    (the r065 smoke method: EVERY file, not one or two). Every other query
    in this module rides the same envelope via ``_query_ro``."""
    service, root = wsf
    _svc, _root, feature, _captured = golden

    feature_dir = root / feature
    assert (feature_dir / LEDGER_NAME).exists()    # the ledger is there

    before = _snapshot(root)
    # Non-vacuity: the scan sees EVERY operational artifact of the feature
    # directory (data-model §8 L162: events.jsonl + .workflow-events.lock —
    # nothing else is ever written by the workflow tools).
    assert f"{feature}/{LEDGER_NAME}" in before
    assert f"{feature}/{LOCK_NAME}" in before

    # (1) the golden fold query.
    res = _query_ro(service, root, feature)
    assert res["ok"] is True

    # (2) a top_n=1 variant query.
    _query_ro(service, root, feature, top_n=1)

    # (3) the P5 missing-ledger query — empty result AND no creation.
    absent = "specs/004-never-dispatched"
    res_p5 = _query_ro(service, root, absent)
    assert res_p5["ledger_present"] is False
    assert not (root / absent).exists()

    # (4) an out-of-bound refusal — FR-018 covers refusal paths too.
    with pytest.raises(ServiceError):
        _query_ro(service, root, feature, top_n=0)

    # The whole tree survived all four query paths byte-identically.
    _assert_readonly(root, before, "US3-AS5 whole-tree walk")
    assert _snapshot(root) == before
