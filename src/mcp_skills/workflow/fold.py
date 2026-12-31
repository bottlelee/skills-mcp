"""Pure fold replay + aggregation over raw ledger lines — 004-mcp-workflow-tools (T018).

Executable spec: ``tests/unit/test_workflow_fold.py`` (T017 — the golden
SC-004 corpus + fold-rule / degraded-honesty / corrupt-line / aggregate /
purity matrix) pins the API surface; this module conforms to it without
editing it. Normative sources:

* ``specs/004-mcp-workflow-tools/data-model.md`` — §1 (the WorkflowEvent
  line schema: the six envelope keys), §6 (the corrupt-line model — corrupt
  iff (1) JSON parse fails, (2) the line-schema type check fails
  (non-object / missing envelope keys / wrong-typed envelope), or (3) the
  envelope violates the CONTRACT FORMAT: ``event_id`` fails ``^e\\d{4}$``,
  ``run_id`` fails ``^r\\d{3}$``, ``type`` outside the 7-value set, ``stage``
  outside the 14-value set — T22; fold/query over ANY corrupt line fails
  closed naming the line), §7 (the RunFoldedView field table — EVERY field
  materialized in the per-run entry; Aggregates; the T16 sum-participation
  rule (a)/(b)/(c)).
* ``contracts/ledger-contract.md`` — §2 (enums), §3.3 (``tokens`` null +
  notes = the valid degraded record — A8: backfilled-without-data, never
  missing, never silent zero), §3.4 (``metrics_backfilled`` does NOT require
  a prior ``session_bound`` — the degraded-unbound edge ⇒ null session), the
  FOLD DEFINITION (status = last ``state_transition.to``; ``ended_at`` /
  ``duration_s`` / ``tokens`` = the LAST ``metrics_backfilled`` — last wins;
  ``session_id`` = ``session_bound``).
* ``contracts/workflow-surface-contracts.md`` — §2.1 steps 3–6 (whole-file
  read WITHOUT lock — rename atomicity guarantees a complete file, FR-008;
  ANY corrupt line ⇒ ``WORKFLOW_LEDGER_CORRUPT`` naming the line (number +
  byte offset + truncated excerpt), fail closed, never a silently-skipped
  result; fold; aggregate per stage AND feature-wide), §2.2 (the result
  shape — per-run entry carries EVERY §7 field incl. ``notes`` (T21);
  degraded notes surface in BOTH the per-run entry AND
  ``degraded_backfills``, SAME value; unresolved COMPLETE, not sample-based
  (SC-008); ``token_sum_reported`` = sum of the four REPORTED fields,
  explicitly labeled — no absence marker (R2-F3); top-N scoped per stage and
  feature-wide; sum-consistency = aggregates equal per-run fold values
  summed, NULLS SKIPPED), §3 (error-code catalog).
* ``spec.md`` — FR-016 (fold definition), FR-017 (aggregates; top-N default
  3), FR-018 (strictly read-only), FR-019 (OTel GenAI semconv pass-through,
  no conversion; degraded reported as backfilled-without-data), FR-020
  (fail closed on corrupt history — typed, names the line), SC-004 (fold
  fidelity), SC-008 (recovery visibility), US3-AS2 (degraded honesty),
  US3-AS6 (fail-closed corruption refusal).

Purity (plan D-11; research R7): NO filesystem, NO clock, NO randomness, NO
state — :func:`fold_ledger` replays the GIVEN lines and returns a fresh
result; the input list is never mutated. The whole-file READ (no lock — the
caller's responsibility, FR-008/surface §2.1 step 3) happens upstream in the
service layer (T019), which splits with ``splitlines()`` semantics (no
trailing-newline artifacts); the signature carries no path/feature
affordance, so the fold structurally cannot touch the filesystem (FR-018
unit anchor).

Zero-invention: the corrupt-line class definition is SHARED (tasks
§Implementation notes — single definition, no duplication): enums and id
formats are imported from ``workflow.contract`` (T005) and never
re-invented here.
"""
from __future__ import annotations

import json

from mcp_skills.service import ServiceError

from mcp_skills.workflow.contract import (
    CODE_VALIDATION_ERROR,
    EVENT_ID_RE,
    EVENT_TYPES,
    RUN_ID_RE,
    STAGES,
    TERMINAL_STATES,
)

__all__ = ["fold_ledger"]

# ============================================================================
# Constants (workflow-surface-contracts.md §2.2/§3; data-model §6/§7)
# ============================================================================

#: Catalog code (surface §3): metrics fold over ANY corrupt line fails
#: closed — the message names the offending line (FR-020/US3-AS6).
CODE_LEDGER_CORRUPT = "WORKFLOW_LEDGER_CORRUPT"

#: The six envelope keys of the line schema (data-model §1). ``payload`` is
#: the dict-typed one; the other five are strings.
_ENVELOPE_STR_KEYS = ("event_id", "at", "run_id", "stage", "type")
_ENVELOPE_KEYS = (*_ENVELOPE_STR_KEYS, "payload")

#: The four OTel GenAI semconv token fields (ledger-contract §3.3) —
#: pass-through, no conversion/rescaling (FR-019).
_TOKEN_FIELDS = ("input", "output", "reasoning", "cache_read")

#: ``top_n`` bound (surface §2.2 L84/L94: bound 1..100; default 3 —
#: FR-017/rule 16). Out-of-range ⇒ WORKFLOW_VALIDATION_ERROR (T019's
#: boundary rides the same check).
_TOP_N_MIN = 1
_TOP_N_MAX = 100

#: Default status for a run whose lines carry no ``state_transition``
#: (data-model §7 L143: "``pending`` when only a dispatch exists"; FR-016;
#: spec edge L83).
_DEFAULT_STATUS = "pending"

#: Truncated-excerpt byte cap for corrupt-line messages. The exact excerpt
#: format is NOT machine-pinned (T017 docstring) — surface §2.1 step 4
#: requires the excerpt to be present and truncated.
_EXCERPT_MAX_BYTES = 120


# ============================================================================
# Typed refusals (surface §3 catalog)
# ============================================================================

def _refuse_top_n(top_n) -> None:
    """``top_n`` bound check (1..100, int — bool excluded per the house
    convention, contract.py ``validate_round`` style). Out-of-range ⇒
    WORKFLOW_VALIDATION_ERROR (surface §3 L94: "top_n out of bound")."""
    if (isinstance(top_n, bool) or not isinstance(top_n, int)
            or not (_TOP_N_MIN <= top_n <= _TOP_N_MAX)):
        raise ServiceError(
            CODE_VALIDATION_ERROR,
            f"top_n must be an int in {_TOP_N_MIN}..{_TOP_N_MAX} "
            f"(FR-017/rule 16; surface §2.2 L84), got {top_n!r}")


def _excerpt(raw: str) -> str:
    """Truncated excerpt of a raw ledger line (utf-8 bytes) — the corrupt
    refusal names the line with number + byte offset + excerpt (tasks T018;
    FR-020). Slicing is utf-8-safe (mid-character boundaries decode with
    replacement)."""
    data = raw.encode("utf-8")
    if len(data) <= _EXCERPT_MAX_BYTES:
        return raw
    return data[:_EXCERPT_MAX_BYTES].decode("utf-8", errors="replace") + "…"


def _refuse_corrupt(lineno: int, offset: int, raw: str, detail: str) -> None:
    """FR-020/US3-AS6 fail-closed typed refusal: names the ACTUAL 1-based
    line number (machine-pinned by T017), the byte offset of the line's
    first byte within the ledger (each preceding line contributes its
    utf-8 length + 1 newline separator — informational, format not
    machine-pinned) and the truncated excerpt, plus the corrupt CLASS.
    NO partial result is ever returned (the raise discards everything)."""
    raise ServiceError(
        CODE_LEDGER_CORRUPT,
        f"corrupt ledger line {lineno} (byte offset {offset}; excerpt: "
        f"{_excerpt(raw)!r}): {detail} — the metrics fold fails closed on "
        f"ANY corrupt line (FR-020/US3-AS6): no result is ever returned, "
        f"never a silently-skipped one. Repair is a manual/orchestrator "
        f"decision (A12/N2).")


# ============================================================================
# Line scan — parse + corrupt classification (data-model §6, three classes)
# ============================================================================

def _scan_line(raw: str, lineno: int, offset: int) -> dict:
    """Parse one raw JSONL line and classify it; returns the parsed
    envelope dict. The three data-model §6 corrupt classes are checked IN
    ORDER (parse → type-check → contract-format); the FIRST violation
    raises the typed corrupt refusal (fail closed). Well-formedness here =
    passes ALL THREE checks — the same definition the registration scan
    consumes (tasks §Implementation notes: shared single definition)."""
    # Class (1) — JSON parse fails.
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        _refuse_corrupt(lineno, offset, raw,
                        f"JSON parse failed ({exc})")
    # Class (2) — line-schema type check fails: non-object / missing
    # envelope keys / wrong-typed envelope (data-model §6 L120).
    if not isinstance(parsed, dict):
        _refuse_corrupt(lineno, offset, raw,
                        f"line-schema type check failed: expected a JSON "
                        f"object (dict), got {type(parsed).__name__}")
    for key in _ENVELOPE_KEYS:
        if key not in parsed:
            _refuse_corrupt(lineno, offset, raw,
                            f"line-schema type check failed: missing "
                            f"envelope key {key!r} (data-model §1)")
    for key in _ENVELOPE_STR_KEYS:
        if not isinstance(parsed[key], str):
            _refuse_corrupt(lineno, offset, raw,
                            f"line-schema type check failed: envelope key "
                            f"{key!r} must be a string, got "
                            f"{type(parsed[key]).__name__}")
    if not isinstance(parsed["payload"], dict):
        _refuse_corrupt(lineno, offset, raw,
                        f"line-schema type check failed: payload must be a "
                        f"JSON object (dict), got "
                        f"{type(parsed['payload']).__name__}")
    # Class (3) — envelope CONTRACT-FORMAT violation (T22 — closes the
    # classification vacuum): well-formed JSON, type-check-clean, but the
    # id/type/stage values violate the contract formats.
    if not EVENT_ID_RE.fullmatch(parsed["event_id"]):
        _refuse_corrupt(lineno, offset, raw,
                        f"contract-format violation: event_id "
                        f"{parsed['event_id']!r} fails ^e\\d{{4}}$ "
                        f"(data-model §6)")
    if not RUN_ID_RE.fullmatch(parsed["run_id"]):
        _refuse_corrupt(lineno, offset, raw,
                        f"contract-format violation: run_id "
                        f"{parsed['run_id']!r} fails ^r\\d{{3}}$ "
                        f"(data-model §6)")
    if parsed["type"] not in EVENT_TYPES:
        _refuse_corrupt(lineno, offset, raw,
                        f"contract-format violation: type "
                        f"{parsed['type']!r} is outside the seven-value "
                        f"set (ledger-contract §2)")
    if parsed["stage"] not in STAGES:
        _refuse_corrupt(lineno, offset, raw,
                        f"contract-format violation: stage "
                        f"{parsed['stage']!r} is outside the 14-value "
                        f"stage set (T15/T22; ledger-contract §2)")
    return parsed


def _scan(lines) -> list[dict]:
    """Scan the WHOLE ledger line set (fail closed on the FIRST corrupt
    line in file order — head, middle and tail alike; the scan never stops
    early or silently skips). Returns the parsed envelopes in file order."""
    records: list[dict] = []
    offset = 0
    for lineno, raw in enumerate(lines, 1):
        records.append(_scan_line(raw, lineno, offset))
        offset += len(raw.encode("utf-8")) + 1   # line bytes + \n separator
    return records


# ============================================================================
# Fold replay (FR-016; the ledger contract's fold definition)
# ============================================================================

def _new_run_state() -> dict:
    """Per-run fold accumulator. Identity fields come from the LAST
    ``run_dispatched`` (last wins — a T20-residual duplicate keyed line
    carries an identical payload); ``session_id`` from ``session_bound``;
    the last ``state_transition.to`` and the LAST ``metrics_backfilled``
    payload drive status/metrics; ``last_event`` tracks the run's last
    line (recovery-scan aid, SC-008)."""
    return {
        "identity": None,          # run_dispatched payload | None
        "stage": None,             # run_dispatched ENVELOPE stage | None
        "session_id": None,        # session_bound payload session_id
        "to": None,                # last state_transition.to | None
        "backfill": None,          # last metrics_backfilled payload | None
        "last_event": None,        # {event_id, type, at} of the last line
    }


def _apply_line(state: dict, parsed: dict) -> None:
    """Apply ONE well-formed line to the run accumulator (file order)."""
    typ = parsed["type"]
    payload = parsed["payload"]
    # Every line updates the run's last known event — including
    # ledger_migrated/recovery_scan (they carry no fold state, but they
    # ARE the run's last line when nothing follows them).
    state["last_event"] = {"event_id": parsed["event_id"], "type": typ,
                           "at": parsed["at"]}
    if typ == "run_dispatched":
        state["identity"] = payload
        state["stage"] = parsed["stage"]
    elif typ == "session_bound":
        # session_id comes from session_bound ONLY — backfill-carried
        # session ids (payload fields) are NEVER promoted (§7 L145).
        state["session_id"] = payload.get("session_id")
    elif typ == "state_transition":
        state["to"] = payload.get("to")
    elif typ == "metrics_backfilled":
        state["backfill"] = payload   # last wins (§7 L146)


def _run_entry(run_id: str, state: dict) -> dict:
    """Materialize ONE per-run entry — EVERY field of the data-model §7
    table (L140–L148), no more and no less (R2-F3: absence is NEVER a
    field — no ``degraded`` flag, no ranking-absence marker)."""
    identity = state["identity"]
    payload = identity if identity is not None else {}
    # blocked_by normalization (§7 L142): absent ⇒ [], explicit null ⇒ [],
    # list ⇒ verbatim.
    blocked_by = payload.get("blocked_by")
    backfill = state["backfill"]
    if backfill is None:
        # ``missing`` — no backfill event at all: null metrics, no notes,
        # no degraded_backfills entry (distinct from degraded — FR-019).
        ended_at = duration_s = tokens = notes = None
        backfill_class = "missing"
    else:
        ended_at = backfill.get("ended_at")
        duration_s = backfill.get("duration_s")
        tokens = backfill.get("tokens")
        if tokens is None:
            # ``degraded`` — null tokens + notes = the valid degraded
            # record (A8): reported as backfilled-without-data, NEVER
            # missing, NEVER silent zero (FR-019/US3-AS2). Notes surface
            # HERE and in degraded_backfills — SAME value (T21).
            backfill_class = "degraded"
            notes = backfill.get("notes")
        else:
            backfill_class = "full"
            # null unless the last backfill is degraded (§7 L147) — a full
            # backfill's own notes never leak into the entry.
            notes = None
    status = state["to"] if state["to"] is not None else _DEFAULT_STATUS
    return {
        "run_id": run_id,
        "stage": state["stage"],
        "task_id": payload.get("task_id"),
        "round": payload.get("round"),
        "skill": payload.get("skill"),
        "agent": payload.get("agent"),
        "model": payload.get("model"),
        "constitution_hash": payload.get("constitution_hash"),
        "skill_version": payload.get("skill_version"),
        "anchor": payload.get("anchor"),
        "blocked_by": blocked_by if isinstance(blocked_by, list) else [],
        "status": status,
        # resolved ⇔ status ∈ terminal set (§7 L144; shared TERMINAL_STATES).
        "resolved": status in TERMINAL_STATES,
        "session_id": state["session_id"],
        "ended_at": ended_at,
        "duration_s": duration_s,
        "tokens": tokens,
        "backfill": backfill_class,
        "notes": notes,
        "last_event": state["last_event"],
    }


# ============================================================================
# Aggregation (FR-017; data-model §7 L150–L152 — T16 participation, T19)
# ============================================================================

def _aggregate_scope(scope_runs: list[dict], top_n: int) -> dict:
    """Aggregate ONE scope (a stage's runs, or feature-wide). ``scope_runs``
    are materialized per-run entries. Sum participation follows T16:
    (a) token sums take EVERY non-null field value — a degraded/missing
    run's zero token contribution is an AUTOMATIC consequence (null
    skipped), not an exclusion rule; (b) the duration sum includes EVERY
    non-null ``duration_s`` INCLUDING degraded runs; (c) the top-N ranking
    metric requires all four token fields ⇒ such runs are NATURALLY absent
    — no absence marker (R2-F3). Sum-consistency = aggregates equal the
    per-run fold values summed, NULLS SKIPPED (SC-004/US3-AS4)."""
    by_state: dict = {}
    terminal_runs = 0
    tokens = {field: 0 for field in _TOKEN_FIELDS}
    duration_s = 0
    for run in scope_runs:
        status = run["status"]
        by_state[status] = by_state.get(status, 0) + 1
        if status in TERMINAL_STATES:
            terminal_runs += 1
        if run["tokens"] is not None:
            for field in _TOKEN_FIELDS:
                tokens[field] += run["tokens"].get(field, 0)
        if run["duration_s"] is not None:
            duration_s += run["duration_s"]
    failed = by_state.get("failed", 0)
    # T19: terminal_runs == 0 ⇒ failure_rate 0.0 — NO division performed;
    # the denominator 0 is reported alongside (terminal_runs). A normal
    # early-workflow state must never route to INTERNAL_ERROR.
    failure_rate = (failed / terminal_runs) if terminal_runs else 0.0
    # top-N by the EXPLICITLY LABELED token_sum_reported (sum of the four
    # reported fields as reported — no OTel composite invented, FR-019/
    # research R7). Descending; run_id ascending breaks ties (determinism).
    # N=100 does NOT invent entries beyond the qualifying runs.
    ranked = [run for run in scope_runs if run["tokens"] is not None]
    ranked.sort(key=lambda run: (-sum(run["tokens"].values()), run["run_id"]))
    top_consumers = [
        {"run_id": run["run_id"],
         "token_sum_reported": sum(run["tokens"].values())}
        for run in ranked[:top_n]
    ]
    return {
        "runs": len(scope_runs),
        "by_state": by_state,
        "failure_rate": failure_rate,
        "terminal_runs": terminal_runs,
        "tokens": tokens,
        "duration_s": duration_s,
        "top_consumers": top_consumers,
    }


# ============================================================================
# Public API
# ============================================================================

def fold_ledger(lines, top_n: int = 3) -> dict:
    """Replay raw ledger lines into the folded metrics result (FR-016/
    FR-017/FR-019/FR-020; data-model §7; surface §2.1 steps 3–6 + §2.2).

    Args:
        lines: the ledger's RAW JSONL lines (``list[str]``, unparsed —
            this module owns the parse + corrupt scan). The whole-file
            read WITHOUT lock is the caller's (service's) responsibility:
            rename atomicity guarantees a complete file (FR-008). Split
            with ``splitlines()`` semantics — no trailing-newline
            artifacts.
        top_n: top-N ranking size, default 3 (FR-017/rule 16); bound
            1..100 — out-of-range ⇒ ``ServiceError(
            WORKFLOW_VALIDATION_ERROR)``.

    Returns:
        dict with EXACTLY the four core result keys ``runs`` (ascending
        ``run_id``; every per-run entry carries EVERY data-model §7 field
        — 20 keys, T21), ``unresolved`` (COMPLETE, not sample-based —
        SC-008/US3-AS3), ``aggregates`` (``by_stage`` for every stage
        carrying runs + ``by_feature``), ``degraded_backfills`` (one entry
        per run whose LAST backfill is degraded — superseded degraded#1s
        drop out via last-wins). The tool-envelope keys (``ok``/
        ``feature``/``ledger_present``/``warnings``) are the SERVICE's
        concern (T019), never this module's.

    Raises:
        ServiceError: ``WORKFLOW_VALIDATION_ERROR`` when ``top_n`` is out
            of 1..100; ``WORKFLOW_LEDGER_CORRUPT`` on the FIRST corrupt
            line in file order — the message names the 1-based line number
            + byte offset + truncated excerpt + the corrupt class
            (FR-020/US3-AS6; fail closed: NO partial result is ever
            returned, never a silently-skipped one).

    PURE (plan D-11; research R7): no fs, no clock, no randomness, no
    state; deterministic (same input ⇒ identical output); the input lines
    are never mutated.
    """
    _refuse_top_n(top_n)
    records = _scan(lines)

    # Fold replay — file order; runs keyed by run_id (insertion-ordered).
    runs: dict[str, dict] = {}
    for parsed in records:
        run_id = parsed["run_id"]
        state = runs.get(run_id)
        if state is None:
            state = runs[run_id] = _new_run_state()
        _apply_line(state, parsed)

    # Materialize entries ascending by run_id (determinism pin; the fixed
    # 3-digit width makes lexicographic == numeric order).
    entries = [_run_entry(run_id, runs[run_id])
               for run_id in sorted(runs)]

    # Unresolved — runs lacking terminal state, COMPLETE with their last
    # known event (SC-008/US3-AS3; the recovery-scan aid).
    unresolved = [
        {"run_id": run["run_id"], "stage": run["stage"],
         "status": run["status"], "last_event": run["last_event"]}
        for run in entries if not run["resolved"]
    ]

    # Degraded backfills — one entry per run whose LAST backfill is
    # degraded (FR-019/US3-AS2; T21: the notes value is the SAME string
    # as the per-run entry's).
    degraded_backfills = [
        {"run_id": run["run_id"], "notes": run["notes"],
         "backfill": run["backfill"]}
        for run in entries if run["backfill"] == "degraded"
    ]

    # Aggregates — per stage (only stages carrying runs) AND feature-wide
    # (FR-017; the empty ledger yields by_stage {} + zeroed by_feature —
    # an empty result, NOT an error, [ASSUMPTION P5]).
    by_stage_runs: dict = {}
    for run in entries:
        by_stage_runs.setdefault(run["stage"], []).append(run)
    aggregates = {
        "by_stage": {stage: _aggregate_scope(scope_runs, top_n)
                     for stage, scope_runs in by_stage_runs.items()},
        "by_feature": _aggregate_scope(entries, top_n),
    }

    return {
        "runs": entries,
        "unresolved": unresolved,
        "aggregates": aggregates,
        "degraded_backfills": degraded_backfills,
    }