"""RED fold-unit matrix — 004-mcp-workflow-tools T017 (hyperdrive rule 12a).

EXECUTABLE SPEC for ``src/mcp_skills/workflow/fold.py`` (T018, not yet
landed). This file is deliberately RED: the top-level import of
``mcp_skills.workflow.fold`` below fails at collection time with
``ModuleNotFoundError: No module named 'mcp_skills.workflow.fold'`` until
T018 implements the module. T018 must green-flip this corpus WITHOUT
editing it.

Authoritative sources (read order):

* ``specs/004-mcp-workflow-tools/data-model.md`` — §7 (L136–L154) is the
  RunFoldedView + Aggregates pin: per-run field table (L140–L148: identity
  fields from ``run_dispatched``; ``status`` = last ``state_transition.to``
  defaulting ``pending`` (L143); ``resolved`` = status ∈ terminal (L144);
  ``session_id`` from ``session_bound``, null when degraded-unbound is
  legitimate (L145); ``ended_at``/``duration_s``/``tokens`` from the LAST
  ``metrics_backfilled`` — last wins (L146), ``backfill`` ∈ full | degraded
  | missing; ``notes`` null unless the last backfill is degraded, then
  surfaced HERE and in ``degraded_backfills`` — SAME value, T21 (L147);
  ``last_event`` = {event_id, type, at} of the run's last line (L148)),
  aggregates (L150: ``runs`` count, ``by_state`` counts, ``failure_rate`` =
  failed/terminal-state runs with denominator reported — ``terminal_runs`` = 0
  ⇒ ``failure_rate`` = 0.0, NO division performed, T19, never
  INTERNAL_ERROR; per-field token sums pass-through, FR-019 no conversion;
  ``duration_s`` sum; ``top_consumers`` top-N default 3 bound 1..100 by
  explicitly-labeled ``token_sum_reported``), and the T16 sum-participation
  rule (L152): (a) token sums take EVERY non-null field value — a degraded
  run's zero token contribution is an AUTOMATIC consequence, not an
  exclusion; (b) duration sums include EVERY non-null ``duration_s``
  INCLUDING degraded runs; (c) the top-N metric requires all four token
  fields ⇒ degraded runs are NATURALLY absent; sum-consistency = aggregates
  equal per-run fold values summed, NULLS SKIPPED. §6 (L118–L134): the
  corrupt-line model — corrupt iff (1) JSON parse fails, (2) line-schema
  type check fails (non-object / missing envelope keys / wrong-typed
  envelope), or (3) envelope CONTRACT-FORMAT violation (``event_id`` fails
  ``^e\\d{4}$``, ``run_id`` fails ``^r\\d{3}$``, ``type`` outside the
  7-value set, ``stage`` outside the **14-value** set — T15/T22); fold/query
  over ANY corrupt line fails closed (L120, FR-020/US3-AS6).
* ``skills/speckit-hyperdrive-ledger.md`` L55 — the FOLD DEFINITION
  itself (the "ledger contract's fold definition" data-model §7 L138
  references): status = last ``state_transition.to``;
  ``ended_at``/``duration_s``/``tokens`` = last ``metrics_backfilled``;
  ``session_id`` = ``session_bound``.
* ``specs/004-mcp-workflow-tools/contracts/ledger-contract.md`` — §2 (L17–
  L24): enums — 7 types (L19), 5 states + terminal set (L20), 14-value
  stage set (L21, T15). §3.3 (L32): ``tokens`` null + notes = the valid
  degraded record (A8) — "no superseding retry accepted for the SAME
  (run_id, session_id)" (a DIFFERENT session key is a legal supersede).
  §3.4 (L33): ``metrics_backfilled`` does NOT require a prior
  ``session_bound`` (degraded path). §1 (L10): ``run_id`` present on every
  type except ``run_dispatched`` (optional there) — fixture lines follow.
* ``specs/004-mcp-workflow-tools/contracts/workflow-surface-contracts.md``
  — §2.1 (L22–L30): steps 3–6 — whole-file read without lock (L26), ANY
  corrupt line ⇒ ``WORKFLOW_LEDGER_CORRUPT`` naming the line (number + byte
  offset + truncated excerpt), fail closed, never a silently-skipped result
  (L27), fold (L28), aggregate per stage AND feature-wide (L29). §2.2
  (L32–L86): the result shape — per-run entry carries EVERY data-model §7
  field incl. ``notes`` (L34, T21; example L43–L54), ``unresolved`` entries
  (L58–L59: run_id/stage/status/last_event), ``aggregates`` (L61–L74:
  by_stage + by_feature, each scope = runs/by_state/failure_rate/
  terminal_runs/tokens/duration_s/top_consumers), ``degraded_backfills``
  entries (L75: run_id/notes/backfill); semantics pins — degraded reported
  backfilled-without-data, never missing, never silent zero + T16 (a)/(b)/
  (c) (L82), unresolved COMPLETE not sample-based (L83), ``token_sum_reported``
  = sum of the four REPORTED fields, explicitly labeled, no OTel composite
  (L84), sum-consistency over the participation set (L85), top-N scoping
  per stage and feature-wide (L86). §3 (L94/L101): ``top_n`` out of bound
  ⇒ ``WORKFLOW_VALIDATION_ERROR``; ``WORKFLOW_LEDGER_CORRUPT`` for fold
  over any corrupt line.
* ``specs/004-mcp-workflow-tools/spec.md`` — FR-016 (L119), FR-017 (L120),
  FR-018 (L121), FR-019 (L122), FR-020 (L123); SC-004 (L151), SC-008
  (L157); US3-AS1 (L67), AS2 (L68), AS3 (L69), AS4 (L70), AS6 (L72);
  edge cases: degraded backfill without bind ⇒ null session (L80), run
  without any ``state_transition`` folds as ``pending`` (L83).
* ``specs/004-mcp-workflow-tools/tasks.md`` — T017 (L125, this corpus),
  T018 (L126: fold.py owns the corrupt typed error + EVERY §7 field),
  T021 (L129) / T022 (L130) (the post-impl integration mates — this unit
  corpus is the intended-red evidence for the metrics logic per the F3
  adjudication, L167), §Implementation notes (L134: the corrupt-line class
  definition is SHARED with the ledger scan — single definition, no
  duplication ⇒ this corpus imports the enums from ``workflow.contract``),
  §Absorb R2-F3 (L43–L45): the result carries EXACTLY the keys of
  surface-contracts §2.2 + data-model §7 tables — NO additional field
  anywhere expresses degraded absence (no ``degraded`` flag, no
  ranking-absence marker); exact-key-set assertions are T017's obligation
  (with T021's).
* ``specs/004-mcp-workflow-tools/plan.md`` — fold.py module path (L87:
  ``workflow/fold.py — pure: fold replay + aggregation over parsed lines``),
  D-11 (L173–L174). ``specs/.../research.md`` R7 (L82–L84).

Pinned API surface (names/signatures fixed here; T018 conforms):

* ``mcp_skills.workflow.fold.fold_ledger(lines, top_n=3) -> dict`` —
  PURE function: no fs, no clock, no randomness, no state (plan D-11 /
  research R7). Module path pin: plan.md L87 + tasks.md T018
  (``src/mcp_skills/workflow/fold.py``). Function-name pin: ``fold_ledger``
  — no doc names it (analogous to test_gate_parser.py pinning ``parse_gate``).
  * ``lines``: the ledger's RAW JSONL lines as ``list[str]`` (unparsed —
    T018 assigns fold.py the parse + corrupt-scan step: "corrupt line ⇒
    typed error naming line number + byte offset + truncated excerpt",
    tasks L126; surface §2.1 steps 3–4, L26–L27). No trailing-newline
    artifacts (the service splits with ``splitlines()`` semantics).
  * ``top_n``: top-N ranking size; default 3 (FR-017/rule 16; surface L84);
    bound 1..100 — out of range ⇒ ``ServiceError(WORKFLOW_VALIDATION_ERROR)``
    (surface §3 L94 "top_n out of bound"; T019's boundary rides the same
    check).
  * Return: dict with EXACTLY the four keys ``runs``, ``unresolved``,
    ``aggregates``, ``degraded_backfills`` — the core of the §2.2 result.
    The tool-envelope keys (``ok``/``feature``/``ledger_present``/
    ``warnings``) are the SERVICE's concern (T019, surface §2.2/§2.1 step
    2); fold never sees paths or features (FR-018 unit anchor: the
    signature carries no path/feature affordance ⇒ structurally read-only;
    the byte-identity assertion rides T021/US3-AS5).
  * Corrupt line ⇒ raises ``mcp_skills.service.ServiceError`` with
    ``code == "WORKFLOW_LEDGER_CORRUPT"`` (surface §3 L101) and a message
    naming the offending 1-based line number (FR-020 "naming the
    offending line"; the byte offset + truncated excerpt are T018's
    obligation per tasks L126 — their exact format is not machine-pinned
    here). Fail closed: NO partial result is ever returned.
  * Deterministic: same input ⇒ identical output; input lines are never
    mutated. Ordering pins (determinism requires a stable order):
    ``runs`` and ``unresolved`` ascending by ``run_id``; ``top_consumers``
    descending by ``token_sum_reported``.

Golden fixture corpus (SC-004 obligation, spec L63/L151 — 27 lines, 6
runs, ALL SEVEN event types; matrix asserted by
``test_golden_fixture_self_validation``):

| run | stage | lifecycle | backfill class | folded status |
|---|---|---|---|---|
| r001 | specify | full → verified (+ duplicate keyed line, T20 residual path) | full | verified |
| r002 | plan | → failed | full | failed |
| r003 | implement | dispatch only (+ degraded backfill, NO bind) | degraded (null tokens + NON-NULL duration 42.5 — the T16 contradiction-trigger class) | pending (default) |
| r004 | implement | → running | missing (no backfill) | running |
| r005 | metrics (14-set member) | → cancelled (+ recovery_scan) | missing | cancelled |
| r006 | retro (14-set member) | → verified | degraded#1 superseded by full#2 (different session key — legal, ledger-contract §3.3) | verified |

Unresolved: r003 + r004 (SC-008 completeness, US3-AS3). Degraded entries:
exactly r003 (r006's last backfill is full ⇒ last-wins, §7 L146–L147).
Zero-terminal stage: ``implement`` (T19). Aggregate cross-checks: token
sums 1510/305/75/10 (duplicate NOT double-counted), duration 267.5
(includes degraded 42.5), failure_rate 0.25 feature-wide / 1.0 plan /
0.0 metrics / 0.0 implement (zero terminal — T19).

Coverage matrix (T017 obligations → test functions):

| Obligation | Source | Test(s) |
|---|---|---|
| status = last ``transition.to``, default ``pending`` | §7 L143; FR-016 | ``test_status_last_transition_wins_default_pending`` + full-equality |
| session from ``session_bound``; null degraded-unbound | §7 L145; spec L80 | ``test_session_from_session_bound_degraded_unbound_null`` |
| last ``metrics_backfilled`` wins | §7 L146; FR-016 | ``test_last_metrics_backfilled_wins_supersedes_degraded`` |
| degraded ⇒ ``backfill:"degraded"`` + notes in BOTH places, SAME value | FR-019/US3-AS2/T21 | ``test_degraded_surfaced_both_places_same_value_t21`` |
| ``missing`` backfill is its own class | §7 L146 | ``test_missing_backfill_is_its_own_class`` |
| unresolved COMPLETE + last known event | SC-008/US3-AS3 | ``test_golden_unresolved_complete_sc008`` |
| corrupt classes 1–3, typed error naming the line | data-model §6; FR-020/US3-AS6 | ``test_corrupt_class1/2/3_*`` + ``test_corrupt_line_number_names_actual_position`` |
| 14-value stage set (T15/T22-isomorphic) | data-model §6 L120 | ``test_fourteen_value_stage_members_fold_clean`` |
| aggregates per stage + feature-wide | FR-017 | ``test_golden_aggregates_full`` |
| ``terminal_runs`` = 0 ⇒ ``failure_rate`` 0.0, NO division | T19; §7 L150 | ``test_failure_rate_zero_terminal_no_division_T19`` |
| failure_rate denominator reported | §7 L150 | ``test_failure_rate_failed_over_terminal_denominator_reported`` |
| T16 (a)/(b)/(c) participation | §7 L152 | ``test_t16a_*`` / ``test_t16b_*`` / ``test_t16c_*`` |
| sum-consistency (nulls skipped) | SC-004/US3-AS4 | ``test_sum_consistency_per_run_values_summed_nulls_skipped`` |
| top-N default 3, labeled ``token_sum_reported`` | FR-017; surface L84 | ``test_top_consumers_default_n3_labeled_sum_desc`` |
| ``top_n`` bound 1..100 refusal | surface L84/L94 | ``test_top_n_boundaries_and_refusal`` |
| R2-F3 exact key sets — NO additional field | tasks §Absorb L43–L45 | ``test_exact_key_sets_r2_f3`` |
| duplicate keyed line NOT double-counted | T20 residual (data-model §6 L128) | ``test_idempotent_duplicate_line_not_double_counted`` |
| empty ledger ⇒ zeroed aggregates | §2.1 L25/P5 | ``test_empty_ledger_zeroed_aggregates`` |
| determinism + input purity | R7; plan D-11 | ``test_determinism_and_input_purity`` |
| pure signature (no fs affordance) | FR-018 | ``test_signature_pure_no_fs_affordance`` |
| fixture self-validation (shared enums) | tasks L134 | ``test_golden_fixture_self_validation`` |

Pure unit corpus: NO tmp_path, NO backend fixture, NO store, NO env, NO fs
access of any kind (T017 dispatch constraint: "pure — fixture lines, no
fs"). All fixture lines are embedded in-memory strings.
"""
from __future__ import annotations

import inspect
import json

import pytest

from mcp_skills.service import ServiceError

# The corrupt-line class definition is SHARED (tasks.md §Implementation
# notes L134 — single definition, no duplication): this corpus consumes the
# canonical enums/formats from contract.py (landed, T005) instead of
# re-inventing them.
from mcp_skills.workflow.contract import (
    EVENT_ID_RE,
    EVENT_TYPES,
    RUN_ID_RE,
    STAGES,
    TERMINAL_STATES,
)

# --- the module under test does not exist yet (T018 owns it) ----------------
# This import IS the intended red: pytest reports a collection error
# (ModuleNotFoundError: No module named 'mcp_skills.workflow.fold') until
# ``src/mcp_skills/workflow/fold.py`` lands. T018 must green-flip this
# corpus WITHOUT editing it.
from mcp_skills.workflow.fold import fold_ledger  # noqa: F401  (RED-first import)

# ---------------------------------------------------------------------------
# Exact key sets (R2-F3 carrier pin — tasks.md §Absorb L43–L45; surface §2.2
# + data-model §7 tables). NO additional field anywhere expresses degraded
# absence: no ``degraded`` flag, no ranking-absence marker, nothing beyond
# the two tables.
# ---------------------------------------------------------------------------

RESULT_KEYS = {"runs", "unresolved", "aggregates", "degraded_backfills"}

#: Per-run entry — EVERY field of the data-model §7 table (L140–L148) as
#: materialized in the surface §2.2 example (L43–L54); T21: the two shape
#: documents agree, incl. ``notes``.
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

# ---------------------------------------------------------------------------
# Fixture identity constants (shared between the builder and the expected
# values — the golden corpus is hand-built, never read from disk)
# ---------------------------------------------------------------------------

HASH = "9a1b2c3d4e5f"
VERSION = "v20"
AGENT = "test-agent"
MODEL = "test-model"
SKILL_DEFAULT = "/speckit.test"

DEGRADED_NOTES = "session lookup failed — degraded backfill (A8)"

TOKENS_R1 = {"input": 1000, "output": 200, "reasoning": 50, "cache_read": 0}
TOKENS_R2 = {"input": 500, "output": 100, "reasoning": 25, "cache_read": 10}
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

#: Sentinel: the ``blocked_by`` key is ABSENT from the dispatch payload
#: (vs. present-with-explicit-null) — data-model §1.1 marks it optional.
_OMIT = object()


def _at(event_id: str) -> str:
    """Deterministic fixture append time per event id (``e00NN`` ⇒ minute
    NN of hour 11). Envelope ``at`` is server-owned (FR-003); the fixture
    pins it so ``last_event`` assertions are exact."""
    return f"2026-12-30T11:{int(event_id[1:]):02d}:00Z"


def _dispatch(task_id, anchor, *, skill=SKILL_DEFAULT, blocked_by=_OMIT,
              round_=1):
    """A well-formed ``run_dispatched`` payload (data-model §1.1)."""
    p = {
        "skill": skill, "task_id": task_id, "round": round_,
        "anchor": anchor, "constitution_hash": HASH, "skill_version": VERSION,
        "agent": AGENT, "model": MODEL,
    }
    if blocked_by is not _OMIT:
        p["blocked_by"] = blocked_by
    return p


def _backfill(session_id, ended_at, duration_s, tokens, notes):
    """A well-formed ``metrics_backfilled`` payload (data-model §1.1;
    ``tokens`` null = the valid degraded record — ledger-contract §3.3)."""
    return {"session_id": session_id, "ended_at": ended_at,
            "duration_s": duration_s, "tokens": tokens, "notes": notes}


def golden_lines() -> list[str]:
    """The SC-004 golden fixture ledger: 27 raw JSONL lines, 6 runs, ALL
    SEVEN event types (``test_golden_fixture_self_validation`` asserts the
    coverage). Pure in-memory construction — no fs.

    Line inventory (see the docstring matrix above for the run-level view):

    * e0001 ``ledger_migrated`` (r001) — one-time registration event;
      carries a run_id per ledger-contract §1 L10 (required for every type
      except ``run_dispatched``). Contributes only to last-event tracking.
    * r001 (specify): dispatch (``blocked_by`` ABSENT) → session_bound →
      pending→running → FULL backfill (e0005) → running→verified →
      **exact duplicate of e0005's payload re-appended as e0007** (the T20
      hidden-key residual path — data-model §6 L128/L134: under a corrupt
      past an idempotent registration CAN append a second line with the
      same effective key; fold must NOT double-count it) → commit_landed
      (e0008 = r001's last line).
    * r002 (plan): dispatch (``blocked_by`` ["t-specify"]) → bind →
      pending→running → FULL backfill → running→failed.
    * r003 (implement): dispatch (``task_id`` null, ``blocked_by``
      explicit null) → DEGRADED backfill (tokens null + notes +
      **non-null duration_s 42.5** — the T16 contradiction-trigger
      record class, quickstart §4 step 1; NO prior ``session_bound`` —
      the degraded-unbound edge, ledger-contract §3.4/data-model §7 L145).
    * r004 (implement): dispatch → bind → pending→running; NO backfill at
      all (the ``missing`` class).
    * r005 (metrics — 14-set member): dispatch → pending→cancelled →
      ``recovery_scan`` (r005's last line — recovery-visibility aid).
    * r006 (retro — 14-set member): dispatch → bind → DEGRADED backfill#1
      (session ses_006a) → pending→running → FULL backfill#2 (session
      ses_006b — a DIFFERENT idempotency key, hence a legal supersede:
      ledger-contract §3.3 forbids superseding retries for the SAME
      (run_id, session_id) only) → running→verified.
    """
    lines: list[str] = []

    def ev(event_id, run_id, stage, typ, payload):
        lines.append(json.dumps({
            "event_id": event_id, "at": _at(event_id), "run_id": run_id,
            "stage": stage, "type": typ, "payload": payload,
        }))

    # --- e0001 · ledger_migrated (r001) ------------------------------------
    ev("e0001", "r001", "specify", "ledger_migrated",
       {"source": "runs.jsonl (legacy)", "rows": 0})
    # --- r001 · specify · full lifecycle → verified --------------------------
    ev("e0002", "r001", "specify", "run_dispatched",
       _dispatch("t-specify", ANCHOR_R1, skill="/speckit.specify"))
    ev("e0003", "r001", "specify", "session_bound",
       {"session_id": "ses_001", "named": True, "title": "r001·specify"})
    ev("e0004", "r001", "specify", "state_transition",
       {"from": "pending", "to": "running", "trigger": "session-bound"})
    ev("e0005", "r001", "specify", "metrics_backfilled",
       _backfill("ses_001", "2026-12-30T12:00:00Z", 120, TOKENS_R1,
                 "source_table=session_v2"))
    ev("e0006", "r001", "specify", "state_transition",
       {"from": "running", "to": "verified", "trigger": "gate-pass"})
    # e0007 — exact duplicate of e0005's payload under a new server
    # envelope: the T20 residual path (a hidden key re-appended). Fold is
    # last-wins per run ⇒ values unchanged; aggregates count r001 ONCE.
    ev("e0007", "r001", "specify", "metrics_backfilled",
       _backfill("ses_001", "2026-12-30T12:00:00Z", 120, TOKENS_R1,
                 "source_table=session_v2"))
    ev("e0008", "r001", "specify", "commit_landed",
       {"sha": "a1b2c3d4e5f6", "anchor": "specify stage checkpoint"})
    # --- r002 · plan · → failed ----------------------------------------------
    ev("e0009", "r002", "plan", "run_dispatched",
       _dispatch("t-plan", ANCHOR_R2, blocked_by=["t-specify"]))
    ev("e0010", "r002", "plan", "session_bound",
       {"session_id": "ses_002", "named": True, "title": "r002·plan"})
    ev("e0011", "r002", "plan", "state_transition",
       {"from": "pending", "to": "running", "trigger": "session-bound"})
    ev("e0012", "r002", "plan", "metrics_backfilled",
       _backfill("ses_002", "2026-12-30T12:30:00Z", 60, TOKENS_R2,
                 "source_table=session_v2"))
    ev("e0013", "r002", "plan", "state_transition",
       {"from": "running", "to": "failed", "trigger": "gate-fail"})
    # --- r003 · implement · dispatch + degraded-unbound backfill ONLY --------
    ev("e0014", "r003", "implement", "run_dispatched",
       _dispatch(None, ANCHOR_R3, blocked_by=None))
    ev("e0015", "r003", "implement", "metrics_backfilled",
       _backfill("ses_x_degraded", "2026-12-30T13:00:00Z", 42.5, None,
                 DEGRADED_NOTES))
    # --- r004 · implement · → running, NO backfill (missing class) -----------
    ev("e0016", "r004", "implement", "run_dispatched",
       _dispatch("t-impl", ANCHOR_R4))
    ev("e0017", "r004", "implement", "session_bound",
       {"session_id": "ses_004", "named": True, "title": "r004·implement"})
    ev("e0018", "r004", "implement", "state_transition",
       {"from": "pending", "to": "running", "trigger": "session-bound"})
    # --- r005 · metrics · → cancelled + recovery_scan ------------------------
    ev("e0019", "r005", "metrics", "run_dispatched", _dispatch(None, ANCHOR_R5))
    ev("e0020", "r005", "metrics", "state_transition",
       {"from": "pending", "to": "cancelled", "trigger": "orchestrator-cancel"})
    ev("e0021", "r005", "metrics", "recovery_scan",
       {"findings": ["r005 cancelled by orchestrator decision"]})
    # --- r006 · retro · degraded#1 superseded by full#2 ----------------------
    ev("e0022", "r006", "retro", "run_dispatched", _dispatch(None, ANCHOR_R6))
    ev("e0023", "r006", "retro", "session_bound",
       {"session_id": "ses_006", "named": True, "title": "r006·retro"})
    ev("e0024", "r006", "retro", "metrics_backfilled",
       _backfill("ses_006a", "2026-12-30T14:00:00Z", 30, None,
                 "first attempt degraded"))
    ev("e0025", "r006", "retro", "state_transition",
       {"from": "pending", "to": "running", "trigger": "session-bound"})
    ev("e0026", "r006", "retro", "metrics_backfilled",
       _backfill("ses_006b", "2026-12-30T14:20:00Z", 45, TOKENS_R6,
                 "retry succeeded (different session key — legal supersede)"))
    ev("e0027", "r006", "retro", "state_transition",
       {"from": "running", "to": "verified", "trigger": "gate-pass"})

    assert len(lines) == 27
    return lines


# ---------------------------------------------------------------------------
# Hand-computed expected fold of golden_lines() — the SC-004 INDEPENDENT
# manual replay (spec L151). Values are literals, never derived from the
# fold implementation.
# ---------------------------------------------------------------------------

def _expected_entry(run_id, stage, task_id, blocked_by, anchor, skill,
                    status, resolved, session_id, ended_at, duration_s,
                    tokens, backfill, notes, last_eid, last_type):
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
                       "at": _at(last_eid)},
    }


EXPECTED_RUNS = [
    _expected_entry("r001", "specify", "t-specify", [], ANCHOR_R1,
                    "/speckit.specify",
                    "verified", True, "ses_001", "2026-12-30T12:00:00Z", 120,
                    TOKENS_R1, "full", None, "e0008", "commit_landed"),
    _expected_entry("r002", "plan", "t-plan", ["t-specify"], ANCHOR_R2,
                    SKILL_DEFAULT,
                    "failed", True, "ses_002", "2026-12-30T12:30:00Z", 60,
                    TOKENS_R2, "full", None, "e0013", "state_transition"),
    _expected_entry("r003", "implement", None, [], ANCHOR_R3, SKILL_DEFAULT,
                    "pending", False, None, "2026-12-30T13:00:00Z", 42.5,
                    None, "degraded", DEGRADED_NOTES, "e0015",
                    "metrics_backfilled"),
    _expected_entry("r004", "implement", "t-impl", [], ANCHOR_R4,
                    SKILL_DEFAULT,
                    "running", False, "ses_004", None, None, None,
                    "missing", None, "e0018", "state_transition"),
    _expected_entry("r005", "metrics", None, [], ANCHOR_R5, SKILL_DEFAULT,
                    "cancelled", True, None, None, None, None,
                    "missing", None, "e0021", "recovery_scan"),
    _expected_entry("r006", "retro", None, [], ANCHOR_R6, SKILL_DEFAULT,
                    "verified", True, "ses_006", "2026-12-30T14:20:00Z", 45,
                    TOKENS_R6, "full", None, "e0027", "state_transition"),
]

EXPECTED_UNRESOLVED = [
    {"run_id": "r003", "stage": "implement", "status": "pending",
     "last_event": {"event_id": "e0015", "type": "metrics_backfilled",
                    "at": _at("e0015")}},
    {"run_id": "r004", "stage": "implement", "status": "running",
     "last_event": {"event_id": "e0018", "type": "state_transition",
                    "at": _at("e0018")}},
]

EXPECTED_DEGRADED = [
    {"run_id": "r003", "notes": DEGRADED_NOTES, "backfill": "degraded"},
]

# by_feature: runs 6; states verified 2 / failed 1 / pending 1 / running 1 /
# cancelled 1; terminal 4; failure_rate 1/4 = 0.25; tokens input
# 1000+500+10 = 1510 (duplicate NOT double-counted; r003 degraded null and
# r004/r005 missing null ⇒ skipped — T16(a)); output 200+100+5 = 305;
# reasoning 50+25+0 = 75; cache_read 0+10+0 = 10; duration 120+60+42.5+45 =
# 267.5 (degraded r003's 42.5 participates — T16(b)); top-N default 3:
# r001 1250 > r002 635 > r006 15 (r003 naturally absent — T16(c)).
EXPECTED_BY_FEATURE = {
    "runs": 6,
    "by_state": {"verified": 2, "failed": 1, "cancelled": 1, "pending": 1,
                 "running": 1},
    "failure_rate": 0.25,
    "terminal_runs": 4,
    "tokens": {"input": 1510, "output": 305, "reasoning": 75, "cache_read": 10},
    "duration_s": 267.5,
    "top_consumers": [
        {"run_id": "r001", "token_sum_reported": 1250},
        {"run_id": "r002", "token_sum_reported": 635},
        {"run_id": "r006", "token_sum_reported": 15},
    ],
}

# by_stage: only stages carrying runs appear (surface §2.2 L61–L67).
# ``implement`` is the T19 case: 2 runs, ZERO terminal (pending + running)
# ⇒ terminal_runs 0, failure_rate 0.0 — NO division performed; and its
# duration sum (42.5) is the degraded run's non-null duration — T16(b) at
# stage scope.
EXPECTED_BY_STAGE = {
    "specify": {"runs": 1, "by_state": {"verified": 1}, "failure_rate": 0.0,
                "terminal_runs": 1, "tokens": TOKENS_R1, "duration_s": 120,
                "top_consumers": [{"run_id": "r001", "token_sum_reported": 1250}]},
    "plan": {"runs": 1, "by_state": {"failed": 1}, "failure_rate": 1.0,
             "terminal_runs": 1, "tokens": TOKENS_R2, "duration_s": 60,
             "top_consumers": [{"run_id": "r002", "token_sum_reported": 635}]},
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
# helpers
# ---------------------------------------------------------------------------

def _run(result, run_id):
    return next(r for r in result["runs"] if r["run_id"] == run_id)


def _golden():
    return fold_ledger(golden_lines())


# --- corrupt-line variant builders (data-model §6, L118–L120) ---------------

def _probe_dict():
    """A well-formed ``session_bound`` line dict — the base for corrupt
    variants. Classes 1–2 pass it untouched; class 3 mutates envelope
    values that survive parse + type-check but violate the contract formats
    (T22 — the classification-vacuum closer)."""
    return {
        "event_id": "e9001", "at": "2026-12-30T11:28:00Z",
        "run_id": "r001", "stage": "specify", "type": "session_bound",
        "payload": {"session_id": "ses_corrupt", "named": False,
                    "title": "corrupt probe"},
    }


def _line_mutated(**over):
    d = _probe_dict()
    d.update(over)
    return d


def _line_without(*keys):
    d = _probe_dict()
    for k in keys:
        del d[k]
    return d


def _assert_corrupt_refused(raw_line: str, *, line_number: int = 28):
    """FR-020/US3-AS6 fail-closed discipline: appending ONE corrupt line to
    the valid golden ledger ⇒ ``ServiceError(WORKFLOW_LEDGER_CORRUPT)``
    naming the 1-based line number; NO partial result is ever returned.
    (The byte offset + truncated excerpt are T018's obligation per tasks
    L126 — their format is not machine-pinned here.)"""
    lines = golden_lines()
    lines.append(raw_line)
    with pytest.raises(ServiceError) as excinfo:
        fold_ledger(lines)
    assert excinfo.value.code == "WORKFLOW_LEDGER_CORRUPT"
    assert str(line_number) in excinfo.value.message


# ===========================================================================
# A. Golden replay — SC-004 / FR-016 / US3-AS1 / SC-008 / FR-017
# ===========================================================================

def test_golden_per_run_entries_full_equality():
    # SC-004 (spec L151) / FR-016 / US3-AS1 (spec L67): EVERY per-run entry
    # equals the independent manual replay (EXPECTED_RUNS — hand-computed
    # literals) across ALL 20 §7 fields: status/session/metrics resolution,
    # identity pass-through, blocked_by normalization (absent ⇒ [], explicit
    # null ⇒ [], list ⇒ verbatim), last_event tracking.
    result = _golden()
    assert [r["run_id"] for r in result["runs"]] == [
        "r001", "r002", "r003", "r004", "r005", "r006"]
    assert result["runs"] == EXPECTED_RUNS


def test_golden_unresolved_complete_sc008():
    # SC-008 (spec L157) / US3-AS3 (spec L69): BOTH runs lacking terminal
    # state are listed — COMPLETE, not sample-based — each with its last
    # known event (recovery-scan aid; surface §2.2 L58–L59/L83).
    result = _golden()
    assert result["unresolved"] == EXPECTED_UNRESOLVED
    assert [u["run_id"] for u in result["unresolved"]] == ["r003", "r004"]


def test_golden_degraded_backfills_exact():
    # Exactly ONE degraded entry (r003): r006's degraded#1 is SUPERSEDED by
    # full#2 (last-wins, §7 L146–L147) ⇒ absent from degraded_backfills.
    result = _golden()
    assert result["degraded_backfills"] == EXPECTED_DEGRADED


def test_golden_aggregates_full():
    # FR-017 (spec L120) / SC-004 / US3-AS4 (spec L70): per-stage AND
    # feature-wide aggregates equal the manual replay exactly (counts by
    # state, failure rate + terminal_runs denominator, per-field token sums,
    # duration sums, top-3 by labeled token_sum_reported).
    result = _golden()
    assert result["aggregates"] == {"by_stage": EXPECTED_BY_STAGE,
                                    "by_feature": EXPECTED_BY_FEATURE}


# ===========================================================================
# B. Fold-definition rules (FR-016; ledger-skill fold definition L55)
# ===========================================================================

def test_status_last_transition_wins_default_pending():
    # FR-016 / data-model §7 L143 + spec edge L83: status = the LAST
    # ``state_transition.to`` (r001: pending→running→verified ⇒ verified);
    # a run with NO transition at all (r003: dispatch + backfill only)
    # folds as ``pending`` — the default.
    result = _golden()
    assert _run(result, "r001")["status"] == "verified"
    assert _run(result, "r002")["status"] == "failed"
    assert _run(result, "r003")["status"] == "pending"   # default — no transition
    assert _run(result, "r004")["status"] == "running"
    assert _run(result, "r005")["status"] == "cancelled"
    assert _run(result, "r006")["status"] == "verified"
    # resolved ⇔ status ∈ terminal set (data-model §7 L144; shared
    # TERMINAL_STATES definition — contract.py).
    for r in result["runs"]:
        assert r["resolved"] is (r["status"] in TERMINAL_STATES)


def test_session_from_session_bound_degraded_unbound_null():
    # FR-016 / data-model §7 L145 + spec edge L80: session_id comes from
    # ``session_bound`` ONLY.
    #   r003: degraded backfill WITHOUT any bind ⇒ null — the legitimate
    #         degraded-unbound edge (ledger-contract §3.4 L33).
    #   r005: never bound ⇒ null.
    #   r006: bound session ses_006 — NOT the backfill-carried sessions
    #         (ses_006a/ses_006b are payload fields, never promoted).
    result = _golden()
    assert _run(result, "r003")["session_id"] is None
    assert _run(result, "r005")["session_id"] is None
    assert _run(result, "r006")["session_id"] == "ses_006"
    assert _run(result, "r001")["session_id"] == "ses_001"
    assert _run(result, "r002")["session_id"] == "ses_002"
    assert _run(result, "r004")["session_id"] == "ses_004"


def test_last_metrics_backfilled_wins_supersedes_degraded():
    # FR-016 / data-model §7 L146 "last wins": r006 carries degraded#1
    # (e0024: ended 14:00, duration 30, tokens null) then full#2 (e0026:
    # ended 14:20, duration 45, tokens TOKENS_R6 — a DIFFERENT session key,
    # hence a legal supersede; ledger-contract §3.3 L32). ALL THREE fields
    # + backfill + notes come from the LAST backfill; notes is null because
    # the last backfill is full (§7 L147).
    result = _golden()
    r6 = _run(result, "r006")
    assert r6["ended_at"] == "2026-12-30T14:20:00Z"   # #2, not #1 (14:00)
    assert r6["duration_s"] == 45                      # #2, not #1 (30)
    assert r6["tokens"] == TOKENS_R6                   # #2, not null
    assert r6["backfill"] == "full"
    assert r6["notes"] is None
    assert "r006" not in [e["run_id"] for e in result["degraded_backfills"]]


# ===========================================================================
# C. Degraded / missing backfill honesty (FR-019; US3-AS2; T21)
# ===========================================================================

def test_degraded_surfaced_both_places_same_value_t21():
    # FR-019 (spec L122) / US3-AS2 (spec L68) + T21 ruling: a degraded
    # record (null tokens + notes) is reported as backfilled-without-data —
    # NEVER missing, NEVER silent zero — and its notes surface in BOTH the
    # per-run entry AND ``degraded_backfills``, the SAME value (data-model
    # §7 L147: "degraded notes surface HERE and in degraded_backfills
    # (same value — T21)"; surface §2.2 L75/L82 — the two shape documents
    # agree).
    result = _golden()
    r3 = _run(result, "r003")
    assert r3["backfill"] == "degraded"          # NOT "missing" (FR-019)
    assert r3["tokens"] is None                  # null preserved — never a
                                                 # zero dict (US3-AS2)
    assert r3["notes"] == DEGRADED_NOTES         # surfaced in the per-run entry
    deg = [e for e in result["degraded_backfills"] if e["run_id"] == "r003"]
    assert len(deg) == 1
    assert deg[0]["notes"] == r3["notes"]        # SAME value — T21
    assert deg[0]["backfill"] == "degraded"
    assert set(deg[0]) == DEGRADED_ENTRY_KEYS
    # degraded duration is REPORTED real data, not dropped (FR-019 posture;
    # the T16 class — participation is asserted in test_t16b_* below).
    assert r3["duration_s"] == 42.5
    assert r3["ended_at"] == "2026-12-30T13:00:00Z"


def test_missing_backfill_is_its_own_class():
    # data-model §7 L146: backfill ∈ {full, degraded, missing} — r004/r005
    # have NO backfill event at all ⇒ "missing", with null ended_at/
    # duration_s/tokens/notes (distinct from degraded: no notes, no
    # degraded_backfills entry).
    result = _golden()
    for rid in ("r004", "r005"):
        r = _run(result, rid)
        assert r["backfill"] == "missing"
        assert r["ended_at"] is None
        assert r["duration_s"] is None
        assert r["tokens"] is None
        assert r["notes"] is None
    assert [e["run_id"] for e in result["degraded_backfills"]] == ["r003"]


# ===========================================================================
# D. Corrupt-line fail-closed (FR-020; US3-AS6; data-model §6; T22 classes)
# ===========================================================================

@pytest.mark.parametrize("label,raw", [
    ("truncated", "{not json"),
    ("unterminated_object", '{"event_id":"e9001","at":"2026-12-30T11:28:00Z","run_id":"r001"'),
    ("trailing_comma", '{"event_id":"e9001",}'),
])
def test_corrupt_class1_json_parse_fail(label, raw):
    # Class (1) — JSON parse fails (data-model §6 L120). Fail closed,
    # typed, naming the line (FR-020/US3-AS6 — never a silently-skipped
    # result; surface §2.1 step 4 L27).
    _assert_corrupt_refused(raw)


@pytest.mark.parametrize("label,raw", [
    ("array_not_object", "[]"),
    ("string_not_object", '"just a string"'),
    ("number_not_object", "42"),
    ("null_not_object", "null"),
    ("missing_run_id_key", json.dumps(_line_without("run_id"))),
    ("missing_payload_key", json.dumps(_line_without("payload"))),
    ("int_run_id", json.dumps(_line_mutated(run_id=123))),
    ("string_payload", json.dumps(_line_mutated(payload="not-a-dict"))),
])
def test_corrupt_class2_type_check_fail(label, raw):
    # Class (2) — line-schema type check fails: non-object / missing
    # envelope keys / wrong-typed envelope (data-model §6 L120 — all three
    # sub-families are enumerated there).
    _assert_corrupt_refused(raw)


@pytest.mark.parametrize("label,raw", [
    ("event_id_five_digits", json.dumps(_line_mutated(event_id="e12345"))),
    ("event_id_bad_prefix", json.dumps(_line_mutated(event_id="x0001"))),
    ("run_id_not_r_padded", json.dumps(_line_mutated(run_id="run001"))),
    ("run_id_two_digits", json.dumps(_line_mutated(run_id="r01"))),
    ("type_outside_seven_set", json.dumps(_line_mutated(type="run_dispatch"))),
    ("type_case_drift", json.dumps(_line_mutated(type="RUN_DISPATCHED"))),
    ("stage_outside_fourteen_set", json.dumps(_line_mutated(stage="coding"))),
    ("stage_case_drift", json.dumps(_line_mutated(stage="Plan"))),
])
def test_corrupt_class3_contract_format_violation(label, raw):
    # Class (3) — envelope CONTRACT-FORMAT violation (T22 — closes the
    # classification vacuum): well-formed JSON, type-check-clean, but
    # ``event_id`` fails ^e\d{4}$, ``run_id`` fails ^r\d{3}$, ``type`` is
    # outside the 7-value set, or ``stage`` is outside the 14-value set
    # (data-model §6 L120). Treated AS corrupt lines — the N2 table applies
    # unchanged; fold/query fails closed unconditionally (FR-020).
    _assert_corrupt_refused(raw)


@pytest.mark.parametrize("index,expected_line", [(0, 1), (13, 14), (27, 28)])
def test_corrupt_line_number_names_actual_position(index, expected_line):
    # The typed error names the ACTUAL 1-based line position — head, middle
    # and tail of the ledger alike (FR-020 "naming the offending line";
    # surface §2.1 step 4 L27). A tail corrupt line is the adversarial
    # case: the scan must not stop early or silently skip (fail closed).
    lines = golden_lines()
    lines.insert(index, json.dumps(_line_mutated(stage="coding")))
    with pytest.raises(ServiceError) as excinfo:
        fold_ledger(lines)
    assert excinfo.value.code == "WORKFLOW_LEDGER_CORRUPT"
    assert str(expected_line) in excinfo.value.message


@pytest.mark.parametrize("stage", ["precheck", "metrics", "retro", "specify"])
def test_fourteen_value_stage_members_fold_clean(stage):
    # T15/T22 isomorphism (data-model §6 L120; ledger-contract §2 L21): the
    # fold's format check MUST use the 14-value stage set — the OQ-001
    # members (precheck/metrics/retro) are CONTRACT-LEGAL and must fold
    # clean; an 11-value check would self-corrupt this feature's own ledger
    # (triage-log L116: the live ledger carries precheck/metrics/retro
    # rows). The enum is the SHARED definition (contract.STAGES — tasks L134).
    assert {"precheck", "metrics", "retro"} <= STAGES
    assert "coding" not in STAGES and "Plan" not in STAGES
    lines = [
        json.dumps({"event_id": "e9001", "at": _at("e9001"), "run_id": "r901",
                    "stage": stage, "type": "run_dispatched",
                    "payload": _dispatch(None, ANCHOR_R3)}),
        json.dumps({"event_id": "e9002", "at": _at("e9002"), "run_id": "r901",
                    "stage": stage, "type": "state_transition",
                    "payload": {"from": "pending", "to": "running",
                                "trigger": "session-bound"}}),
    ]
    result = fold_ledger(lines)   # must NOT raise — clean fold
    assert result["runs"][0]["stage"] == stage
    assert result["runs"][0]["status"] == "running"


def test_golden_fixture_self_validation():
    # Zero-invention discipline (tasks L134 — shared single definition): the
    # golden fixture uses the SHARED contract enums/formats, and covers ALL
    # SEVEN event types (SC-004 corpus obligation, spec L63/L151 — the
    # dispatch's "7 型別混合" constraint).
    types_seen = set()
    lines = golden_lines()
    for raw in lines:
        d = json.loads(raw)
        assert set(d) == {"event_id", "at", "run_id", "stage", "type",
                          "payload"}
        assert EVENT_ID_RE.fullmatch(d["event_id"])
        assert RUN_ID_RE.fullmatch(d["run_id"])
        assert d["stage"] in STAGES
        assert d["type"] in EVENT_TYPES
        assert isinstance(d["payload"], dict)
        types_seen.add(d["type"])
    assert types_seen == set(EVENT_TYPES)
    # every degraded fixture record carries non-empty notes (A8: null tokens
    # + notes = the valid degraded record — ledger-contract §3.3 L32).
    for raw in lines:
        d = json.loads(raw)
        if d["type"] == "metrics_backfilled" and d["payload"]["tokens"] is None:
            assert d["payload"]["notes"]


# ===========================================================================
# E. Aggregates (FR-017; T16 participation; T19; sum-consistency)
# ===========================================================================

def test_failure_rate_zero_terminal_no_division_T19():
    # T19 ruling (tasks L125; data-model §7 L150; surface §2.1 step 6 L29):
    # ``terminal_runs`` = 0 ⇒ ``failure_rate`` = 0.0 — NO division performed,
    # denominator 0 reported alongside; this normal early-workflow state
    # must NEVER route to INTERNAL_ERROR. Asserted at stage scope
    # (``implement``: pending + running only) AND feature scope (a ledger
    # whose every run is non-terminal) AND the empty ledger.
    result = _golden()
    implement = result["aggregates"]["by_stage"]["implement"]
    assert implement["terminal_runs"] == 0
    assert implement["failure_rate"] == 0.0

    # feature scope: two non-terminal runs only ⇒ zero terminal feature-wide.
    two_unresolved = [
        json.dumps({"event_id": "e9001", "at": _at("e9001"), "run_id": "r901",
                    "stage": "implement", "type": "run_dispatched",
                    "payload": _dispatch("t-a", ANCHOR_R3)}),
        json.dumps({"event_id": "e9002", "at": _at("e9002"), "run_id": "r901",
                    "stage": "implement", "type": "state_transition",
                    "payload": {"from": "pending", "to": "running",
                                "trigger": "session-bound"}}),
        json.dumps({"event_id": "e9003", "at": _at("e9003"), "run_id": "r902",
                    "stage": "implement", "type": "run_dispatched",
                    "payload": _dispatch("t-b", ANCHOR_R4)}),
    ]
    feat = fold_ledger(two_unresolved)["aggregates"]["by_feature"]
    assert feat["terminal_runs"] == 0
    assert feat["failure_rate"] == 0.0

    empty = fold_ledger([])
    assert empty["aggregates"]["by_feature"]["terminal_runs"] == 0
    assert empty["aggregates"]["by_feature"]["failure_rate"] == 0.0


def test_failure_rate_failed_over_terminal_denominator_reported():
    # data-model §7 L150: failure_rate = failed / terminal-state runs, with
    # the denominator (terminal_runs) reported ALONGSIDE so the rate is
    # never ambiguous. Cancelled IS terminal but NOT failed.
    result = _golden()
    by_stage = result["aggregates"]["by_stage"]
    # plan: 1 failed / 1 terminal ⇒ 1.0
    assert by_stage["plan"]["failure_rate"] == 1.0
    assert by_stage["plan"]["terminal_runs"] == 1
    # metrics: 0 failed / 1 terminal (cancelled) ⇒ 0.0
    assert by_stage["metrics"]["failure_rate"] == 0.0
    assert by_stage["metrics"]["terminal_runs"] == 1
    # feature-wide: 1 failed / 4 terminal ⇒ 0.25
    feat = result["aggregates"]["by_feature"]
    assert feat["failure_rate"] == 0.25
    assert feat["terminal_runs"] == 4
    # terminal_runs is consistent with by_state (terminal = verified+failed+cancelled)
    assert feat["terminal_runs"] == sum(
        feat["by_state"].get(s, 0) for s in TERMINAL_STATES)


def test_t16a_token_sums_take_every_non_null_value():
    # T16(a) (data-model §7 L152; surface §2.2 L82): token sums take EVERY
    # non-null value of each field — a degraded run carries no token data,
    # so its contribution is ZERO as an AUTOMATIC consequence (null
    # skipped), not by an exclusion rule. Pass-through, no conversion
    # (FR-019): values are the exact fixture ints. The duplicate keyed line
    # (e0007) must NOT double-count r001: 1510, not 2510.
    feat = _golden()["aggregates"]["by_feature"]
    assert feat["tokens"] == {"input": 1510, "output": 305, "reasoning": 75,
                              "cache_read": 10}
    assert isinstance(feat["tokens"]["input"], int)   # pass-through, no rescale


def test_t16b_duration_sum_includes_degraded_runs():
    # T16(b): the duration sum includes EVERY non-null ``duration_s`` —
    # INCLUDING degraded runs (reported real data; excluding it would break
    # sum-consistency). Golden: 120 + 60 + 42.5 (degraded r003) + 45 =
    # 267.5; r004/r005 null ⇒ skipped. Also at stage scope: ``implement``
    # carries ONLY the degraded run's 42.5.
    result = _golden()
    feat = result["aggregates"]["by_feature"]
    assert feat["duration_s"] == 267.5
    assert result["aggregates"]["by_stage"]["implement"]["duration_s"] == 42.5
    # the degraded per-run duration survives the fold (not zeroed, not dropped)
    assert _run(result, "r003")["duration_s"] == 42.5


def test_t16c_top_consumers_requires_all_four_token_fields():
    # T16(c): the ``token_sum_reported`` ranking metric requires all four
    # token fields present ⇒ r003 (degraded — tokens null) is NATURALLY
    # absent from top_consumers; r004/r005 (missing backfill) likewise.
    # The absence is evidenced ONLY by the degraded_backfills entries + the
    # labeled metric (R2-F3 — asserted in test_exact_key_sets_r2_f3).
    feat = _golden()["aggregates"]["by_feature"]
    ranked = [e["run_id"] for e in feat["top_consumers"]]
    assert "r003" not in ranked
    assert "r004" not in ranked and "r005" not in ranked
    assert ranked == ["r001", "r002", "r006"]   # desc by token_sum_reported


def test_idempotent_duplicate_line_not_double_counted():
    # The T20 hidden-key residual path (data-model §6 L128/L134) can leave
    # an idempotent duplicate keyed line (e0007 re-appends e0005's exact
    # payload). Fold is last-wins per run ⇒ r001's folded values unchanged;
    # aggregates count r001 ONCE (tokens.input 1510, not 2510); r001's last
    # line is still commit_landed e0008 (the duplicate sits mid-run).
    result = _golden()
    r1 = _run(result, "r001")
    assert r1["tokens"] == TOKENS_R1
    assert r1["ended_at"] == "2026-12-30T12:00:00Z"
    assert r1["duration_s"] == 120
    assert r1["last_event"] == {"event_id": "e0008", "type": "commit_landed",
                                "at": _at("e0008")}
    feat = result["aggregates"]["by_feature"]
    assert feat["tokens"]["input"] == 1510   # NOT 2510 — no double count
    assert feat["duration_s"] == 267.5       # NOT 387.5


def test_sum_consistency_per_run_values_summed_nulls_skipped():
    # SC-004/US3-AS4 (spec L70/L151; surface §2.2 L85): sum-consistency =
    # aggregates equal the per-run fold values summed, NULLS SKIPPED, over
    # the participation set. Cross-check BOTH views against each other (the
    # hardcoded EXPECTED_* constants already pin the independent replay in
    # test_golden_aggregates_full).
    result = _golden()
    runs = result["runs"]
    feat = result["aggregates"]["by_feature"]
    for field in TOKENS_KEYS:
        expected = sum(r["tokens"][field] for r in runs
                       if r["tokens"] is not None)
        assert feat["tokens"][field] == expected
    assert feat["duration_s"] == sum(r["duration_s"] for r in runs
                                     if r["duration_s"] is not None)
    assert feat["runs"] == len(runs)
    assert feat["by_state"] == {
        s: sum(1 for r in runs if r["status"] == s)
        for s in {r["status"] for r in runs}
    }
    # per-stage scopes agree with their runs too (top-N scoping, §2.2 L86).
    for stage, scope in result["aggregates"]["by_stage"].items():
        stage_runs = [r for r in runs if r["stage"] == stage]
        assert scope["runs"] == len(stage_runs)
        assert scope["duration_s"] == sum(r["duration_s"] for r in stage_runs
                                          if r["duration_s"] is not None)
        for field in TOKENS_KEYS:
            assert scope["tokens"][field] == sum(
                r["tokens"][field] for r in stage_runs
                if r["tokens"] is not None)


def test_top_consumers_default_n3_labeled_sum_desc():
    # FR-017 default N=3 (surface §2.2 L84): top_consumers = top-3 by
    # ``token_sum_reported`` — the sum of the four REPORTED fields as
    # reported, EXPLICITLY LABELED; NO OTel semconv composite is invented
    # (FR-019 no-conversion; research R7). Descending order.
    result = _golden()
    top = result["aggregates"]["by_feature"]["top_consumers"]
    assert top == [
        {"run_id": "r001", "token_sum_reported": 1250},
        {"run_id": "r002", "token_sum_reported": 635},
        {"run_id": "r006", "token_sum_reported": 15},
    ]
    # the labeled metric is exactly the per-run reported-field sum
    r1 = _run(result, "r001")
    assert top[0]["token_sum_reported"] == sum(r1["tokens"].values())
    r2 = _run(result, "r002")
    assert top[1]["token_sum_reported"] == sum(r2["tokens"].values())


def test_top_n_boundaries_and_refusal():
    # surface §2.2 L84 + §3 L94: bound 1..100. N=1/N=2 truncate the ranking;
    # N=100 does NOT invent entries beyond the qualifying runs (only 3 runs
    # carry all four token fields); out-of-range ⇒ typed
    # WORKFLOW_VALIDATION_ERROR (T019's boundary rides the same check).
    lines = golden_lines()
    top1 = fold_ledger(lines, top_n=1)["aggregates"]["by_feature"]["top_consumers"]
    assert [e["run_id"] for e in top1] == ["r001"]
    top2 = fold_ledger(lines, top_n=2)["aggregates"]["by_feature"]["top_consumers"]
    assert [e["run_id"] for e in top2] == ["r001", "r002"]
    top100 = fold_ledger(lines, top_n=100)["aggregates"]["by_feature"]["top_consumers"]
    assert len(top100) == 3
    for bad in (0, 101):
        with pytest.raises(ServiceError) as excinfo:
            fold_ledger(lines, top_n=bad)
        assert excinfo.value.code == "WORKFLOW_VALIDATION_ERROR"


# ===========================================================================
# F. Shape / purity pins (R2-F3; FR-018; determinism; P5 empty shape)
# ===========================================================================

def test_exact_key_sets_r2_f3():
    # R2-F3 carrier pin (tasks.md §Absorb L43–L45): the result carries
    # EXACTLY the keys of surface-contracts §2.2 + data-model §7 tables —
    # NO additional field anywhere expresses degraded absence (no
    # ``degraded`` flag, no ranking-absence marker, nothing beyond the two
    # tables). Every nested shape is asserted exact; the degraded run's
    # absence from top_consumers is evidenced ONLY by the
    # degraded_backfills entry + the labeled token_sum_reported metric.
    result = _golden()
    # fold top level — the four core sections, nothing else (tool-envelope
    # keys ok/feature/ledger_present/warnings are the SERVICE's, T019).
    assert set(result) == RESULT_KEYS
    # per-run entry — EVERY §7 field (T21), no more, no less.
    for entry in result["runs"]:
        assert set(entry) == RUN_ENTRY_KEYS
        assert set(entry["last_event"]) == LAST_EVENT_KEYS
        assert "degraded" not in entry        # absence never a field
        assert "backfill_degraded" not in entry
    # unresolved entries.
    for entry in result["unresolved"]:
        assert set(entry) == UNRESOLVED_ENTRY_KEYS
        assert set(entry["last_event"]) == LAST_EVENT_KEYS
    # aggregates — exactly by_stage + by_feature; each scope exactly the
    # §2.2 key set; tokens exactly the four semconv fields; top_consumers
    # entries exactly {run_id, token_sum_reported} (no absence marker).
    assert set(result["aggregates"]) == AGGREGATES_KEYS
    scopes = [*result["aggregates"]["by_stage"].values(),
              result["aggregates"]["by_feature"]]
    for scope in scopes:
        assert set(scope) == SCOPE_KEYS
        assert set(scope["tokens"]) == TOKENS_KEYS
        for tc in scope["top_consumers"]:
            assert set(tc) == TOP_CONSUMER_KEYS
            assert "absent_reason" not in tc
    # degraded_backfills entries — exactly {run_id, notes, backfill}.
    for entry in result["degraded_backfills"]:
        assert set(entry) == DEGRADED_ENTRY_KEYS
    assert result["degraded_backfills"] == EXPECTED_DEGRADED


def test_empty_ledger_zeroed_aggregates():
    # surface §2.1 step 2 (L25, [ASSUMPTION P5]): zero lines ⇒ empty lists
    # + ZEROED aggregates — an empty result, NOT an error (the service
    # decides ledger_present; fold itself never raises on emptiness).
    # T19 at feature level: terminal_runs 0 ⇒ failure_rate 0.0.
    result = fold_ledger([])
    assert set(result) == RESULT_KEYS
    assert result["runs"] == []
    assert result["unresolved"] == []
    assert result["degraded_backfills"] == []
    assert result["aggregates"] == {
        "by_stage": {},
        "by_feature": {"runs": 0, "by_state": {}, "failure_rate": 0.0,
                       "terminal_runs": 0, "tokens": TOKENS_ZERO,
                       "duration_s": 0, "top_consumers": []},
    }


def test_determinism_and_input_purity():
    # Pure function (plan D-11; research R7): same input ⇒ identical output,
    # every time; the input lines are NEVER mutated (fold works on copies).
    lines = golden_lines()
    before = list(lines)
    first = fold_ledger(lines)
    second = fold_ledger(lines)
    assert first == second
    assert lines == before   # no mutation of the caller's input


def test_signature_pure_no_fs_affordance():
    # FR-018 (spec L121) unit anchor: the signature carries NO
    # path/feature/ledger parameter ⇒ the fold structurally cannot touch
    # the filesystem (the byte-identity assertion over the feature directory
    # rides T021/US3-AS5 at the tool boundary).
    sig = inspect.signature(fold_ledger)
    assert list(sig.parameters) == ["lines", "top_n"]
    assert sig.parameters["top_n"].default == 3   # FR-017/rule 16 default N
