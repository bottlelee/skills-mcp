"""RED contract-test matrix — 004-mcp-workflow-tools T003 (hyperdrive rule 12a).

EXECUTABLE SPEC for ``src/mcp_skills/workflow/contract.py`` (T005, not yet
landed). This file is deliberately RED: the top-level import below fails at
collection time with ``ModuleNotFoundError`` until T005 implements the module.
T005 must green-flip this matrix WITHOUT editing it.

Pinned API surface (names/signatures fixed here; T005 conforms):

* ``EVENT_TYPES`` / ``STAGES`` / ``STATES`` / ``TERMINAL_STATES`` /
  ``LEGAL_TRANSITIONS`` — enum constants (sets; ``LEGAL_TRANSITIONS`` is a
  set of ``(from, to)`` tuples) per data-model.md §1/§1.1/§2 and
  ledger-contract.md §2.
* ``META_MAX_BYTES`` — reused verbatim from ``mcp_skills.service``
  (FR-012 zero-invention; ``service.py`` line 49).
* ``MAX_ATTEMPTS_PER_TASK`` — the per-task attempt cap (constant, A10).
* ``WARNING_LEDGER_CORRUPT`` / ``WARNING_DUPLICATE_DIVERGENT`` /
  ``WARNING_GATE_UNKNOWN_FIELD`` — machine-matchable warning-token
  constants (workflow-surface-contracts.md §3, stable prefixes).
* ``EVENT_ID_RE`` / ``RUN_ID_RE`` — compiled format regexes
  (``^e\\d{4}$`` / ``^r\\d{3}$``, data-model.md §1/§6).
* ``next_event_id(existing_ids)`` / ``next_run_id(existing_ids)`` —
  allocation math: one past the highest WELL-FORMED id; overflow past
  ``e9999``/``r999`` fails closed with ``WORKFLOW_ID_EXHAUSTED``
  (FR-003/FR-010; ledger-contract.md §4).
* ``validate_round(existing_rounds, proposed_round)`` — round-discipline
  helper: round == max(existing)+1 with ``max(∅) := 0`` (T18), capped at
  ``MAX_ATTEMPTS_PER_TASK``; violation ⇒ ``WORKFLOW_ROUND_VIOLATION``
  (FR-007; data-model.md §3).
* ``validate_payload(event_type, payload)`` — per-type payload validator
  (data-model.md §1.1; ledger-contract.md §3): strict required keys/types/
  enums; unknown keys REFUSED naming the key (R10/[ASSUMPTION P7]).

Error carrier: refusals raise ``mcp_skills.service.ServiceError`` — the
codebase's single typed-error mechanism, already mapped to the
``{ok:false, error, message}`` envelope (FR-021; T010's envelope shaping
reuses ``_ok``/``_fail``/``_wrap``). Codes come from the catalog in
workflow-surface-contracts.md §3: ``WORKFLOW_VALIDATION_ERROR``,
``WORKFLOW_ID_EXHAUSTED``, ``WORKFLOW_ROUND_VIOLATION``. Every refusal
message names the offending field/value (surface-contracts §3).

Pure, no fs: no tmp_path, no directories, no fixture — a memory-only
validation matrix (T003 dispatch constraint).
"""
from __future__ import annotations

import copy
import re

import pytest

# --- the module under test does not exist yet (T005 owns it) ---------------
# This import IS the intended red: pytest reports a collection error
# (ModuleNotFoundError) until ``src/mcp_skills/workflow/contract.py`` lands.
from mcp_skills.workflow.contract import (  # noqa: F401  (RED-first import)
    EVENT_ID_RE,
    EVENT_TYPES,
    LEGAL_TRANSITIONS,
    MAX_ATTEMPTS_PER_TASK,
    META_MAX_BYTES,
    RUN_ID_RE,
    STAGES,
    STATES,
    TERMINAL_STATES,
    WARNING_DUPLICATE_DIVERGENT,
    WARNING_GATE_UNKNOWN_FIELD,
    WARNING_LEDGER_CORRUPT,
    next_event_id,
    next_run_id,
    validate_payload,
    validate_round,
)
from mcp_skills.service import META_MAX_BYTES as SERVICE_META_MAX_BYTES
from mcp_skills.service import ServiceError

VALIDATION_CODE = "WORKFLOW_VALIDATION_ERROR"
ID_EXHAUSTED_CODE = "WORKFLOW_ID_EXHAUSTED"
ROUND_VIOLATION_CODE = "WORKFLOW_ROUND_VIOLATION"

# Global rule 4 (tasks.md) verbatim — the 14-value stage set (T15/T22/OQ-001):
# A13's 11 values + the OQ-001 adopted extension ``precheck``/``metrics``/
# ``retro``. Attack point 3: an 11-value copy-back fails the set-equality
# below (it would self-corrupt this feature's own ledger).
STAGES_LITERAL_14 = {
    "specify", "boxer-check-specify", "clarify", "plan", "boxer-check-plan",
    "tasks", "boxer-check-tasks", "implement", "boxer-accept", "triage",
    "summary", "precheck", "metrics", "retro",
}

EVENT_TYPES_LITERAL_7 = {
    "run_dispatched", "session_bound", "state_transition",
    "metrics_backfilled", "commit_landed", "recovery_scan", "ledger_migrated",
}

STATES_LITERAL_5 = {"pending", "running", "verified", "failed", "cancelled"}
TERMINAL_STATES_LITERAL_3 = {"verified", "failed", "cancelled"}

LEGAL_TRANSITIONS_LITERAL_6 = {
    ("pending", "running"), ("pending", "failed"), ("pending", "cancelled"),
    ("running", "verified"), ("running", "failed"), ("running", "cancelled"),
}

# One minimal VALID payload per type — data-model.md §1.1 (authoritative
# table) + ledger-contract.md §3. Optional keys are omitted here and
# exercised separately.
_VALID_PAYLOADS = {
    "run_dispatched": {
        "skill": "/speckit.plan",
        "task_id": "T003",
        "round": 1,
        "anchor": {"artifacts": ["specs/004-mcp-workflow-tools/plan.md"],
                   "summary": "plan anchored"},
        "constitution_hash": "9a1b2c3d4e5f",
        "skill_version": "v20",
        "agent": "implement",
        "model": "qwen4-35b-a3b",
    },
    "session_bound": {
        "session_id": "ses_abc123",
        "named": False,
        "title": "T003 RED contract matrix",
    },
    "state_transition": {
        "from": "pending",
        "to": "running",
        "trigger": "session-bound",
    },
    "metrics_backfilled": {
        "session_id": "ses_abc123",
        "ended_at": "2026-12-31T10:06:52Z",
        "duration_s": 412,
        "tokens": {"input": 81234, "output": 3210, "reasoning": 1500,
                   "cache_read": 40960},
        "notes": "backfilled from session transcript",
    },
    "commit_landed": {
        "sha": "a1b2c3d",
        "anchor": "r026·implement/T003",
    },
    "recovery_scan": {
        "findings": ["line 3: malformed token field"],
    },
    "ledger_migrated": {
        "source": "hyperdrive-ledger-v2",
        "rows": 42,
    },
}


def _valid(event_type: str) -> dict:
    """A fresh copy of the minimal valid payload for ``event_type``."""
    return copy.deepcopy(_VALID_PAYLOADS[event_type])


# ============================================================================
# 1. Enum constants (data-model.md §1/§1.1/§2; ledger-contract.md §2)
# ============================================================================

def test_event_type_enum_is_the_seven_contract_types():
    """type enum = exactly the 7 ledger-contract types (data-model §1.1)."""
    assert EVENT_TYPES == EVENT_TYPES_LITERAL_7
    assert len(EVENT_TYPES) == 7


def test_stage_enum_is_exact_set_equality_against_14_value_literal():
    """Global rule 4 (tasks.md) — EXACT SET EQUALITY against the 14-value
    literal set. Attack point 3: an 11-value copy-back (A13's pre-OQ-001
    set missing ``precheck``/``metrics``/``retro``) fails here — the
    corrupt-line format check and the server validation enum BOTH use 14
    values, else this feature's own ledger would self-corrupt (T15/T22)."""
    assert STAGES == STAGES_LITERAL_14
    assert len(STAGES) == 14


def test_state_enum_and_terminal_set():
    """state enum = 5 values; terminal = {verified, failed, cancelled}."""
    assert STATES == STATES_LITERAL_5
    assert len(STATES) == 5
    assert TERMINAL_STATES == TERMINAL_STATES_LITERAL_3
    assert TERMINAL_STATES <= STATES


def test_legal_transitions_are_the_six_exhaustive_pairs():
    """FR-005: the six legal (from, to) pairs, exhaustive (data-model §2).
    Pinned shape: a set of ``(from, to)`` tuples."""
    assert LEGAL_TRANSITIONS == LEGAL_TRANSITIONS_LITERAL_6
    assert len(LEGAL_TRANSITIONS) == 6
    for frm, to in LEGAL_TRANSITIONS:
        assert frm in STATES
        assert to in STATES


# ============================================================================
# 2. Size-bound + cap + warning-token constants (FR-012; A10; §3 catalog)
# ============================================================================

def test_meta_max_bytes_reused_verbatim_from_service():
    """FR-012 zero-invention: the workflow contract reuses the EXISTING
    ``mcp_skills.service`` constant (service.py line 49, ``2 * 1024``) —
    the same value, not a re-invented number."""
    assert META_MAX_BYTES == SERVICE_META_MAX_BYTES == 2 * 1024


def test_max_attempts_per_task_is_the_constant_3():
    """FR-007/A10: the per-task attempt cap is a CONSTANT (3), not a knob."""
    assert MAX_ATTEMPTS_PER_TASK == 3
    assert isinstance(MAX_ATTEMPTS_PER_TASK, int)


def test_warning_token_constants():
    """Surface-contracts §3: machine-matchable warning entries with stable
    token prefixes (exact strings, trailing colon included)."""
    assert WARNING_LEDGER_CORRUPT == "WORKFLOW_LEDGER_CORRUPT:"
    assert WARNING_DUPLICATE_DIVERGENT == "WORKFLOW_DUPLICATE_DIVERGENT:"
    assert WARNING_GATE_UNKNOWN_FIELD == "GATE_UNKNOWN_FIELD:"


# ============================================================================
# 3. ID format math + overflow (data-model.md §1/§6; ledger-contract.md §4;
#    FR-003/FR-010)
# ============================================================================

def test_event_id_format_regex():
    """event_id contract format ``^e\\d{4}$`` (``e0001``–``e9999``)."""
    for good in ("e0001", "e1234", "e9999"):
        assert EVENT_ID_RE.fullmatch(good), good
    for bad in ("e123", "e12345", "E0001", "x0001", "e001 ", " 1234", ""):
        assert not EVENT_ID_RE.fullmatch(bad), bad


def test_run_id_format_regex():
    """run_id contract format ``^r\\d{3}$`` (``r001``–``r999``)."""
    for good in ("r001", "r042", "r999"):
        assert RUN_ID_RE.fullmatch(good), good
    for bad in ("r01", "r0012", "R001", "x001", "r001 ", " 001", ""):
        assert not RUN_ID_RE.fullmatch(bad), bad


def test_next_event_id_is_one_past_highest_well_formed():
    """FR-003: allocation derives from the authoritative ledger — next id =
    one past the highest WELL-FORMED contract-format id (restart-safe; no
    process-local counter). Malformed ids are ignored (data-model §6)."""
    assert next_event_id([]) == "e0001"
    assert next_event_id(["e0003"]) == "e0004"
    assert next_event_id(["e0001", "e0002", "e0003"]) == "e0004"
    # out-of-order + malformed ids present ⇒ well-formed set still drives it
    assert next_event_id(["e0007", "e999x", "x1234", "1234"]) == "e0008"


def test_next_event_id_overflow_past_e9999_fails_closed():
    """FR-003: next id would exceed ``e9999`` ⇒ WORKFLOW_ID_EXHAUSTED
    (fail closed; no wrapping, no format extension)."""
    with pytest.raises(ServiceError) as ei:
        next_event_id(["e9999"])
    assert ei.value.code == ID_EXHAUSTED_CODE


def test_next_event_id_top_of_range_boundary():
    """``e9998`` ⇒ ``e9999`` is the LAST legal allocation."""
    assert next_event_id(["e9998"]) == "e9999"


def test_next_run_id_is_one_past_highest():
    """FR-010: run_id auto-allocation — next unused id after the highest
    well-formed id present (scan-derived)."""
    assert next_run_id([]) == "r001"
    assert next_run_id(["r005"]) == "r006"
    assert next_run_id(["r002", "rx1", "r0002"]) == "r003"


def test_next_run_id_overflow_past_r999_fails_closed():
    """FR-010: next id would exceed ``r999`` ⇒ WORKFLOW_ID_EXHAUSTED."""
    with pytest.raises(ServiceError) as ei:
        next_run_id(["r999"])
    assert ei.value.code == ID_EXHAUSTED_CODE


def test_next_run_id_top_of_range_boundary():
    """``r998`` ⇒ ``r999`` is the LAST legal allocation."""
    assert next_run_id(["r998"]) == "r999"


# ============================================================================
# 4. Round discipline (data-model.md §3; FR-007; T18 max(∅) := 0)
# ============================================================================

def test_first_dispatch_round_must_be_one_max_empty_is_zero():
    """T18: ``max(∅) := 0`` ⇒ a task with NO existing rounds MUST carry
    ``round = 1``; any other first-round value is refused as round≠max+1."""
    validate_round([], 1)  # the ONLY legal first-dispatch round
    for bad in (0, -1, 2, 3):
        with pytest.raises(ServiceError) as ei:
            validate_round([], bad)
        assert ei.value.code == ROUND_VIOLATION_CODE


def test_round_must_equal_max_existing_plus_one():
    """FR-007: a new run for an existing task carries round = max + 1."""
    validate_round([1], 2)
    validate_round([1, 2], 3)
    for existing, proposed in (([1], 1), ([1], 3), ([1, 2], 2), ([1, 2], 4)):
        with pytest.raises(ServiceError) as ei:
            validate_round(existing, proposed)
        assert ei.value.code == ROUND_VIOLATION_CODE


def test_round_cap_exceeded_is_refused_message_distinguishes_the_cause():
    """FR-007: round > attempt cap (3) ⇒ refusal EVEN when the round does
    equal max+1 — the message distinguishes cap-exceeded from round≠max+1
    (ledger-contract §6)."""
    with pytest.raises(ServiceError) as ei:
        validate_round([1, 2, 3], MAX_ATTEMPTS_PER_TASK + 1)
    assert ei.value.code == ROUND_VIOLATION_CODE
    assert re.search(r"cap|exceed", ei.value.message, re.IGNORECASE), (
        "cap-exceeded refusal must name the cap cause")
    # below the cap, a plain round≠max+1 violation uses the same typed code
    with pytest.raises(ServiceError) as ei:
        validate_round([1, 2, 3], 3)
    assert ei.value.code == ROUND_VIOLATION_CODE


# ============================================================================
# 5. Per-type payload validation (data-model.md §1.1; ledger-contract.md §3;
#    FR-002/FR-012; R10/[P7]/[P10]/[P11]/[P12])
# ============================================================================

@pytest.mark.parametrize("event_type", sorted(_VALID_PAYLOADS))
def test_minimal_valid_payloads_pass(event_type):
    """The minimal valid payload of EVERY one of the 7 types passes."""
    validate_payload(event_type, _valid(event_type))


def test_unknown_event_type_refused_naming_the_value():
    """type enum violation: any value outside the 7-set ⇒
    WORKFLOW_VALIDATION_ERROR naming the field and the value."""
    for bogus in ("bogus_type", "run_dispathed", "RUN_DISPATCHED"):
        with pytest.raises(ServiceError) as ei:
            validate_payload(bogus, {})
        assert ei.value.code == VALIDATION_CODE
        assert bogus in ei.value.message


def test_payload_must_be_an_object():
    """payload is a dict (ledger-contract §1); non-object ⇒ typed refusal."""
    for bad_payload in (None, "x", 42, []):
        with pytest.raises(ServiceError) as ei:
            validate_payload("recovery_scan", bad_payload)
        assert ei.value.code == VALIDATION_CODE
        assert "payload" in ei.value.message


# --- 5.1 required keys ------------------------------------------------------

_REQUIRED_KEYS = {
    "run_dispatched": ("skill", "task_id", "round", "anchor",
                       "constitution_hash", "skill_version", "agent", "model"),
    "session_bound": ("session_id", "named", "title"),
    "state_transition": ("from", "to", "trigger"),
    "metrics_backfilled": ("session_id", "ended_at", "duration_s", "tokens",
                           "notes"),
    "recovery_scan": ("findings",),
    "ledger_migrated": ("source", "rows"),
}


@pytest.mark.parametrize("event_type,key", [
    (t, k) for t, keys in _REQUIRED_KEYS.items() for k in keys
])
def test_missing_required_key_refused_naming_the_key(event_type, key):
    """FR-002: missing required field ⇒ typed refusal naming the field."""
    payload = _valid(event_type)
    del payload[key]
    with pytest.raises(ServiceError) as ei:
        validate_payload(event_type, payload)
    assert ei.value.code == VALIDATION_CODE
    assert key in ei.value.message


def test_commit_landed_requires_sha_or_anchor_at_least_one():
    """[ASSUMPTION P10]: ``sha`` | ``anchor`` — at least one required, each
    a non-empty str when present; ``integrate`` optional. Neither ⇒ refusal
    naming BOTH candidates."""
    payload = _valid("commit_landed")
    del payload["sha"]
    validate_payload("commit_landed", payload)  # anchor present ⇒ valid
    payload = _valid("commit_landed")
    del payload["anchor"]
    validate_payload("commit_landed", payload)  # sha present ⇒ valid
    payload = _valid("commit_landed")
    del payload["sha"]
    del payload["anchor"]
    with pytest.raises(ServiceError) as ei:
        validate_payload("commit_landed", payload)
    assert ei.value.code == VALIDATION_CODE
    assert "sha" in ei.value.message
    assert "anchor" in ei.value.message


# --- 5.2 types / enums / shapes ---------------------------------------------

@pytest.mark.parametrize("event_type,field,bad", [
    ("run_dispatched", "skill", 123),
    ("run_dispatched", "task_id", 123),
    ("run_dispatched", "round", 0),
    ("run_dispatched", "round", "1"),
    ("run_dispatched", "round", 1.5),
    ("run_dispatched", "anchor", "x"),
    ("run_dispatched", "constitution_hash", 123),
    ("run_dispatched", "constitution_hash", ""),
    ("run_dispatched", "skill_version", None),
    ("run_dispatched", "agent", 123),
    ("run_dispatched", "model", 123),
    ("run_dispatched", "blocked_by", "T001"),
    ("run_dispatched", "blocked_by", ["T001", 5]),
    ("session_bound", "session_id", 123),
    ("session_bound", "named", 1),
    ("session_bound", "named", "yes"),
    ("state_transition", "from", "bogus-state"),
    ("state_transition", "to", "bogus-state"),
    ("state_transition", "from", 123),
    ("state_transition", "trigger", ""),
    ("state_transition", "trigger", 123),
    ("state_transition", "evidence", 123),
    ("metrics_backfilled", "session_id", 123),
    ("metrics_backfilled", "ended_at", ""),
    ("metrics_backfilled", "ended_at", 123),
    ("metrics_backfilled", "duration_s", -1),
    ("metrics_backfilled", "duration_s", "412"),
    ("metrics_backfilled", "notes", 123),
    ("commit_landed", "sha", 123),
    ("commit_landed", "sha", ""),
    ("commit_landed", "anchor", 123),
    ("commit_landed", "anchor", ""),
    ("recovery_scan", "findings", "x"),
    ("recovery_scan", "findings", 123),
    ("ledger_migrated", "source", ""),
    ("ledger_migrated", "source", 123),
    ("ledger_migrated", "rows", -1),
    ("ledger_migrated", "rows", "42"),
])
def test_wrong_typed_field_refused_naming_the_field(event_type, field, bad):
    """FR-002/R10: wrong type, out-of-enum value, empty non-empty-str, or
    out-of-bound int ⇒ typed refusal naming the offending field."""
    payload = _valid(event_type)
    payload[field] = bad
    with pytest.raises(ServiceError) as ei:
        validate_payload(event_type, payload)
    assert ei.value.code == VALIDATION_CODE
    assert field in ei.value.message


@pytest.mark.parametrize("state_value", ["bogus-state", "Pending", "", 123])
def test_state_transition_from_to_are_state_enum_members(state_value):
    """from/to are checked against the 5-value state enum (type-level)."""
    for field in ("from", "to"):
        payload = _valid("state_transition")
        payload[field] = state_value
        with pytest.raises(ServiceError) as ei:
            validate_payload("state_transition", payload)
        assert ei.value.code == VALIDATION_CODE
        assert field in ei.value.message


def test_state_enum_violation_message_names_the_value():
    """ledger-contract §2: any value outside an enum ⇒ refusal naming the
    field AND the value."""
    payload = _valid("state_transition")
    payload["from"] = "bogus-state"
    with pytest.raises(ServiceError) as ei:
        validate_payload("state_transition", payload)
    assert "from" in ei.value.message
    assert "bogus-state" in ei.value.message


def test_state_transition_pair_legality_is_not_a_payload_rule():
    """data-model §1.1 pins from/to as STATE-ENUM checks only; pair legality
    is FR-005 state-machine enforcement at registration (fold-dependent —
    T007/T009 territory). The pure payload layer MUST NOT over-enforce:
    an enum-legal but pair-illegal transition (pending→verified skip,
    US1-AS5) passes shape validation here."""
    payload = _valid("state_transition")
    payload["from"] = "pending"
    payload["to"] = "verified"
    validate_payload("state_transition", payload)


@pytest.mark.parametrize("anchor", [
    "x",
    {},
    {"artifacts": ["a"]},
    {"summary": "s"},
    {"artifacts": "a", "summary": "s"},
    {"artifacts": [1], "summary": "s"},
    {"artifacts": ["a"], "summary": 1},
    {"artifacts": ["a"], "summary": "s", "extra": 1},
])
def test_run_dispatched_anchor_shape_strict(anchor):
    """R10 strict: ``anchor`` = {artifacts: list[str], summary: str} —
    missing/wrong-typed subkeys and unknown subkeys refused, naming the
    offending field."""
    payload = _valid("run_dispatched")
    payload["anchor"] = anchor
    with pytest.raises(ServiceError) as ei:
        validate_payload("run_dispatched", payload)
    assert ei.value.code == VALIDATION_CODE
    assert "anchor" in ei.value.message


@pytest.mark.parametrize("tokens", [
    "x",
    {},
    {"input": 1},
    {"input": 1, "output": 2, "reasoning": 3},
    {"input": -1, "output": 0, "reasoning": 0, "cache_read": 0},
    {"input": "1", "output": 0, "reasoning": 0, "cache_read": 0},
    {"input": 1.5, "output": 0, "reasoning": 0, "cache_read": 0},
    {"input": 1, "output": 2, "reasoning": 3, "cache_read": 4, "extra": 5},
])
def test_metrics_tokens_shape_strict(tokens):
    """ledger-contract §3.3: tokens = object with EXACTLY the four OTel
    GenAI semconv fields, each int ≥ 0 — or the whole value null (the null
    case is tested separately as the valid degraded record)."""
    payload = _valid("metrics_backfilled")
    payload["tokens"] = tokens
    with pytest.raises(ServiceError) as ei:
        validate_payload("metrics_backfilled", payload)
    assert ei.value.code == VALIDATION_CODE
    assert "tokens" in ei.value.message


def test_metrics_tokens_null_is_the_valid_degraded_record():
    """A8/FR-019: whole-tokens null = the valid degraded record (paired
    with notes); never missing, never silent zero."""
    payload = _valid("metrics_backfilled")
    payload["tokens"] = None
    validate_payload("metrics_backfilled", payload)


@pytest.mark.parametrize("integrate", [
    "x",
    {},
    {"branch": "b"},
    {"integrated": True},
    {"branch": "b", "integrated": "yes"},
    {"branch": 1, "integrated": True},
    {"branch": "b", "integrated": True, "extra": 1},
])
def test_commit_landed_integrate_shape_strict(integrate):
    """ledger-contract §3.5: ``integrate`` optional object ({branch: str,
    integrated: bool} when present); strict shape."""
    payload = _valid("commit_landed")
    payload["integrate"] = integrate
    with pytest.raises(ServiceError) as ei:
        validate_payload("commit_landed", payload)
    assert ei.value.code == VALIDATION_CODE
    assert "integrate" in ei.value.message


# --- 5.3 unknown keys REFUSED naming the key (R10/[ASSUMPTION P7]) ----------

@pytest.mark.parametrize("event_type", sorted(_VALID_PAYLOADS))
def test_unknown_payload_key_refused_naming_the_key(event_type):
    """[ASSUMPTION P7]: unknown payload keys are REFUSED with the key named
    (typo and contract-drift visibility)."""
    payload = _valid(event_type)
    payload["zz_unknown_key"] = "x"
    with pytest.raises(ServiceError) as ei:
        validate_payload(event_type, payload)
    assert ei.value.code == VALIDATION_CODE
    assert "zz_unknown_key" in ei.value.message


# --- 5.4 trigger: required non-empty str, NO value enum (FR-002 note) -------

@pytest.mark.parametrize("trigger", [
    "session-bound", "gate:PASS", "custom-trigger-xyz", "banana",
    "anything-goes", "r026", "42",
])
def test_trigger_has_no_value_enum_server_must_not_invent_one(trigger):
    """FR-002 note: ledger contract v3 defines NO enumeration of legal
    ``trigger`` values and the server MUST NOT invent one — any non-empty
    string is contract-legal at the payload layer (legality is carried
    semantically by the FR-005 state-machine check). Introducing a trigger
    enum would be a Principle II contract change (out of scope, A11(d))."""
    payload = _valid("state_transition")
    payload["trigger"] = trigger
    validate_payload("state_transition", payload)  # must not raise


def test_trigger_is_required_and_non_empty():
    """trigger: required key, non-empty str (FR-002 shape rule)."""
    payload = _valid("state_transition")
    del payload["trigger"]
    with pytest.raises(ServiceError) as ei:
        validate_payload("state_transition", payload)
    assert ei.value.code == VALIDATION_CODE
    assert "trigger" in ei.value.message


# --- 5.5 task_id: str | null (key required) ---------------------------------

def test_task_id_is_str_or_null_with_key_required():
    """ledger-contract §3.2: ``task_id`` key required; value str or null
    (null = stage-level run, per the contract's own example). Round
    discipline applies only when non-null (tested in §4)."""
    payload = _valid("run_dispatched")
    payload["task_id"] = "T003"
    validate_payload("run_dispatched", payload)
    payload["task_id"] = None
    validate_payload("run_dispatched", payload)
    del payload["task_id"]
    with pytest.raises(ServiceError) as ei:
        validate_payload("run_dispatched", payload)
    assert ei.value.code == VALIDATION_CODE
    assert "task_id" in ei.value.message


# --- 5.6 type-level non-empty str: constitution_hash [P11] / ended_at [P12]

def test_constitution_hash_is_non_empty_str_type_level_only():
    """[ASSUMPTION P11]: non-empty string, TYPE-LEVEL only — the 12-hex
    shape of hyperdrive rule 1 is practice, not the ledger contract's field
    definition; over-constraining would refuse legitimate history. The
    empty-string refusal itself is pinned in the wrong-type matrix."""
    payload = _valid("run_dispatched")
    payload["constitution_hash"] = "not-a-hex-hash"
    validate_payload("run_dispatched", payload)  # opaque value — valid


def test_ended_at_is_non_empty_str_no_iso_enforcement():
    """[ASSUMPTION P12]: non-empty string, NO ISO-parse enforcement — the
    contract gives examples, not a format regex; fold passes values through
    (FR-019 no-conversion posture). The empty-string refusal itself is
    pinned in the wrong-type matrix."""
    payload = _valid("metrics_backfilled")
    payload["ended_at"] = "garbage-not-a-timestamp"
    validate_payload("metrics_backfilled", payload)


# --- 5.7 optional fields -----------------------------------------------------

def test_optional_fields_accepted_when_absent_or_valid():
    """Optional keys (``blocked_by``, ``evidence``, ``integrate``) and the
    nullable ``duration_s``/``tokens`` values are all contract-legal."""
    # run_dispatched.blocked_by: optional list[str]
    payload = _valid("run_dispatched")
    payload["blocked_by"] = ["T001", "T002"]
    validate_payload("run_dispatched", payload)
    payload["blocked_by"] = []
    validate_payload("run_dispatched", payload)
    # state_transition.evidence: optional str
    payload = _valid("state_transition")
    validate_payload("state_transition", payload)  # absent ⇒ valid
    payload["evidence"] = "gate PASS, 0 blocking"
    validate_payload("state_transition", payload)
    # metrics_backfilled.duration_s: number ≥0 | null
    payload = _valid("metrics_backfilled")
    payload["duration_s"] = None
    validate_payload("metrics_backfilled", payload)
    payload["duration_s"] = 412.5
    validate_payload("metrics_backfilled", payload)
    payload["duration_s"] = 0
    validate_payload("metrics_backfilled", payload)
    # commit_landed.integrate: optional object; sha+anchor both present OK
    payload = _valid("commit_landed")
    payload["integrate"] = {"branch": "hyperdrive/r026", "integrated": True}
    validate_payload("commit_landed", payload)


# --- 5.8 META_MAX_BYTES bounds on every free-text field (FR-012) ------------

# data-model §1.1: free-text fields bounded at META_MAX_BYTES (utf-8 length):
# anchor.summary, notes, title, evidence, sha/anchor, session_id, skill,
# agent, model, task_id, constitution_hash.
_OVERSIZE_FIELDS = [
    ("run_dispatched", "skill"),
    ("run_dispatched", "agent"),
    ("run_dispatched", "model"),
    ("run_dispatched", "task_id"),
    ("run_dispatched", "constitution_hash"),
    ("session_bound", "session_id"),
    ("session_bound", "title"),
    ("state_transition", "evidence"),
    ("metrics_backfilled", "session_id"),
    ("metrics_backfilled", "notes"),
    ("commit_landed", "sha"),
]


@pytest.mark.parametrize("event_type,field", _OVERSIZE_FIELDS)
def test_oversized_free_text_refused_naming_the_field(event_type, field):
    """FR-012: free-text > META_MAX_BYTES utf-8 bytes ⇒ typed refusal
    naming the field (same enforcement style as service._enforce_meta)."""
    payload = _valid(event_type)
    payload[field] = "x" * (META_MAX_BYTES + 1)
    with pytest.raises(ServiceError) as ei:
        validate_payload(event_type, payload)
    assert ei.value.code == VALIDATION_CODE
    assert field in ei.value.message


@pytest.mark.parametrize("event_type,field", _OVERSIZE_FIELDS)
def test_free_text_at_exact_bound_is_accepted(event_type, field):
    """The bound is ``n > META_MAX_BYTES`` ⇒ exactly META_MAX_BYTES bytes
    is still accepted."""
    payload = _valid(event_type)
    payload[field] = "x" * META_MAX_BYTES
    validate_payload(event_type, payload)


def test_anchor_summary_and_commit_landed_anchor_bounded():
    """The two nested free-text carriers: run_dispatched.anchor.summary and
    commit_landed.anchor (a plain str field there)."""
    payload = _valid("run_dispatched")
    payload["anchor"] = {"artifacts": ["a.md"],
                         "summary": "x" * (META_MAX_BYTES + 1)}
    with pytest.raises(ServiceError) as ei:
        validate_payload("run_dispatched", payload)
    assert ei.value.code == VALIDATION_CODE
    assert "summary" in ei.value.message

    payload = _valid("commit_landed")
    del payload["sha"]
    payload["anchor"] = "x" * (META_MAX_BYTES + 1)
    with pytest.raises(ServiceError) as ei:
        validate_payload("commit_landed", payload)
    assert ei.value.code == VALIDATION_CODE
    assert "anchor" in ei.value.message


def test_size_bound_is_utf8_byte_length_not_char_count():
    """FR-012/ledger-contract §3.7: the bound is utf-8 BYTE length (the
    ``_enforce_meta`` semantics reused by contract.py), not character
    count — multi-byte characters count double."""
    payload = _valid("run_dispatched")
    payload["skill"] = "é" * (META_MAX_BYTES // 2)        # 2048 bytes
    validate_payload("run_dispatched", payload)            # accepted
    payload["skill"] = "é" * (META_MAX_BYTES // 2 + 1)    # 2050 bytes
    with pytest.raises(ServiceError) as ei:
        validate_payload("run_dispatched", payload)
    assert ei.value.code == VALIDATION_CODE
    assert "skill" in ei.value.message


# ============================================================================
# T24/F6 — run_dispatched.model is str | null (r088 A5 batch)
# ============================================================================

def test_model_is_str_or_null_t24_f6():
    """T24/F6: ``run_dispatched.model`` is str OR null.

    The live ledger-skill contract (v4, applied) pins ``str | null`` and
    004's own ledger carries model:null on 77/77 run_dispatched lines —
    the pre-fix str-only check (``_require_str``) refused 100% of live
    orchestrator dispatches: the first mechanical dispatch after tool
    launch would have been a hard WORKFLOW_VALIDATION_ERROR. ``null`` = a
    run dispatched without a pinned model; the str branch keeps its type
    check + 2 KB size bound (the wrong-typed matrix's model=123 leg and
    the required-key matrix's model-missing leg pin both — unchanged).
    """
    payload = _valid("run_dispatched")
    payload["model"] = None
    validate_payload("run_dispatched", payload)      # null is legal — no raise

    # the str branch is untouched: empty str stays legal (model carries no
    # non_empty constraint — _require_str's default semantics unchanged)
    payload = _valid("run_dispatched")
    payload["model"] = ""
    validate_payload("run_dispatched", payload)


def test_model_non_str_non_null_still_refused_t24_f6():
    """T24/F6 complement: a non-str NON-null model value is still refused,
    naming the field — the relaxation is null-only, nothing else moves.
    """
    payload = _valid("run_dispatched")
    payload["model"] = 123
    with pytest.raises(ServiceError) as ei:
        validate_payload("run_dispatched", payload)
    assert ei.value.code == VALIDATION_CODE
    assert "model" in ei.value.message


# ============================================================================
# T24/F3 — list-element size bounds (r088 A5 batch)
# ============================================================================

def test_recovery_scan_findings_elements_bounded_t24_f3():
    """T24/F3: every ``recovery_scan.findings`` element is subject to the
    META_MAX_BYTES (2 KB) per-element bound — pre-fix the caller-controlled
    list fields were the ONLY unbounded write surface (FR-012's per-field
    bound never reached list elements): a 10×100 KB findings list booked a
    1 MB line into the ledger. Refusal names the offending element index
    (content is NOT echoed — the message itself stays bounded).
    """
    big = "x" * (META_MAX_BYTES + 1)
    payload = _valid("recovery_scan")
    payload["findings"] = ["ok", big]
    with pytest.raises(ServiceError) as ei:
        validate_payload("recovery_scan", payload)
    assert ei.value.code == VALIDATION_CODE
    assert "findings[1]" in ei.value.message        # names the element

    # boundary: exactly META_MAX_BYTES is accepted (the `>` rule — the
    # SAME _enforce_size semantics as every free-text field)
    payload = _valid("recovery_scan")
    payload["findings"] = ["x" * META_MAX_BYTES]
    validate_payload("recovery_scan", payload)

    # normal small lists fully accepted (no regression)
    validate_payload("recovery_scan", {"findings": ["f1", "f2", "f3"]})


def test_blocked_by_elements_bounded_t24_f3():
    """T24/F3: every ``run_dispatched.blocked_by`` element ≤ 2 KB (same
    _enforce_size rule; refusal names the element index).
    """
    big = "x" * (META_MAX_BYTES + 1)
    payload = _valid("run_dispatched")
    payload["blocked_by"] = ["T1", big]
    with pytest.raises(ServiceError) as ei:
        validate_payload("run_dispatched", payload)
    assert ei.value.code == VALIDATION_CODE
    assert "blocked_by[1]" in ei.value.message

    payload = _valid("run_dispatched")
    payload["blocked_by"] = ["x" * META_MAX_BYTES]
    validate_payload("run_dispatched", payload)     # boundary accepted

    payload = _valid("run_dispatched")
    payload["blocked_by"] = ["T1", "T2", "T3"]
    validate_payload("run_dispatched", payload)     # small list — no regression


def test_anchor_artifacts_elements_bounded_t24_f3():
    """T24/F3: every ``run_dispatched.anchor.artifacts`` element ≤ 2 KB
    (same _enforce_size rule; refusal names the element index).
    """
    big = "x" * (META_MAX_BYTES + 1)
    payload = _valid("run_dispatched")
    payload["anchor"]["artifacts"] = ["specs/ok.md", big]
    with pytest.raises(ServiceError) as ei:
        validate_payload("run_dispatched", payload)
    assert ei.value.code == VALIDATION_CODE
    assert "anchor.artifacts[1]" in ei.value.message

    payload = _valid("run_dispatched")
    payload["anchor"]["artifacts"] = ["x" * META_MAX_BYTES]
    validate_payload("run_dispatched", payload)     # boundary accepted
