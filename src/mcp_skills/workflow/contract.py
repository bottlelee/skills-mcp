"""Pure workflow contract core — 004-mcp-workflow-tools (T005).

Executable spec: ``tests/unit/test_workflow_contract.py`` (T003) pins the
API surface; this module conforms to it without editing it. Normative
sources:

* ``specs/004-mcp-workflow-tools/data-model.md`` §1 (WorkflowEvent line
  schema: ``event_id``/``run_id`` contract formats, stage 14-value enum,
  overflow policy), §1.1 (per-type payload table — the authoritative
  required/optional key matrix), §2 (state machine), §3 (round/attempt
  discipline, ``max(∅) := 0``), §6 (corrupt-line contract formats).
* ``specs/004-mcp-workflow-tools/contracts/ledger-contract.md`` §2 (enums),
  §3 (per-type payload rules), §4 (ID allocation), §6 (enforcement codes).
* ``specs/004-mcp-workflow-tools/contracts/workflow-surface-contracts.md``
  §3 (error-code catalog + machine-matchable warning tokens).
* ``specs/004-mcp-workflow-tools/contracts/gate-verdict-contract.md`` §1
  (gate bounds constants consumed by T014's parser).

Purity (T003 dispatch constraint): no fs, no I/O, no clock — constants +
pure functions only. Refusals raise :class:`mcp_skills.service.ServiceError`
(the codebase's single typed-error mechanism, already mapped to the
``{ok: false, error, message}`` envelope — FR-021) with codes from the §3
catalog; every refusal message names the offending field/value.
``META_MAX_BYTES`` is REUSED verbatim from ``mcp_skills.service`` (FR-012
zero-invention) — never re-invented here.
"""
from __future__ import annotations

import re

from mcp_skills.service import META_MAX_BYTES, ServiceError

__all__ = [
    # enums (data-model §1/§1.1/§2; ledger-contract §2)
    "EVENT_TYPES", "STAGES", "STATES", "TERMINAL_STATES", "LEGAL_TRANSITIONS",
    # size bounds / caps (FR-012/FR-013; A10)
    "META_MAX_BYTES", "MAX_ATTEMPTS_PER_TASK",
    "GATE_REPORT_MAX_BYTES", "GATE_FRAGMENT_MAX_BYTES",
    "GATE_FRAGMENT_TRUNCATION_MARKER",
    # warning tokens (surface-contracts §3 — stable machine-matchable prefixes)
    "WARNING_LEDGER_CORRUPT", "WARNING_DUPLICATE_DIVERGENT",
    "WARNING_GATE_UNKNOWN_FIELD",
    # id format + allocation (data-model §1/§6; ledger-contract §4)
    "EVENT_ID_RE", "RUN_ID_RE", "next_event_id", "next_run_id",
    # discipline + validation helpers (data-model §1.1/§3)
    "validate_round", "validate_payload",
    # refusal-message echo hygiene (T24/F3)
    "ECHO_MAX_CHARS", "echo_repr",
]


# ============================================================================
# Error codes (workflow-surface-contracts.md §3 catalog)
# ============================================================================

CODE_VALIDATION_ERROR = "WORKFLOW_VALIDATION_ERROR"
CODE_ID_EXHAUSTED = "WORKFLOW_ID_EXHAUSTED"
CODE_ROUND_VIOLATION = "WORKFLOW_ROUND_VIOLATION"


# ============================================================================
# Enums (ledger-contract.md §2; data-model.md §1/§1.1/§2)
# ============================================================================

#: The seven ledger contract types (data-model §1.1).
EVENT_TYPES = frozenset({
    "run_dispatched", "session_bound", "state_transition",
    "metrics_backfilled", "commit_landed", "recovery_scan", "ledger_migrated",
})

#: The 14-value stage set (T15/T22/OQ-001): A13's 11 values + the OQ-001
#: adopted extension ``precheck``/``metrics``/``retro``. The corrupt-line
#: format check (data-model §6) and the server validation enum BOTH use
#: this set — an 11-value copy-back would let this feature's own ledger
#: self-corrupt.
STAGES = frozenset({
    "specify", "boxer-check-specify", "clarify", "plan", "boxer-check-plan",
    "tasks", "boxer-check-tasks", "implement", "boxer-accept", "triage",
    "summary",
    "precheck", "metrics", "retro",
})

#: The five run states (data-model §2).
STATES = frozenset({"pending", "running", "verified", "failed", "cancelled"})

#: Terminal states — immutable; every transition out is refused (FR-005).
TERMINAL_STATES = frozenset({"verified", "failed", "cancelled"})

#: The six legal (from, to) pairs — exhaustive (FR-005; data-model §2).
#: Pair legality is enforced by the state machine at registration
#: (T007/T009 territory), NOT by the pure payload layer.
LEGAL_TRANSITIONS = frozenset({
    ("pending", "running"), ("pending", "failed"), ("pending", "cancelled"),
    ("running", "verified"), ("running", "failed"), ("running", "cancelled"),
})


# ============================================================================
# Size bounds / caps / warning tokens (FR-012/FR-013; A10; surface §3)
# ============================================================================

#: Per-task attempt cap — a CONSTANT (A10), not a knob (FR-007).
MAX_ATTEMPTS_PER_TASK = 3

#: Gate-report input bound (gate-verdict-contract §1; FR-013): exceeding it
#: is a typed WORKFLOW_VALIDATION_ERROR, refused before parsing.
GATE_REPORT_MAX_BYTES = 256 * 1024

#: ``raw_fragment`` truncation bound (utf-8 bytes) + the explicit marker
#: carried by truncated fragments (gate-verdict-contract §1).
GATE_FRAGMENT_MAX_BYTES = 512
GATE_FRAGMENT_TRUNCATION_MARKER = "…[gate-json fragment truncated]"

#: Machine-matchable warning entries (success envelope ``warnings``),
#: stable token prefixes with trailing colon included (surface-contracts §3).
WARNING_LEDGER_CORRUPT = "WORKFLOW_LEDGER_CORRUPT:"
WARNING_DUPLICATE_DIVERGENT = "WORKFLOW_DUPLICATE_DIVERGENT:"
WARNING_GATE_UNKNOWN_FIELD = "GATE_UNKNOWN_FIELD:"


# ============================================================================
# ID format + allocation math (data-model §1/§6; ledger-contract §4;
# FR-003/FR-010)
# ============================================================================

#: Contract formats: event_id ``e`` + 4 digits, run_id ``r`` + 3 digits.
#: Consumed by the corrupt-line classification (data-model §6, T22) as well.
EVENT_ID_RE = re.compile(r"^e\d{4}$")
RUN_ID_RE = re.compile(r"^r\d{3}$")

#: Top of each id range — overflow fails closed (no wrapping, no format
#: extension): WORKFLOW_ID_EXHAUSTED.
EVENT_ID_LAST = 9999   # e9999
RUN_ID_LAST = 999      # r999


def _highest_well_formed(ids, regex: re.Pattern) -> int | None:
    """Highest numeric suffix among WELL-FORMED ids; malformed ids ignored
    (data-model §6 — a corrupt line's id was never authoritative)."""
    highest: int | None = None
    for raw in ids:
        if not isinstance(raw, str) or not regex.fullmatch(raw):
            continue
        n = int(raw[1:])
        if highest is None or n > highest:
            highest = n
    return highest


def _allocate_ids(existing_ids, regex: re.Pattern, last: int,
                  prefix: str, width: int) -> str:
    """Next id = one past the highest WELL-FORMED contract-format id present
    (restart-safe; derived from the authoritative ledger, never a
    process-local counter — FR-003/FR-010). Overflow past the range top
    fails closed with WORKFLOW_ID_EXHAUSTED."""
    highest = _highest_well_formed(existing_ids, regex)
    nxt = 1 if highest is None else highest + 1
    if nxt > last:
        raise ServiceError(
            CODE_ID_EXHAUSTED,
            f"{prefix}-id space exhausted: the next {prefix} id would exceed "
            f"{prefix}{last:0{width}d} (fail closed — no wrapping, no format "
            f"extension; data-model §1). Repair: archive/rotate the ledger "
            f"manually.")
    return f"{prefix}{nxt:0{width}d}"


def next_event_id(existing_ids) -> str:
    """FR-003: allocate the next ``event_id`` (``e0001``–``e9999``) from the
    authoritative ledger's well-formed ids. Overflow ⇒ WORKFLOW_ID_EXHAUSTED."""
    return _allocate_ids(existing_ids, EVENT_ID_RE, EVENT_ID_LAST, "e", 4)


def next_run_id(existing_ids) -> str:
    """FR-010: auto-allocate the next ``run_id`` (``r001``–``r999``) for
    ``run_dispatched`` when omitted — scan-derived. Overflow ⇒
    WORKFLOW_ID_EXHAUSTED."""
    return _allocate_ids(existing_ids, RUN_ID_RE, RUN_ID_LAST, "r", 3)


# ============================================================================
# Round discipline (data-model §3; ledger-contract §6; FR-007; T18)
# ============================================================================

def validate_round(existing_rounds, proposed_round) -> None:
    """FR-007 attempt discipline for ``run_dispatched`` (task_id non-null).

    A new run for an existing task MUST carry ``round`` =
    max(existing rounds) + 1; a task with NO existing rounds MUST carry
    ``round`` = 1 (the ``max(∅) := 0`` convention — T18). ``round`` >
    MAX_ATTEMPTS_PER_TASK is refused EVEN when it equals max+1; the message
    distinguishes the cap-exceeded cause from round≠max+1 (ledger-contract
    §6). Violations raise ServiceError(WORKFLOW_ROUND_VIOLATION).
    """
    if isinstance(proposed_round, bool) or not isinstance(proposed_round, int):
        raise ServiceError(
            CODE_VALIDATION_ERROR,
            f"round must be an int ≥ 1, got {proposed_round!r}")
    highest = max(existing_rounds, default=0)   # max(∅) := 0 (T18)
    if proposed_round > MAX_ATTEMPTS_PER_TASK:
        raise ServiceError(
            CODE_ROUND_VIOLATION,
            f"round {proposed_round} exceeds the per-task attempt cap "
            f"({MAX_ATTEMPTS_PER_TASK} — constant, A10, not a knob): a task "
            f"may carry at most {MAX_ATTEMPTS_PER_TASK} runs. Rework beyond "
            f"the cap is an orchestrator decision, not a new run.")
    expected = highest + 1
    if proposed_round != expected:
        raise ServiceError(
            CODE_ROUND_VIOLATION,
            f"round {proposed_round} violates round discipline: expected "
            f"max(existing rounds) + 1 = {expected} (max(∅) := 0 — a task "
            f"with no existing rounds must carry round 1; T18).")


# ============================================================================
# Per-type payload validation (data-model §1.1; ledger-contract §3;
# FR-002/FR-012; R10/[ASSUMPTION P7]/[P10]/[P11]/[P12])
# ============================================================================

#: Required keys per type (data-model §1.1 authoritative table).
#: ``commit_landed`` is deliberately absent: its requirement is
#: ``sha`` | ``anchor`` — at least one ([ASSUMPTION P10]) — handled in
#: :func:`validate_payload`.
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

#: Optional keys per type (absent ⇒ legal; present ⇒ shape-validated).
_OPTIONAL_KEYS = {
    "run_dispatched": ("blocked_by",),
    "state_transition": ("evidence",),
    "commit_landed": ("sha", "anchor", "integrate"),
}


def _known_keys(event_type: str) -> set:
    return set(_REQUIRED_KEYS.get(event_type, ())) | set(
        _OPTIONAL_KEYS.get(event_type, ()))


def _refuse(message: str) -> None:
    """Typed validation refusal (FR-002/FR-012; catalog code WORKFLOW_
    VALIDATION_ERROR). Every message names the offending field/value."""
    raise ServiceError(CODE_VALIDATION_ERROR, message)


def _require_str(payload: dict, key: str, *, non_empty: bool = False) -> str:
    """Presence-checked string field. ``non_empty`` only where the contract
    says so explicitly (trigger/source/constitution_hash/ended_at [P12]/
    sha/anchor [P10]) — never invented elsewhere (over-constraining would
    refuse legitimate history)."""
    value = payload[key]
    if not isinstance(value, str):
        _refuse(f"{key} must be a string, got {value!r}")
    if non_empty and not value:
        _refuse(f"{key} must be a non-empty string, got {value!r}")
    return value


def _enforce_size(name: str, value: str) -> None:
    """FR-012 free-text bound: utf-8 BYTE length (the ``_enforce_meta``
    semantics reused from service.py), refused when ``n > META_MAX_BYTES``
    — the bound is ``>``, so exactly META_MAX_BYTES bytes is accepted."""
    n = len(value.encode("utf-8"))
    if n > META_MAX_BYTES:
        _refuse(f"{name} too large: {n} bytes > {META_MAX_BYTES} "
                f"(META_MAX_BYTES, FR-012)")


#: Refusal-message echo bound (T24/F3 adjudication): caller-controlled
#: values echoed back into refusal messages are truncated to this many
#: chars — a refusal message must not become an amplification surface for
#: caller-controlled sizes.
ECHO_MAX_CHARS = 200


def echo_repr(value) -> str:
    """``repr(value)`` truncated to :data:`ECHO_MAX_CHARS` chars, with an
    EXPLICIT truncation marker when cut (T24/F3 — never a silent echo).
    Used where a refusal message echoes a caller-controlled value (the
    dep-gate's unmet task names, ledger.py)."""
    r = repr(value)
    if len(r) <= ECHO_MAX_CHARS:
        return r
    return (r[:ECHO_MAX_CHARS]
            + f"…[echo truncated at {ECHO_MAX_CHARS} chars "
              f"(full value {len(r)} chars)]")


_ANCHOR_KEYS = ("artifacts", "summary")
_TOKEN_FIELDS = ("input", "output", "reasoning", "cache_read")
_INTEGRATE_KEYS = ("branch", "integrated")


def _validate_anchor(payload: dict) -> None:
    """``run_dispatched.anchor`` = {artifacts: list[str], summary: str} —
    strict shape (R10): both subkeys required, unknown subkeys refused."""
    anchor = payload["anchor"]
    if not isinstance(anchor, dict):
        _refuse("anchor must be an object {artifacts: list[str], summary: str} "
                f"(data-model §1.1), got {anchor!r}")
    unknown = [k for k in anchor if k not in _ANCHOR_KEYS]
    if unknown:
        _refuse(f"anchor: unknown key(s) {', '.join(map(repr, unknown))} — "
                f"strict shape (R10); allowed keys: artifacts, summary")
    for key in _ANCHOR_KEYS:
        if key not in anchor:
            _refuse(f"anchor is missing required key {key!r} — strict shape "
                    f"(R10); allowed keys: artifacts, summary")
    artifacts = anchor["artifacts"]
    if not isinstance(artifacts, list) or not all(
            isinstance(a, str) for a in artifacts):
        _refuse(f"anchor.artifacts must be a list[str], got {artifacts!r}")
    # T24/F3: per-ELEMENT META_MAX_BYTES bound (same _enforce_size rule as
    # every free-text field; refusal names the element index, content not
    # echoed).
    for i, a in enumerate(artifacts):
        _enforce_size(f"anchor.artifacts[{i}]", a)
    summary = anchor["summary"]
    if not isinstance(summary, str):
        _refuse(f"anchor.summary must be a string, got {summary!r}")
    _enforce_size("anchor.summary", summary)


def _validate_tokens(payload: dict) -> None:
    """``metrics_backfilled.tokens`` = object with EXACTLY the four OTel
    GenAI semconv fields, each int ≥ 0 — or the whole value null (the valid
    degraded record, A8/FR-019: never missing, never silent zero)."""
    tokens = payload["tokens"]
    if tokens is None:
        return    # degraded record — notes carries the explanation (A8)
    if not isinstance(tokens, dict):
        _refuse("tokens must be an object with exactly the four OTel GenAI "
                f"semconv fields {list(_TOKEN_FIELDS)}, each int ≥ 0 — or "
                f"null (degraded), got {tokens!r}")
    unknown = [k for k in tokens if k not in _TOKEN_FIELDS]
    if unknown:
        _refuse(f"tokens: unknown field(s) {', '.join(map(repr, unknown))} — "
                f"exactly the four semconv fields are allowed")
    for key in _TOKEN_FIELDS:
        if key not in tokens:
            _refuse(f"tokens is missing required field {key!r}")
        v = tokens[key]
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            _refuse(f"tokens.{key} must be an int ≥ 0, got {v!r}")


def _validate_integrate(payload: dict) -> None:
    """``commit_landed.integrate`` (optional) = {branch: str, integrated:
    bool} when present — strict shape (ledger-contract §3.5)."""
    integrate = payload["integrate"]
    if not isinstance(integrate, dict):
        _refuse("integrate must be an object {branch: str, integrated: bool} "
                f"when present (ledger-contract §3.5), got {integrate!r}")
    unknown = [k for k in integrate if k not in _INTEGRATE_KEYS]
    if unknown:
        _refuse(f"integrate: unknown key(s) {', '.join(map(repr, unknown))} — "
                f"strict shape; allowed keys: branch, integrated")
    for key in _INTEGRATE_KEYS:
        if key not in integrate:
            _refuse(f"integrate is missing required key {key!r}")
    if not isinstance(integrate["branch"], str):
        _refuse(f"integrate.branch must be a string, "
                f"got {integrate['branch']!r}")
    if not isinstance(integrate["integrated"], bool):
        _refuse(f"integrate.integrated must be a bool, "
                f"got {integrate['integrated']!r}")


def _v_run_dispatched(payload: dict) -> None:
    _enforce_size("skill", _require_str(payload, "skill"))
    # task_id: key required; value str or null (null = stage-level run —
    # ledger-contract §3.2). Round discipline applies only when non-null.
    task_id = payload["task_id"]
    if task_id is not None:
        if not isinstance(task_id, str):
            _refuse(f"task_id must be a string or null (null = stage-level "
                    f"run), got {task_id!r}")
        _enforce_size("task_id", task_id)
    round_ = payload["round"]
    if isinstance(round_, bool) or not isinstance(round_, int) or round_ < 1:
        _refuse(f"round must be an int ≥ 1, got {round_!r}")
    _validate_anchor(payload)
    # [ASSUMPTION P11]: non-empty str, TYPE-LEVEL only — the 12-hex shape of
    # hyperdrive rule 1 is practice, not the ledger contract's field
    # definition; over-constraining would refuse legitimate history.
    _enforce_size("constitution_hash",
                  _require_str(payload, "constitution_hash", non_empty=True))
    _enforce_size("skill_version", _require_str(payload, "skill_version"))
    _enforce_size("agent", _require_str(payload, "agent"))
    # model: str OR null (T24/F6 — the live ledger-skill contract (v4,
    # applied) pins ``str | null`` and 004's own ledger carries model:null
    # on 77/77 run_dispatched lines; the pre-fix str-only check refused
    # 100% of live orchestrator dispatches). null = a run dispatched
    # without a pinned model; a non-str non-null value is still refused;
    # the key stays REQUIRED (missing ⇒ refused by the required-key check).
    model = payload["model"]
    if model is not None:
        if not isinstance(model, str):
            _refuse(f"model must be a string or null, got {model!r}")
        _enforce_size("model", model)
    if "blocked_by" in payload:
        blocked_by = payload["blocked_by"]
        if not isinstance(blocked_by, list) or not all(
                isinstance(b, str) for b in blocked_by):
            _refuse(f"blocked_by must be a list[str], got {blocked_by!r}")
        # T24/F3: per-ELEMENT META_MAX_BYTES bound — caller-controlled list
        # fields were the only unbounded write surface (FR-012's per-field
        # bound never reached list elements; a 10×100 KB findings list
        # booked a 1 MB line). Same _enforce_size rule; the refusal names
        # the element index and does NOT echo its content.
        for i, b in enumerate(blocked_by):
            _enforce_size(f"blocked_by[{i}]", b)


def _v_session_bound(payload: dict) -> None:
    _enforce_size("session_id", _require_str(payload, "session_id"))
    named = payload["named"]
    if not isinstance(named, bool):
        _refuse(f"named must be a bool, got {named!r}")
    _enforce_size("title", _require_str(payload, "title"))


def _v_state_transition(payload: dict) -> None:
    # from/to: STATE-ENUM checks only (data-model §1.1) — pair legality is
    # FR-005 state-machine enforcement at registration (T007/T009
    # territory); the pure payload layer MUST NOT over-enforce (an
    # enum-legal but pair-illegal transition — pending→verified skip,
    # US1-AS5 — passes shape validation here).
    for field in ("from", "to"):
        value = payload[field]
        if not isinstance(value, str) or value not in STATES:
            _refuse(f"state_transition.{field}: {value!r} is not a legal "
                    f"state — enum: {sorted(STATES)} (ledger-contract §2)")
    # trigger: required non-empty str, NO value enum — ledger contract v3
    # defines none and the server MUST NOT invent one (FR-002 note); any
    # non-empty string is contract-legal at the payload layer.
    _require_str(payload, "trigger", non_empty=True)
    if "evidence" in payload:
        _enforce_size("evidence", _require_str(payload, "evidence"))


def _v_metrics_backfilled(payload: dict) -> None:
    _enforce_size("session_id", _require_str(payload, "session_id"))
    # [ASSUMPTION P12]: non-empty str, NO ISO-parse enforcement — the
    # contract gives examples, not a format regex; values pass through
    # unconverted (FR-019).
    _require_str(payload, "ended_at", non_empty=True)
    duration = payload["duration_s"]
    if duration is not None:
        if (isinstance(duration, bool)
                or not isinstance(duration, (int, float))
                or duration < 0):
            _refuse(f"duration_s must be a number ≥ 0 or null, "
                    f"got {duration!r}")
    _validate_tokens(payload)
    _enforce_size("notes", _require_str(payload, "notes"))


def _v_commit_landed(payload: dict) -> None:
    # sha | anchor — at least one required ([ASSUMPTION P10]); each a
    # non-empty str when present. commit_landed.anchor is a PLAIN str
    # (not the run_dispatched anchor object).
    for key in ("sha", "anchor"):
        if key in payload:
            _enforce_size(key, _require_str(payload, key, non_empty=True))
    if "integrate" in payload:
        _validate_integrate(payload)


def _v_recovery_scan(payload: dict) -> None:
    findings = payload["findings"]
    if not isinstance(findings, list) or not all(
            isinstance(f, str) for f in findings):
        _refuse(f"findings must be a list[str], got {findings!r}")
    # T24/F3: per-ELEMENT META_MAX_BYTES bound (same _enforce_size rule as
    # every free-text field; refusal names the element index, content not
    # echoed — pre-fix a 10×100 KB findings list booked a 1 MB line).
    for i, f in enumerate(findings):
        _enforce_size(f"findings[{i}]", f)


def _v_ledger_migrated(payload: dict) -> None:
    _require_str(payload, "source", non_empty=True)
    rows = payload["rows"]
    if isinstance(rows, bool) or not isinstance(rows, int) or rows < 0:
        _refuse(f"rows must be an int ≥ 0, got {rows!r}")


_PAYLOAD_VALIDATORS = {
    "run_dispatched": _v_run_dispatched,
    "session_bound": _v_session_bound,
    "state_transition": _v_state_transition,
    "metrics_backfilled": _v_metrics_backfilled,
    "commit_landed": _v_commit_landed,
    "recovery_scan": _v_recovery_scan,
    "ledger_migrated": _v_ledger_migrated,
}


def validate_payload(event_type, payload) -> None:
    """Strict per-type payload validation (data-model §1.1;
    ledger-contract §3; FR-002/FR-012).

    Raises ``ServiceError(WORKFLOW_VALIDATION_ERROR)`` naming the offending
    field/value on every refusal: unknown ``event_type``; non-object
    ``payload``; unknown payload keys REFUSED naming the key (R10/
    [ASSUMPTION P7] — typo and contract-drift visibility); missing required
    keys; wrong types / out-of-enum values / out-of-bound ints; oversized
    free-text (> META_MAX_BYTES utf-8 bytes). Returns ``None`` on success.
    """
    if not isinstance(event_type, str) or event_type not in EVENT_TYPES:
        _refuse(f"type {event_type!r} is not one of the seven ledger contract "
                f"types: {sorted(EVENT_TYPES)}")
    if not isinstance(payload, dict):
        _refuse(f"payload must be a JSON object (dict), got "
                f"{type(payload).__name__}")
    known = _known_keys(event_type)
    unknown = [k for k in payload if k not in known]
    if unknown:
        _refuse(f"unknown payload key(s) "
                f"{', '.join(map(repr, unknown))} for type {event_type!r} — "
                f"strict contract (R10/[P7]); allowed keys: "
                f"{', '.join(sorted(known))}")
    if event_type == "commit_landed":
        if "sha" not in payload and "anchor" not in payload:
            _refuse("commit_landed requires at least one of sha / anchor "
                    "(non-empty str — [ASSUMPTION P10])")
    else:
        for key in _REQUIRED_KEYS[event_type]:
            if key not in payload:
                _refuse(f"{key} is required in the {event_type} payload "
                        f"(data-model §1.1)")
    _PAYLOAD_VALIDATORS[event_type](payload)