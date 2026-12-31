"""LedgerIO — the single serialization boundary for ledger registration
(004-mcp-workflow-tools T009; D-04; contracts/ledger-contract.md §7).

One registration = ONE PRE-LOCK pure sequence (creates NOTHING) + ONE
critical section under a blocking advisory ``flock`` on
``<feature-dir>/.workflow-events.lock`` (FR-003/FR-004/FR-008, A15):

0. PRE-LOCK (pure — zero fs effects on any path):
   (i)  containment resolution via ``paths.resolve_feature_path`` (FR-009 —
        ``WORKFLOW_ROOT_ESCAPE``; nothing created/modified);
   (ii) pure param/payload validation (contract.py — ``WORKFLOW_VALIDATION_ERROR``;
        ledger-contract §7 step 3: shape validation is pure and MAY run before
        acquisition);
   (iii) for NON-``run_dispatched`` types: ``stat`` the ledger — absent ⇒
        ``WORKFLOW_NOT_FOUND`` with ZERO creation (no feature directory, no
        lock file, no ledger — T17; FR-011). TOCTOU-safe per the §7 step 0
        note: the refusal is conditioned on absence AT THE DECISION POINT; a
        concurrent creation between pre-lock and lock acquisition is found by
        the in-boundary recheck (step 1) and proceeds normally.
1..6. inside ONE blocking ``flock`` (own minimal helper — FR-024: the workflow
   package never imports ``store/lock.py``; flock is per open-file-description,
   so a FRESH open per registration serializes same-process threads AND
   cross-process, §7 L85):
   1. read all lines of ``events.jsonl`` (the file exists for every type
      EXCEPT ``run_dispatched``, whose first append creates it; the feature
      directory is created at append time INSIDE the boundary — data-model
      §8 L160);
   2. corrupt scan — ALL THREE classes (data-model §6; the SINGLE shared
      definition, tasks.md L134): (1) JSON parse fail / (2) line-schema
      type-check fail (non-object / missing envelope keys / wrong-typed
      envelope) / (3) envelope CONTRACT-FORMAT violation (``event_id``
      ``^e\\d{4}$``, ``run_id`` ``^r\\d{3}$``, ``type`` outside the 7-value
      set, ``stage`` outside the **14-value set** — T15; an 11-value copy-back
      would let this feature's own ledger self-corrupt);
   3. idempotency lookup (FR-004; identity-level — proceeds over WELL-FORMED
      lines; keyed types only). Runs BEFORE every enforcement hook so
      crash-resume replays of keyed types return the existing record instead
      of tripping fold-dependent checks (§8/§5 L49);
   4. enforcement hooks (fold-dependent ones fail closed under a corrupt past
      — N2/FR-020/A12/D-13):
      * ``state_transition`` — state machine (D-08/FR-005): fold-derived state
        authoritative, six legal transitions exhaustive, terminal states
        immutable, unknown run ⇒ ``WORKFLOW_STATE_CONFLICT`` (§6 state-machine
        row governs state_transition's unknown-run);
      * ``run_dispatched.blocked_by`` — dependency gate (D-09/FR-006) ⇒
        ``WORKFLOW_DEP_UNMET`` naming each unmet task (a task with no runs at
        all is NOT verified);
      * ``run_dispatched`` task-bound — round discipline (D-09/FR-007, T18
        ``max(∅) := 0``) ⇒ ``WORKFLOW_ROUND_VIOLATION`` (message distinguishes
        round≠max+1 from cap-exceeded; cap = constant 3, A10);
      * ``ledger_migrated`` one-time (FR-011) ⇒ second registration
        ``WORKFLOW_STATE_CONFLICT``;
      * non-dispatch lifecycle types — run existence (identity-level): absent
        run ⇒ honest ``WORKFLOW_NOT_FOUND`` over well-formed lines (§6 L64;
        ``state_transition``'s unknown-run is governed by the state-machine
        row instead);
   5. id derivation (identity-level — WELL-FORMED ids ONLY, restart-safe,
      never a process-local counter — D-06/FR-003/FR-010): ``event_id`` =
      next past the highest well-formed contract-format id; ``run_id``
      auto-allocation when omitted on ``run_dispatched``; overflow past
      ``e9999``/``r999`` ⇒ ``WORKFLOW_ID_EXHAUSTED`` (fail closed);
   6. build the server-envelope line (``event_id``/``at`` server-owned —
      US1-AS10: the wire contract has no channel for them) + append via
      ``tempfile.mkstemp`` (prefix ``.events-``) in the SAME directory +
      ``fsync`` + ``os.replace`` — atomic rename; readers see old-or-new,
      never partial (FR-008/A15).

   Every success under a corrupt past carries a ``WORKFLOW_LEDGER_CORRUPT:``
   warning naming the line (A12/N2 — EVERY proceed path, §6 L69; T20 honest
   caveat: a corrupt line whose own key fields are well-formed can hide its
   key — fail-visible via the warning, residual until manual repair A12).

NO-ROLLBACK RULE (R2-F1 — tasks.md §Absorb L33–L37; T029 verification anchor)
----------------------------------------------------------------------------
There is NO rollback mechanism on any refusal path — deliberately. A
dispatch-side (in-boundary) refusal leaves feature-directory + lock-file
residue BEHIND as EXPECTED operational state: mkdir + lock acquisition
precede the in-boundary checks, and ``unlink``/``rmdir`` compensation is
EXPLICITLY FORBIDDEN (the unlink race is more dangerous than the harmless
residue — tasks.md L36). A subsequent valid ``run_dispatched`` reuses the
directory idempotently. Refusals never modify/delete ledger lines either
(append-only, FR-008); pre-lock refusals (step 0) create NOTHING at all.

Documented limits (§9)
----------------------
The critical section is O(ledger size) per append (full-file read +
temp+rename) — milliseconds at workflow scale (10²–10³ events); the lock
file ``.workflow-events.lock`` is an operational artifact inside the feature
directory carrying no ledger data. Capacity exemption (F7 ruling,
orchestrator-adjudicated, on record): this task owns the ENTIRE serialization
boundary (pre-lock step 0 + flock steps 1–6 + corrupt scan + atomic-append
machinery) — one task, one boundary, NOT split.

This module never imports ``mcp_skills.store`` (FR-024): the own minimal
flock helper below is the honest price of workflow-package independence.
"""
from __future__ import annotations

import errno
import fcntl
import json
import os
import tempfile
from collections import namedtuple
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from mcp_skills.service import ServiceError

from .contract import (
    EVENT_ID_RE,
    EVENT_TYPES,
    LEGAL_TRANSITIONS,
    RUN_ID_RE,
    STAGES,
    TERMINAL_STATES,
    WARNING_DUPLICATE_DIVERGENT,
    WARNING_LEDGER_CORRUPT,
    echo_repr,
    next_event_id,
    next_run_id,
    validate_payload,
    validate_round,
)
from .paths import (
    WorkflowPathError,
    WorkflowRootEscapeError,
    canonicalize_root,
    resolve_feature_path,
)

__all__ = [
    "LedgerIO", "LEDGER_NAME", "LOCK_NAME",
    "CorruptLine", "scan_ledger_lines",
]

# Operational artifacts inside the feature directory (ledger-contract §1/§9;
# data-model §8 L161 — nothing else is ever written by the workflow tools).
LEDGER_NAME = "events.jsonl"
LOCK_NAME = ".workflow-events.lock"

# Catalog codes (workflow-surface-contracts.md §3 — literals are the
# machine-matchable contract; defined at the boundary that raises them).
CODE_VALIDATION_ERROR = "WORKFLOW_VALIDATION_ERROR"
CODE_ROOT_ESCAPE = "WORKFLOW_ROOT_ESCAPE"
CODE_NOT_FOUND = "WORKFLOW_NOT_FOUND"
CODE_STATE_CONFLICT = "WORKFLOW_STATE_CONFLICT"
CODE_DEP_UNMET = "WORKFLOW_DEP_UNMET"
CODE_LEDGER_CORRUPT = "WORKFLOW_LEDGER_CORRUPT"

# The six line-schema (envelope) keys (data-model §1 L9–L16).
_ENVELOPE_KEYS = frozenset({"event_id", "at", "run_id", "stage", "type",
                            "payload"})
_ENVELOPE_STR_KEYS = ("event_id", "at", "run_id", "stage", "type")

#: ``at`` format: UTC %Y-%m-%dT%H:%M:%SZ (ledger-contract §4 L42).
AT_FORMAT = "%Y-%m-%dT%H:%M:%SZ"

#: Corrupt-line excerpt window (utf-8 chars, replacement-decoded) carried in
#: refusal messages + warnings (§6 L68: line number + byte offset + excerpt).
_EXCERPT_CHARS = 120


# ============================================================================
# Corrupt-line classification (data-model §6 — the SINGLE shared definition,
# tasks.md L134: T009's ledger scan and T018/T022's fold consume ONE source)
# ============================================================================

#: One corrupt line: 1-based line number, 0-based byte offset in the file,
#: human-readable reason, truncated excerpt (§6 L68's naming requirement).
CorruptLine = namedtuple("CorruptLine", "lineno offset reason excerpt")


def scan_ledger_lines(raw: bytes):
    """Classify every line of a ledger file (data-model §6 — N2 LOCKED).

    PURE — operates on bytes only; no fs. A line is CORRUPT iff ANY of:

    (1) JSON parse fails;
    (2) the line-schema type check fails (non-object / missing envelope keys /
        wrong-typed envelope field — ``payload`` must be an object);
    (3) the line violates the envelope CONTRACT FORMAT (T22 — closes the
        classification vacuum): ``event_id`` fails ``^e\\d{4}$``, ``run_id``
        fails ``^r\\d{3}$``, ``type`` is outside the 7-value set, or ``stage``
        is outside the **14-value set** (the T15 set — contract.py's STAGES;
        the enumeration check MUST use 14 values, else this feature's own
        ledger would self-corrupt).

    Returns ``(records, corrupt)``: ``records`` = well-formed envelope dicts
    in file order — the ONLY authoritative set (N2 derivations consult it
    exclusively); ``corrupt`` = :class:`CorruptLine` entries.

    A trailing newline produces no phantom line; a file not ending in a
    newline still counts its last segment; an EMPTY file is a valid EMPTY
    ledger (zero lines — FR-011), not corrupt.
    """
    records: list[dict] = []
    corrupt: list[CorruptLine] = []
    segments = raw.split(b"\n")
    if segments and segments[-1] == b"":
        segments.pop()                     # trailing newline — not a line
    offset = 0
    for lineno, seg in enumerate(segments, 1):
        record, bad = _classify_line(seg, lineno, offset)
        if bad is None:
            records.append(record)
        else:
            corrupt.append(bad)
        offset += len(seg) + 1
    return records, corrupt


def _classify_line(seg: bytes, lineno: int, offset: int):
    """One line through the three corrupt checks; returns
    ``(record, None)`` when well-formed, ``(None, CorruptLine)`` when corrupt.
    """
    excerpt = seg[:_EXCERPT_CHARS].decode("utf-8", errors="replace")
    if len(seg) > _EXCERPT_CHARS:
        excerpt += "…"

    try:
        obj = json.loads(seg)
    except ValueError as exc:
        # JSONDecodeError ⊂ ValueError; also covers invalid utf-8 decoding.
        return None, CorruptLine(
            lineno, offset, f"JSON parse failure: {exc}", excerpt)

    if not isinstance(obj, dict):
        return None, CorruptLine(
            lineno, offset,
            f"line-schema type-check failure: not a JSON object "
            f"({type(obj).__name__})", excerpt)

    missing = sorted(k for k in _ENVELOPE_KEYS if k not in obj)
    if missing:
        return None, CorruptLine(
            lineno, offset,
            f"line-schema type-check failure: missing envelope key(s) "
            f"{missing}", excerpt)

    bad_types = [k for k in _ENVELOPE_STR_KEYS if not isinstance(obj[k], str)]
    if bad_types or not isinstance(obj["payload"], dict):
        return None, CorruptLine(
            lineno, offset,
            f"line-schema type-check failure: wrong-typed envelope "
            f"(non-str field(s): {bad_types}; payload is "
            f"{'object' if isinstance(obj['payload'], dict) else type(obj['payload']).__name__})",
            excerpt)

    # Class 3 — envelope CONTRACT FORMAT (§6; contract.py's regexes + the
    # 14-value STAGES set are reused verbatim — zero duplication).
    # T24/F1: FULLMATCH, not match — Python's ``$`` matches before a
    # trailing newline, so ``.match()`` accepted "e0001\n"-style ids while
    # fold.py's fullmatch refused the SAME line (silent registration-side
    # well-formedness + silent id reallocation collision). Both sides now
    # share ONE fullmatch discipline (contract.py's _highest_well_formed
    # and fold.py's _scan_line already used fullmatch).
    if not EVENT_ID_RE.fullmatch(obj["event_id"]):
        return None, CorruptLine(
            lineno, offset,
            f"envelope contract-format violation: event_id "
            f"{obj['event_id']!r} violates ^e\\d{{4}}$", excerpt)
    if not RUN_ID_RE.fullmatch(obj["run_id"]):
        return None, CorruptLine(
            lineno, offset,
            f"envelope contract-format violation: run_id {obj['run_id']!r} "
            f"violates ^r\\d{{3}}$", excerpt)
    if obj["type"] not in EVENT_TYPES:
        return None, CorruptLine(
            lineno, offset,
            f"envelope contract-format violation: type {obj['type']!r} "
            f"outside the 7-value set (ledger-contract §2)", excerpt)
    if obj["stage"] not in STAGES:
        return None, CorruptLine(
            lineno, offset,
            f"envelope contract-format violation: stage {obj['stage']!r} "
            f"outside the 14-value set (T15/OQ-001 — an 11-value check would "
            f"let this ledger self-corrupt)", excerpt)
    return obj, None


# ============================================================================
# Fold helpers over WELL-FORMED records (data-model §2/§3/§7 — N2: corrupt
# lines are invisible to every derivation; fold-dependent callers fail closed
# under a corrupt past BEFORE consulting these)
# ============================================================================

def _fold_runs(records: list[dict]) -> dict:
    """Per-run fold state over well-formed lines only: ``status`` = last
    ``state_transition.to`` (default ``pending`` — data-model §2); a run is
    KNOWN iff a well-formed ``run_dispatched`` exists for it; task/round ride
    the dispatch line."""
    runs: dict = {}
    for rec in records:
        rid = rec["run_id"]
        etype = rec["type"]
        if etype == "run_dispatched":
            runs[rid] = {"dispatched": True,
                         "task_id": rec["payload"].get("task_id"),
                         "round": rec["payload"].get("round"),
                         "status": "pending"}
        elif etype == "state_transition":
            info = runs.setdefault(rid, {"dispatched": False,
                                         "status": "pending"})
            info["status"] = rec["payload"]["to"]
    return runs


def _enforce_state_machine(records: list[dict], run_id: str,
                           frm: str, to: str) -> None:
    """FR-005/D-08: six legal transitions exhaustive; terminal states
    immutable; caller ``from`` must equal the FOLD-derived state (fail-closed
    stale-caller/corrupted-replay signal); unknown run ⇒ refusal (§6 L60's
    state-machine row governs ``state_transition``'s unknown-run)."""
    info = _fold_runs(records).get(run_id)
    if info is None or not info["dispatched"]:
        raise ServiceError(
            CODE_STATE_CONFLICT,
            f"state_transition references unknown run {run_id!r} — no "
            f"run_dispatched in the ledger (ledger-contract §6 state-machine "
            f"row; FR-005). Repair: register the run first (run_dispatched).")
    derived = info["status"]
    if frm != derived:
        raise ServiceError(
            CODE_STATE_CONFLICT,
            f"state_transition.from {frm!r} disagrees with the ledger-derived "
            f"state {derived!r} for run {run_id!r} — the fold is authoritative "
            f"(FR-005 fail-closed: stale-caller/corrupted-replay signal; "
            f"ledger-contract §6 L60). Repair: replay against the derived "
            f"state {derived!r}.")
    if derived in TERMINAL_STATES:
        raise ServiceError(
            CODE_STATE_CONFLICT,
            f"run {run_id!r} is in TERMINAL state {derived!r} — immutable; "
            f"every transition out is refused (FR-005/US1-AS4/SC-003). "
            f"Rework opens a NEW run (new run_id, round+1 — FR-007); it never "
            f"mutates a terminal run.")
    if (frm, to) not in LEGAL_TRANSITIONS:
        raise ServiceError(
            CODE_STATE_CONFLICT,
            f"transition {frm!r}→{to!r} is not one of the six legal "
            f"transitions (data-model §2 — exhaustive): pending→running, "
            f"pending→failed, pending→cancelled, running→verified, "
            f"running→failed, running→cancelled (FR-005).")


def _enforce_dep_gate(records: list[dict], blocked_by: list) -> None:
    """FR-006/D-09: every ``blocked_by`` task must have a run whose FOLDED
    status is ``verified`` at registration time (data-model §3 — a task with
    no runs at all is NOT verified; fold-dependent ⇒ N2 fail-closed under a
    corrupt past, enforced by the caller)."""
    verified_tasks = {info["task_id"] for info in _fold_runs(records).values()
                      if info["dispatched"] and info.get("task_id")
                      and info["status"] == "verified"}
    unmet = [t for t in blocked_by if t not in verified_tasks]
    if unmet:
        # T24/F3: echoed task names are TRUNCATED (≤ ECHO_MAX_CHARS each,
        # explicit marker) — the refusal message must not become an
        # amplification surface for caller-controlled sizes (pre-fix the
        # names echoed VERBATIM).
        raise ServiceError(
            CODE_DEP_UNMET,
            f"blocked_by task(s) without a verified run "
            f"({', '.join(map(echo_repr, unmet))}): every blocked_by task "
            f"MUST have a verified run (FR-006); a task with no runs at all "
            f"is NOT verified (data-model §3). Repair: complete (or "
            f"orchestrator-waive) the blocking task(s) first.")


def _enforce_round(records: list[dict], task_id: str, proposed_round: int) -> None:
    """FR-007/D-09 + T18: round = max(existing rounds for the task) + 1
    (``max(∅) := 0`` — a task with no rounds MUST carry round 1), ≤ the
    constant attempt cap (A10). The message distinguishes round≠max+1 from
    cap-exceeded (ledger-contract §6 L62)."""
    existing = [info["round"] for info in _fold_runs(records).values()
                if info["dispatched"] and info.get("task_id") == task_id
                and isinstance(info["round"], int)]
    validate_round(existing, proposed_round)


def _require_run(records: list[dict], run_id: str, etype: str) -> None:
    """Run-existence row (ledger-contract §6 L64): a non-dispatch lifecycle
    event referencing an unknown run_id ⇒ honest ``WORKFLOW_NOT_FOUND``.
    Identity-level (data-model §6): proceeds over WELL-FORMED lines — a run
    hidden behind a corrupt dispatch line is honestly reported absent (the
    proceed-with-warning class applies only when the run IS found)."""
    if not any(rec["type"] == "run_dispatched" and rec["run_id"] == run_id
               for rec in records):
        raise ServiceError(
            CODE_NOT_FOUND,
            f"{etype} references unknown run {run_id!r} — no run_dispatched "
            f"in the ledger (ledger-contract §6 run-existence row; "
            f"data-model §6 identity-level: absent ⇒ honest "
            f"WORKFLOW_NOT_FOUND). Repair: register the run first "
            f"(run_dispatched).")


def _enforce_migrated_once(records: list[dict]) -> None:
    """FR-011 one-time: the ledger already contains a ``ledger_migrated``
    event ⇒ second registration refused (ledger-contract §6/§8 — migration
    occurs at first ledger establishment). Fold-dependent (N2 fail-closed
    under a corrupt past, enforced by the caller)."""
    if any(rec["type"] == "ledger_migrated" for rec in records):
        raise ServiceError(
            CODE_STATE_CONFLICT,
            f"ledger already contains a ledger_migrated event — migration is "
            f"ONE-TIME (FR-011; ledger-contract §6/§8: a second registration "
            f"is refused; migration occurs at first ledger establishment). "
            f"No repair needed — the ledger stays as migrated.")


# ============================================================================
# Idempotency (FR-004; ledger-contract §5 — keys, hit shapes, divergence)
# ============================================================================

_IDEMPOTENT_TYPES = frozenset({"run_dispatched", "session_bound",
                               "metrics_backfilled", "commit_landed"})


def _idempotency_key(etype: str, run_id, stage: str, payload: dict):
    """The FR-004 keys (§5 L47): run_dispatched→(run_id); session_bound→
    (run_id); metrics_backfilled→(run_id, session_id); commit_landed→
    (run_id, stage). ``None`` for unkeyed types (state_transition —
    state-machine governed; recovery_scan — legitimately repeatable;
    ledger_migrated — one-time) AND for ``run_dispatched`` with OMITTED
    ``run_id``: auto-allocation produces a fresh id (§4), so there is no
    caller key to look up."""
    if etype not in _IDEMPOTENT_TYPES:
        return None
    if etype == "metrics_backfilled":
        return [run_id, payload["session_id"]]
    if etype == "commit_landed":
        return [run_id, stage]
    if etype == "run_dispatched":
        # Omitted run_id ⇒ auto-allocation (§4) — no caller key exists.
        return [run_id] if run_id is not None else None
    return [run_id]          # session_bound (run_id required — validated)


def _stored_key(rec: dict) -> list:
    """The key of a STORED well-formed line — recomputed with the same rules
    (§5 L47), so lookup compares like with like."""
    etype = rec["type"]
    if etype == "metrics_backfilled":
        return [rec["run_id"], rec["payload"]["session_id"]]
    if etype == "commit_landed":
        return [rec["run_id"], rec["stage"]]
    return [rec["run_id"]]


def _find_duplicate(records: list[dict], key: list, etype: str):
    """First well-formed line whose type + key match (file order — §5.3's
    zero-duplicate-keyed-lines invariant means at most one in practice)."""
    for rec in records:
        if rec["type"] != etype:
            continue
        if _stored_key(rec) == key:
            return rec
    return None


_MISSING = object()


def _divergent_fields(stored_payload: dict, new_payload: dict) -> list:
    """Payload-field divergence on a duplicate hit (FR-004/§5 L52–L54):
    envelope fields (``event_id``/``at``) are server-owned and EXCLUDED from
    the comparison; stored records are NEVER modified (append-only) —
    divergence is fail-visible, not silent."""
    out = []
    for k in sorted(set(stored_payload) | set(new_payload)):
        sv = stored_payload.get(k, _MISSING)
        nv = new_payload.get(k, _MISSING)
        if sv is not nv and sv != nv:
            out.append(k)
    return out


# ============================================================================
# Own minimal flock helper (D-04; FR-024 — never import store/lock.py)
# ============================================================================

@contextmanager
def _feature_lock(feature_dir: Path):
    """Blocking advisory ``flock`` on ``<feature-dir>/.workflow-events.lock``
    (ledger-contract §7 L75) — the own ~10-line helper (D-04: duplicating
    ``store/lock.py`` semantics is the honest price of FR-024 decoupling).

    The lock file is opened FRESH per registration: flock is per open-file-
    description (§7 L85), so fresh opens serialize same-process threads AND
    cross-process. ``os.close`` in ``finally`` releases the flock on EVERY
    path (success or refusal) — no descriptor leak."""
    fd = os.open(str(feature_dir / LOCK_NAME), os.O_RDWR | os.O_CREAT, 0o666)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


# ============================================================================
# Atomic append (§7 step 5; A15/FR-008)
# ============================================================================

def _atomic_append(ledger_path: Path, existing: bytes, line: str) -> None:
    """temp+rename append: ``tempfile.mkstemp`` (prefix ``.events-``) in the
    SAME directory as the target (A15 — same filesystem, inside root),
    ``fsync``, ``os.replace`` — atomic rename; readers see old-or-new, never
    partial (FR-008).

    The temp-unlink on failure is WRITE-FAILURE hygiene (the temp is a
    partial file no reader ever observes), NOT a rollback of the
    no-rollback-protected artifacts (dir/lock/ledger — R2-F1)."""
    fd, tmp = tempfile.mkstemp(dir=str(ledger_path.parent),
                               prefix=".events-", suffix=".partial")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(existing)
            fh.write(line.encode("utf-8"))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, ledger_path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# ============================================================================
# T24/F7 addendum (r090) — ENAMETOOLONG typing at the boundary syscalls
# ============================================================================
# ``resolve_feature_path`` (paths.py) passes an over-long feature name
# through untouched: non-strict resolve stats NOTHING (missing trailing
# components — measured 3.11/3.12/3.14), so r088's resolve-boundary F7
# mapping never fires for this input class. The FIRST syscalls that
# actually surface ENAMETOOLONG are INSIDE the boundary — the §7 step-0
# stat and the append-time mkdir. Same caller-input class as the F7
# finding ⇒ typed (:class:`WorkflowPathError` → the boundary's single
# WORKFLOW_VALIDATION_ERROR mapping in ``register``); EVERY OTHER errno
# re-raises VERBATIM — EACCES/ENOSPC/EROFS/ENOTDIR-class failures are
# ENVIRONMENT failures, not caller input, and masking them would be wrong
# (raw → the wiring layer's FR-021 blanket branch is their correct path).

def _stat_typed(ledger_path: Path, feature) -> bool:
    """``ledger_path.exists()`` — the §7 step-0 stat, ENAMETOOLONG leg
    typed (T24/F7 addendum r090).

    ≤3.12 raise ``OSError(ENAMETOOLONG)`` for an over-long feature name —
    and ONLY when the ancestor chain exists (a missing ancestor
    short-circuits stat to ENOENT → ``False`` on every runtime; measured
    r090); 3.14+ return ``False`` instead (measured r090 — the typed
    NOT_FOUND path, nothing to wrap). Other errnos re-raise verbatim
    (environment failures — never masked as caller input)."""
    try:
        return ledger_path.exists()
    except OSError as exc:
        if exc.errno != errno.ENAMETOOLONG:
            raise
        raise WorkflowPathError(
            f"feature path {feature!r} cannot be stat'd: "
            f"{type(exc).__name__}: {exc} "
            f"(WORKFLOW_VALIDATION_ERROR)"
        ) from exc


def _mkdir_typed(feature_dir: Path, feature) -> None:
    """``feature_dir.mkdir(parents=True, exist_ok=True)`` — the append-time
    directory creation, ENAMETOOLONG leg typed (T24/F7 addendum r090).

    The over-long feature's FIRST surfacing syscall on EVERY runtime
    (measured 3.12.16 + 3.14.10: resolve passed it through). Other errnos
    re-raise verbatim (environment failures — never masked as caller
    input). The over-long LEAF is never created; the only possible
    residue is the (empty) root itself when a missing ancestor takes the
    parents-recursion before the leaf fails (measured r090)."""
    try:
        feature_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        if exc.errno != errno.ENAMETOOLONG:
            raise
        raise WorkflowPathError(
            f"feature path {feature!r} cannot be created: "
            f"{type(exc).__name__}: {exc} "
            f"(WORKFLOW_VALIDATION_ERROR)"
        ) from exc


# ============================================================================
# LedgerIO — the boundary itself
# ============================================================================

class LedgerIO:
    """The single serialization boundary for workflow ledger registration
    (D-04; ledger-contract §7). Constructed with the CANONICAL workflow root
    (PURE — creates nothing, D-16 hermeticity); every registration rides
    :meth:`register`.

    ``service.py`` (T010) delegates its ``record_event`` tool method here and
    shapes the data-model §1.2 envelope around this module's return dict.

    Return contract (registration FACTS — the service adds ``ok``/``ledger``
    per the FR-021 envelope discipline):

        appended: bool
        event_id / at / run_id / stage / type: str
            — the EXISTING record's on an idempotent hit (§5 L51);
        duplicate: None | {"key": list, "existing_event_id": str,
                           "divergent_fields": list[str]}
        warnings: list[str]
            — ``WORKFLOW_LEDGER_CORRUPT:`` per corrupt line on EVERY proceed
              path (A12/N2); ``WORKFLOW_DUPLICATE_DIVERGENT:`` on a divergent
              hit (FR-004; also structured in ``duplicate.divergent_fields``).

    Refusals raise ``ServiceError(code, message)`` from the §3 catalog; every
    message names the offending field/line/value + the repair path. Every
    refusal path writes ZERO ledger bytes; pre-lock refusals create NOTHING
    (T17), in-boundary refusals leave the expected dir+lock residue (R2-F1 —
    no rollback, explicitly forbidden).
    """

    def __init__(self, workflow_root):
        # PURE — canonicalization only; creates NO directory, writes NO file,
        # touches NO store (D-16 hermeticity pin; data-model §8 L158).
        self.root = canonicalize_root(workflow_root)

    # -- public surface ------------------------------------------------------

    def register(self, feature, run_id, stage, type, payload) -> dict:
        """One registration — the full §7 sequence. Parameter names mirror
        the tool contract (workflow-surface-contracts §1 L11). Returns the
        registration-facts dict (class docstring); raises ServiceError on
        every refusal."""
        # ---- (0) PRE-LOCK pure sequence — creates NOTHING on any path ----
        # T24/F7 addendum (r090): the WHOLE sequence (resolve → validate →
        # §7 step-0 stat) plus the boundary entry (mkdir) run under ONE
        # mapping block — every OS-level path-failure surface raises
        # ``WorkflowPathError`` and is mapped HERE once (no duplicated
        # mappings; service.py's fold path reuses the same discipline).
        # Non-ENAMETOOLONG OSErrors re-raise VERBATIM from the typed
        # helpers below — environment failures are not caller input.
        try:
            feature_dir = resolve_feature_path(self.root, feature)

            self._validate_params(run_id, stage, type, payload)

            ledger_path = feature_dir / LEDGER_NAME
            if type != "run_dispatched" and not _stat_typed(ledger_path,
                                                            feature):
                raise ServiceError(
                    CODE_NOT_FOUND,
                    f"ledger for feature {feature!r} ({ledger_path}) does not "
                    f"exist — only run_dispatched creates a ledger (FR-011; "
                    f"ledger-contract §7 step 0 / T17: decided by a PRE-LOCK stat, "
                    f"ZERO creation — no directory, no lock file). Repair: register "
                    f"a run_dispatched for this feature first.")

            # ---- (1–6) ONE blocking flock over the whole critical section ----
            # Feature-directory creation belongs HERE — at append time, inside
            # the boundary, never at resolution (data-model §8 L160; FR-011:
            # only run_dispatched ever reaches a fresh directory). T24/F7
            # addendum (r090): the mkdir is the over-long feature's FIRST
            # surfacing syscall (resolve passes it untouched — measured
            # 3.11/3.12/3.14) — typed via _mkdir_typed, never raw.
            _mkdir_typed(feature_dir, feature)

            with _feature_lock(feature_dir):
                return self._register_locked(ledger_path, feature, run_id,
                                             stage, type, payload)
        except WorkflowRootEscapeError as exc:
            raise ServiceError(CODE_ROOT_ESCAPE, str(exc)) from exc
        except WorkflowPathError as exc:
            # T24/F7/F8 — OS-level resolution failures (null byte / symlink
            # loop / ENAMETOOLONG) + degenerate features ("" / "." /
            # root-equivalent) are TYPED refusals (WORKFLOW_VALIDATION_
            # ERROR), never raw exceptions and never root writes.
            # Addendum (r090): the ENAMETOOLONG leg also surfaces INSIDE
            # the boundary (≤3.12 stat / all-runtimes mkdir) — same
            # caller-input class, same single mapping.
            raise ServiceError(CODE_VALIDATION_ERROR, str(exc)) from exc

    # -- the critical section (caller holds the flock) ------------------------

    def _register_locked(self, ledger_path: Path, feature, run_id, stage: str,
                         type: str, payload: dict) -> dict:
        # In-boundary TOCTOU recheck (§7 step 0 note): a non-dispatch type
        # passes the pre-lock stat only when the ledger EXISTS; if it is
        # STILL absent here (pathological deletion race between pre-lock and
        # lock acquisition), refuse honestly — zero ledger writes; the
        # dir+lock residue is expected operational state (R2-F1 — no
        # rollback). A concurrent CREATION is found and proceeds normally.
        if type != "run_dispatched" and not ledger_path.exists():
            raise ServiceError(
                CODE_NOT_FOUND,
                f"ledger for feature {feature!r} ({ledger_path}) does not "
                f"exist — only run_dispatched creates a ledger (FR-011; "
                f"ledger-contract §7 step 0). Zero ledger bytes written. "
                f"Repair: register a run_dispatched for this feature first.")

        # Step 1 — read all lines (inside the boundary the file exists for
        # every type EXCEPT run_dispatched, whose first append creates it).
        existing = ledger_path.read_bytes() if ledger_path.exists() else b""

        # Step 2 — corrupt scan (all three classes; well-formed records are
        # the ONLY authoritative set for every derivation below).
        records, corrupt = scan_ledger_lines(existing)
        warnings = [
            f"{WARNING_LEDGER_CORRUPT} line {c.lineno} (byte offset "
            f"{c.offset}): {c.reason} — excerpt: {c.excerpt!r}"
            for c in corrupt
        ]

        # Step 3a — idempotency lookup (BEFORE every enforcement hook:
        # crash-resume replays of keyed types return the existing record
        # instead of tripping fold-dependent checks — §8; §5 L49).
        key = _idempotency_key(type, run_id, stage, payload)
        if key is not None:
            dup = _find_duplicate(records, key, type)
            if dup is not None:
                return self._duplicate_result(dup, key, payload, warnings)

        # Step 3b — enforcement hooks. Fold-dependent checks FAIL CLOSED
        # under a corrupt past (N2/FR-020/A12/D-13) — they refuse before
        # consulting the fold, naming the corrupt line; identity-level
        # checks proceed over well-formed lines (every proceed carries a
        # WORKFLOW_LEDGER_CORRUPT: warning — assembled above).
        if type == "state_transition":
            if corrupt:
                _refuse_corrupt(corrupt, "state machine (FR-005)")
            _enforce_state_machine(records, run_id, payload["from"],
                                   payload["to"])
        elif type == "run_dispatched":
            fold_dependent = bool(payload.get("blocked_by")) or (
                payload["task_id"] is not None)
            if corrupt and fold_dependent:
                check = ("dependency gate (FR-006)" if payload.get("blocked_by")
                         else "round discipline (FR-007)")
                _refuse_corrupt(corrupt, check)
            if payload.get("blocked_by"):
                _enforce_dep_gate(records, payload["blocked_by"])
            if payload["task_id"] is not None:
                _enforce_round(records, payload["task_id"], payload["round"])
        elif type == "ledger_migrated":
            if corrupt:
                _refuse_corrupt(corrupt, "ledger_migrated one-time (FR-011)")
            _enforce_migrated_once(records)
        elif type in ("session_bound", "metrics_backfilled", "commit_landed"):
            # Run-existence — identity-level: proceeds over well-formed lines;
            # absent run ⇒ honest NOT_FOUND (corrupt past does not change it).
            _require_run(records, run_id, type)
        # recovery_scan: no enforcement beyond shape (legitimately repeatable,
        # §8 L93) — proceeds even under a corrupt past (with warning).

        # Step 3c — id derivation (identity-level: WELL-FORMED ids only;
        # restart-safe — derived from the authoritative ledger, never a
        # process-local counter; overflow fails closed — D-06/FR-003/FR-010).
        run_id_out = (run_id if run_id is not None
                      else next_run_id(r["run_id"] for r in records))
        event_id = next_event_id(r["event_id"] for r in records)
        at = datetime.now(timezone.utc).strftime(AT_FORMAT)

        # Steps 4–5 — build the server-envelope line (§1 key order; caller
        # envelope values never authoritative — US1-AS10) + atomic append.
        line = json.dumps(
            {"event_id": event_id, "at": at, "run_id": run_id_out,
             "stage": stage, "type": type, "payload": payload},
            ensure_ascii=False) + "\n"
        _atomic_append(ledger_path, existing, line)

        return {"appended": True, "event_id": event_id, "at": at,
                "run_id": run_id_out, "stage": stage, "type": type,
                "duplicate": None, "warnings": warnings}

    # -- idempotent-hit response (§5 L51–L52) --------------------------------

    def _duplicate_result(self, existing_rec: dict, key: list,
                          new_payload: dict, warnings: list) -> dict:
        """Hit: the EXISTING record is returned, ZERO lines appended,
        ``duplicate`` block per data-model §1.2 L51; a divergent payload
        adds a ``WORKFLOW_DUPLICATE_DIVERGENT:`` warning naming the key and
        the divergent field(s) (FR-004 — fail-visible, not silent; stored
        records are NEVER modified)."""
        divergent = _divergent_fields(existing_rec["payload"], new_payload)
        if divergent:
            warnings = warnings + [
                f"{WARNING_DUPLICATE_DIVERGENT} idempotency key {key} — "
                f"divergent field(s): {', '.join(divergent)} — existing record "
                f"returned, zero lines appended (append-only; FR-004: stored "
                f"records are never modified)."]
        return {"appended": False,
                "event_id": existing_rec["event_id"],
                "at": existing_rec["at"],
                "run_id": existing_rec["run_id"],
                "stage": existing_rec["stage"],
                "type": existing_rec["type"],
                "duplicate": {"key": key,
                              "existing_event_id": existing_rec["event_id"],
                              "divergent_fields": divergent},
                "warnings": warnings}

    # -- pure param validation (pre-lock; §7 step 3 "may run before
    #    acquisition" — runs even earlier, still pure/zero-creation) ---------

    @staticmethod
    def _validate_params(run_id, stage: str, type: str, payload: dict) -> None:
        """Wire-param validation (ledger-contract §1/§2) + per-type payload
        validation (contract.py — required keys, enums, unknown keys, size
        bounds, shapes). Every refusal: ``WORKFLOW_VALIDATION_ERROR`` naming
        the offending field/value (§3 L90/L94)."""
        if not isinstance(type, str) or type not in EVENT_TYPES:
            raise ServiceError(
                CODE_VALIDATION_ERROR,
                f"type {type!r} is not one of the seven ledger contract types: "
                f"{sorted(EVENT_TYPES)} (ledger-contract §2)")
        if not isinstance(stage, str) or stage not in STAGES:
            raise ServiceError(
                CODE_VALIDATION_ERROR,
                f"stage {stage!r} is not one of the 14 legal stages: "
                f"{sorted(STAGES)} (ledger-contract §2 — the T15 14-value set; "
                f"an 11-value copy-back would corrupt this feature's own "
                f"ledger)")
        # run_id (§1 L10): required for all types EXCEPT run_dispatched
        # (optional there ⇒ auto-allocation §4); format-validated whenever
        # supplied (§4 L41 — explicit ids are honored subject to FR-004).
        if run_id is None:
            if type != "run_dispatched":
                raise ServiceError(
                    CODE_VALIDATION_ERROR,
                    f"run_id is required for {type!r} — omitted run_id is "
                    f"legal ONLY for run_dispatched (auto-allocation, "
                    f"ledger-contract §1/§4; FR-010)")
        elif not isinstance(run_id, str) or not RUN_ID_RE.fullmatch(run_id):
            # T24/F1 third anchor (same defect class, caller-input side):
            # ``.match()`` here would accept a trailing-newline run_id
            # ("r001\n") and STORE it — where the (fullmatch) corrupt scan
            # then refuses the same line: the tool would self-seed a
            # corrupt ledger. The wire boundary and both scans share ONE
            # fullmatch discipline.
            raise ServiceError(
                CODE_VALIDATION_ERROR,
                f"run_id {run_id!r} violates ^r\\d{{3}}$ (ledger-contract §2; "
                f"format-validated whenever supplied — §4)")
        validate_payload(type, payload)


def _refuse_corrupt(corrupt: list, check_name: str) -> None:
    """Fold-dependent refusal under a corrupt past (N2/FR-020/A12/§6 L68):
    ``WORKFLOW_LEDGER_CORRUPT`` naming the offending line (number + byte
    offset + truncated excerpt); zero writes; repair is a manual/orchestrator
    decision."""
    first = corrupt[0]
    total = (f"; {len(corrupt)} corrupt lines in total"
             if len(corrupt) > 1 else "")
    raise ServiceError(
        CODE_LEDGER_CORRUPT,
        f"fold-dependent check ({check_name}) refused under a corrupt ledger "
        f"(N2/FR-020/A12 — fail closed): line {first.lineno} (byte offset "
        f"{first.offset}) is corrupt — {first.reason} — excerpt: "
        f"{first.excerpt!r}{total}. Repair is a manual/orchestrator decision "
        f"(A12).")