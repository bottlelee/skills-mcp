"""N2 corrupt-line matrix (004/T022 — US3; FR-004/005/006/007/011/020).

POST-IMPL integration task — RED-first WAIVED per the F3 adjudication
(tasks.md L123/L165–L167): the implementation (T009 ledger corrupt scan,
T018 fold, T010 service delegation) already landed, so green-on-first-run is
the expected delivery evidence; a failure here that is NOT a test-authoring
error is a real implementation bug — STOP, do not patch src/.

Normative sources (assertions encode these, nothing invented)
-------------------------------------------------------------
- tasks.md L130 (T022 full text): corrupt classes = parse-fail /
  type-check-fail / contract-format violation (bad ``event_id``/``run_id``
  regex, out-of-7-set ``type``, out-of-**14-value** ``stage`` — T22);
  (a) four FOLD-DEPENDENT refusals under corrupt past; (b) IDENTITY-LEVEL
  proceeds each carrying a ``WORKFLOW_LEDGER_CORRUPT:`` warning (attack
  point 4 — T20 honest caveat); (c) metrics fold fails closed
  unconditionally; (d) T17 refusal-discipline re-check.
- data-model.md §6 (N2 LOCKED — the SINGLE shared corrupt-line definition,
  tasks.md L134): a line is corrupt iff (1) JSON parse fails, (2) the
  line-schema type check fails (non-object / missing envelope keys /
  wrong-typed envelope), or (3) the envelope CONTRACT FORMAT is violated
  (``event_id`` fails ``^e\\d{4}$``, ``run_id`` fails ``^r\\d{3}$``, ``type``
  outside the 7-value set, ``stage`` outside the **14-value set** — T15;
  an 11-value copy-back would let this feature's own ledger self-corrupt).
  The §6 classification table: fold-dependent checks (FR-005 state machine /
  FR-006 dep gate / FR-007 round discipline / FR-011 ledger_migrated one-time)
  REFUSE ``WORKFLOW_LEDGER_CORRUPT`` zero-writes under a corrupt past;
  identity-level ops (idempotency lookup / id derivation / run-existence /
  ledger-file existence) PROCEED over well-formed lines — EVERY proceed
  carries the ``WORKFLOW_LEDGER_CORRUPT:`` warning naming the line.
- contracts/ledger-contract.md §6 (enforcement rows L68–L69: the corrupt-past
  fold-dependent refusal row + the identity-level proceed-with-warning row)
  and §2 (enums: 7 types, 14 stages — the class-3 set sizes).
- contracts/workflow-surface-contracts.md §2.1 step 4 + §3 catalog: ANY
  corrupt line ⇒ ``WORKFLOW_LEDGER_CORRUPT`` naming the line (number + byte
  offset + truncated excerpt), fail closed (FR-020/US3-AS6); the warning
  token ``WORKFLOW_LEDGER_CORRUPT:`` is machine-matchable (success-envelope
  ``warnings``).
- spec.md FR-004 (idempotency keys), FR-005 (state machine), FR-006 (dep
  gate), FR-007 (round discipline), FR-011 (ledger creation + migrated
  one-time), FR-020 (fold fails closed on corrupt history; registration
  appends MAY proceed but MUST surface a typed warning), US3-AS5 (read-only
  byte-identity), US3-AS6 (corrupt fold refusal), [ASSUMPTION A12] (repair
  is a manual/orchestrator decision).
- research.md R7 (L76): under a corrupt ledger the appends that proceed are
  exactly ``session_bound`` / ``metrics_backfilled`` / ``commit_landed``
  (existing run) / ``run_dispatched`` with null ``task_id`` /
  ``recovery_scan``; the metrics fold fails closed UNCONDITIONALLY.

Corrupt injection dimensions (EVERY class-3 dimension has an injection
example — the 10 raw forms in ``_CORRUPT_FORMS`` below)
---------------------------------------------------------------------------
class 1 (parse-fail):        truncated JSON; non-JSON garbage
class 2 (type-check-fail):   non-object; missing envelope key; wrong-typed
                             envelope field; non-object ``payload``
class 3 (contract-format):   bad ``event_id`` regex; bad ``run_id`` regex;
                             out-of-7-set ``type``; out-of-**14-value**
                             ``stage`` (T22 headline — the stage dimension
                             is injected with a value outside ALL 14; the
                             14-value set's POSITIVE direction is pinned by
                             ``test_stage_14_value_set_all_wellformed``)

Coverage map (tasks.md L130 → test function)
---------------------------------------------
(a) four FOLD-DEPENDENT refusals under corrupt past — state_transition /
    blocked_by scan / task-bound dispatch round scan / second
    ``ledger_migrated`` — each ⇒ ``WORKFLOW_LEDGER_CORRUPT`` naming the
    line, ZERO writes (whole-file sha256 byte-identity, r065 method)
    → test_fold_dependent_refusals_under_corrupt_past (4 scenarios × 3
      representative classes; precedence: the corrupt refusal fires BEFORE
      the would-be DEP_UNMET / STATE_CONFLICT / success outcome)
    → test_registration_scan_refuses_every_corrupt_form (ALL 10 injection
      dimensions through the registration-side scan)
(b) IDENTITY-LEVEL proceeds — session_bound / metrics_backfilled /
    commit_landed (existing run) / ``run_dispatched`` with null task_id /
    recovery_scan — each success carries a ``WORKFLOW_LEDGER_CORRUPT:``
    warning naming the line (attack point 4; T20 honest caveat)
    → test_identity_level_proceeds_carry_corrupt_warning (5 ops)
    → test_t20_corrupt_line_hides_its_key_proceeds_fail_visible (the
      hidden-key residual: a corrupt line whose OWN key fields are
      well-formed hides its idempotency key — an append proceeds that a
      clean ledger would resolve as a duplicate hit; fail-visible via the
      warning, residual until manual repair A12)
(c) metrics fold fails closed unconditionally (FR-020/US3-AS6) — contrast
    with (b): identity ops proceed, the fold NEVER does
    → test_query_metrics_fails_closed_on_every_corrupt_form (ALL 10
      dimensions; strictly read-only — whole-tree sha256 before/after)
(d) T17 refusal discipline re-check — non-dispatch against nonexistent
    ledger ⇒ zero creation (no dir, no lock, no ledger)
    → test_t17_refusal_discipline_recheck_zero_creation (6 types)
supporting pins:
    → test_enum_cardinalities_pinned (7 types / 14 stages — the class-3
      set sizes T22's out-of-set injections measure against)
    → test_stage_14_value_set_all_wellformed (all 14 stages pass BOTH the
      wire-param enum AND the corrupt scan — the T15/OQ-001 14-value set;
      an 11-value copy-back would flag ``precheck``/``metrics``/``retro``)

Dual-backend: every test uses the conftest ``workflow`` fixture (T002), so
every case runs under BOTH ``local`` and ``sqlite`` configs — FR-024 parity
by construction (the workflow package touches only feature-directory files,
so backend parity is structural; the fixture proves it anyway).

Fixture-seeding boundary (same discipline as test_workflow_ledger_lifecycle.py)
-------------------------------------------------------------------------------
All clean ledger state rides ``WorkflowService.record_event``. The ONLY
direct fs write is the corrupt-line injection itself — corrupt lines are
precisely the scenario the service CANNOT produce (its validators refuse
malformed payloads before any write, FR-002), so seeding is the only honest
channel, mirroring the lifecycle file's seeding allowance.

Byte-identity method (r065): whole-file ``hashlib.sha256`` of EVERY file
under the workflow root, keyed by relative path, snapshotted before/after
each refusal/query — catches modified bytes AND new-file residue (e.g. a
leaked ``.events-*.partial`` temp) in one observation surface.
"""
from __future__ import annotations

import hashlib
import json

import pytest

from mcp_skills.config import load_config
from mcp_skills.service import ServiceError
from mcp_skills.workflow.contract import (
    EVENT_TYPES,
    STAGES,
    WARNING_LEDGER_CORRUPT,
)
from mcp_skills.workflow.service import WorkflowService

# Operational artifacts (ledger-contract §1/§9).
LEDGER_NAME = "events.jsonl"

# Catalog codes (workflow-surface-contracts.md §3) — literals are the
# machine-matchable contract.
CODE_NOT_FOUND = "WORKFLOW_NOT_FOUND"
CODE_LEDGER_CORRUPT = "WORKFLOW_LEDGER_CORRUPT"

# Non-dispatch types — the (d) T17 re-check matrix (FR-011; §7 step 0).
_NON_DISPATCH_TYPES = sorted(EVENT_TYPES - {"run_dispatched"})

# Class reason tokens — the registration-side scan (ledger.py
# ``_classify_line``) and the fold-side scan (fold.py ``_scan_line``)
# phrase the same three classes slightly differently; the tokens pin the
# CLASS (not the exact wording) so each injection dimension is verifiably
# classified by the dimension it was injected for.
_REG_REASON_TOKENS = {
    "parse": "JSON parse failure",
    "typecheck": "line-schema type-check failure",
    "contract": "envelope contract-format violation",
}
_FOLD_REASON_TOKENS = {
    "parse": "JSON parse failed",
    "typecheck": "line-schema type check failed",
    "contract": "contract-format violation",
}


# ============================================================================
# Payload builders (data-model §1.1 authoritative table — valid shapes only;
# mirrors test_workflow_ledger_lifecycle.py's builders, kept local: this is
# an additive file, cross-test imports are not the house pattern)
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
    """Valid ``state_transition`` payload (§1.1 row 3)."""
    p = {"from": frm, "to": to, "trigger": trigger}
    p.update(over)
    return p


_FULL_TOKENS = {"input": 100, "output": 20, "reasoning": 5, "cache_read": 50}


def _mb(session_id="ses_1", ended_at="2026-12-31T10:00:00Z", duration_s=42,
        tokens=None, notes="", **over):
    """Valid ``metrics_backfilled`` payload (§1.1 row 4; full-token record)."""
    p = {"session_id": session_id, "ended_at": ended_at,
         "duration_s": duration_s,
         "tokens": dict(_FULL_TOKENS) if tokens is None else tokens,
         "notes": notes}
    p.update(over)
    return p


def _cl(sha=None, anchor=None, **over):
    """Valid ``commit_landed`` payload (§1.1 row 5; [P10] sha|anchor)."""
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
# Corrupt-line injection forms (data-model §6 — ALL THREE classes; EVERY
# class-3 violation dimension has its own injection example)
# ============================================================================

def _envelope(**over):
    """A type-check-clean envelope (all six keys, str-typed, object
    payload) — class-3 forms start FROM this so the ONLY violation is the
    intended contract-format dimension (the scan checks classes in order:
    parse → type-check → contract-format)."""
    env = {
        "event_id": "e0001",
        "at": "2026-12-31T00:00:00Z",
        "run_id": "r001",
        "stage": "implement",
        "type": "session_bound",
        "payload": {"session_id": "ses_x", "named": True, "title": "t"},
    }
    env.update(over)
    return json.dumps(env)


_CORRUPT_FORMS = (
    # (form_id, class_label, raw_line) — raw bytes are written verbatim.
    # class 1 — JSON parse failure:
    ("parse-fail-truncated", "parse",
     '{"event_id": "e0001", "at": "2026-12-31T00:00:00Z", "run_id": "r001",'
     ' "stage": "implement", "type": "session_bound",'
     ' "payload": {"session_id": "ses_x"'),
    ("parse-fail-garbage", "parse", "!!! not json !!!"),
    # class 2 — line-schema type-check failure:
    ("typecheck-non-object", "typecheck", "[1, 2, 3]"),
    ("typecheck-missing-envelope-key", "typecheck",
     json.dumps({"event_id": "e0001", "at": "2026-12-31T00:00:00Z",
                 "run_id": "r001", "type": "session_bound",
                 "payload": {"session_id": "ses_x", "named": True,
                             "title": "t"}})),
    ("typecheck-wrong-typed-envelope", "typecheck",
     _envelope(event_id=42)),
    ("typecheck-payload-not-object", "typecheck",
     _envelope(payload="not-an-object")),
    # class 3 — envelope CONTRACT-FORMAT violation (T22 dimensions):
    ("contract-bad-event-id", "contract", _envelope(event_id="e99")),
    ("contract-bad-run-id", "contract", _envelope(run_id="r99")),
    ("contract-type-outside-7-set", "contract", _envelope(type="run_launched")),
    ("contract-stage-outside-14-set", "contract", _envelope(stage="deploy")),
)

_FORM_BY_ID = {form_id: (raw, cls) for form_id, cls, raw in _CORRUPT_FORMS}

# One representative per class for the scenario-precedence matrix (the
# full 10-dimension sweep runs through both the registration scan and the
# fold in their own tests).
_REPRESENTATIVE_FORMS = ("parse-fail-truncated", "typecheck-non-object",
                         "contract-stage-outside-14-set")


# ============================================================================
# Helpers
# ============================================================================

def _rec(service, feature, run_id, etype, payload, stage="implement"):
    """One registration through the service — the ONLY clean-state mutation
    channel (the corrupt line itself is fixture-seeded, see module docstring)."""
    return service.record_event(feature=feature, run_id=run_id, stage=stage,
                                type=etype, payload=payload)


def _dispatch(service, feature, run_id, task_id="T1", round_=1,
              blocked_by=None):
    return _rec(service, feature, run_id, "run_dispatched",
                _dp(task_id=task_id, round_=round_, blocked_by=blocked_by))


def _ledger_path(root, feature):
    return root / feature / LEDGER_NAME


def _ledger_bytes(root, feature):
    path = _ledger_path(root, feature)
    return path.read_bytes() if path.exists() else None


def _parse_lines(raw):
    if raw is None:
        return []
    return [json.loads(line) for line in raw.decode("utf-8").splitlines()
            if line.strip()]


def _line_count(root, feature):
    raw = _ledger_bytes(root, feature)
    return 0 if raw is None else raw.count(b"\n")


def _snapshot(root):
    """Whole-tree sha256 map (r065 byte-identity method): every file under
    the workflow root keyed by relative path. Catches modified bytes AND
    new-file residue (leaked temp files, stray dirs) in one surface."""
    if not root.exists():
        return {}
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*")) if p.is_file()
    }


def _files_under(root):
    """Sorted relative paths of everything under the root — the zero-creation
    observation surface (T17: no feature directory, no lock file, no ledger)."""
    if not root.exists():
        return []
    return sorted(str(p.relative_to(root)) for p in root.rglob("*"))


def _inject_corrupt(root, feature, raw):
    """Append ONE raw corrupt line to the ledger; returns its 1-based line
    number. Service-written lines always end with ``\\n``, so the injected
    line is ``count(b"\\n") + 1``."""
    path = _ledger_path(root, feature)
    lineno = _line_count(root, feature) + 1
    with path.open("a", encoding="utf-8") as fh:
        fh.write(raw + "\n")
    return lineno


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def wsf(workflow):
    """``(WorkflowService, workflow_root)`` wired exactly as production does
    (same construction as test_workflow_ledger_lifecycle.py's ``wsf``); the
    ``workflow`` fixture (T002) has already pointed
    ``MCP_SKILLS_WORKFLOW_ROOT`` at the isolated tmp root."""
    _service, _root = workflow
    return WorkflowService(load_config().workflow_root), workflow[0]


# ============================================================================
# Supporting pins — class-3 set sizes + the T22 14-value stage ruling
# ============================================================================

def test_enum_cardinalities_pinned():
    """T22/T15 cardinalities: the class-3 out-of-set injections measure
    against the 7-value ``type`` set and the **14-value** ``stage`` set
    (contract.py is the single authority — ledger.py/fold.py reuse it
    verbatim; an 11-value copy-back would corrupt this ledger itself)."""
    assert len(EVENT_TYPES) == 7
    assert len(STAGES) == 14


@pytest.mark.parametrize("stage", sorted(STAGES))
def test_stage_14_value_set_all_wellformed(wsf, stage):
    """T22 headline POSITIVE direction: every one of the 14 stage values
    (A13's 11 + OQ-001's ``precheck``/``metrics``/``retro``) passes BOTH
    the wire-param enum AND the corrupt scan — a line carrying any of the
    14 is WELL-FORMED (no corrupt warning), and a subsequent registration
    reads it back clean. An 11-value copy-back would flag the three
    OQ-001 extensions here (self-corruption)."""
    service, root = wsf
    feature = "specs/004-stage14"
    _dispatch(service, feature, "r001")

    res = _rec(service, feature, "r001", "recovery_scan",
               _rs(("f1",)), stage=stage)
    assert res["ok"] is True and res["appended"] is True
    assert res["warnings"] == []          # the stage-s line is well-formed

    # read-back proof: the NEXT registration's scan sees the stage-s line
    # as well-formed (no WORKFLOW_LEDGER_CORRUPT warning)
    res2 = _rec(service, feature, "r001", "recovery_scan",
                _rs(("f2",)), stage="implement")
    assert res2["ok"] is True and res2["appended"] is True
    assert res2["warnings"] == []


# ============================================================================
# (a) FOLD-DEPENDENT refusals under a corrupt past — N2/FR-020/A12
# ============================================================================

# scenario key → (operation, requires_migrated_scaffold, would-be outcome
# absent the corrupt line). The corrupt refusal must PRECEDE every one of
# these outcomes (precedence pinned per scenario).
_FOLD_DEPENDENT_SCENARIOS = {
    "state_transition": (
        lambda s, f: _rec(s, f, "r001", "state_transition",
                          _st("pending", "running")),
        False,
        "would SUCCEED — pending→running is one of the six legal "
        "transitions (FR-005)"),
    "blocked_by_scan": (
        lambda s, f: _dispatch(s, f, "r002", task_id="T2", round_=1,
                               blocked_by=["T1"]),
        False,
        "would refuse WORKFLOW_DEP_UNMET — T1 has no verified run "
        "(FR-006 dep gate)"),
    "round_scan": (
        lambda s, f: _dispatch(s, f, "r002", task_id="T1", round_=2),
        False,
        "would SUCCEED — round 2 = max(1) + 1 for task T1 "
        "(FR-007/T18 round discipline)"),
    "second_ledger_migrated": (
        lambda s, f: _rec(s, f, "r001", "ledger_migrated", _lm()),
        True,
        "would refuse WORKFLOW_STATE_CONFLICT — ledger_migrated is "
        "one-time (FR-011)"),
}


@pytest.mark.parametrize("scenario", sorted(_FOLD_DEPENDENT_SCENARIOS))
@pytest.mark.parametrize("form_id", _REPRESENTATIVE_FORMS)
def test_fold_dependent_refusals_under_corrupt_past(wsf, scenario, form_id):
    """(a) N2/FR-020/A12: under a corrupt past, every FOLD-DEPENDENT check
    refuses ``WORKFLOW_LEDGER_CORRUPT`` naming the corrupt line (number)
    BEFORE consulting the fold — ZERO writes (whole-tree sha256
    byte-identity), and the refusal PRECEDES the scenario's would-be
    outcome (success / DEP_UNMET / STATE_CONFLICT — the code assertion
    pins the precedence). Covers the four tasks.md scenarios × one
    representative per corrupt class."""
    service, root = wsf
    feature = "specs/004-fold-dep"
    op, requires_migrated, _would = _FOLD_DEPENDENT_SCENARIOS[scenario]

    _dispatch(service, feature, "r001")           # clean scaffold
    if requires_migrated:
        _rec(service, feature, "r001", "ledger_migrated", _lm())
    raw, cls = _FORM_BY_ID[form_id]
    lineno = _inject_corrupt(root, feature, raw)

    snap = _snapshot(root)
    with pytest.raises(ServiceError) as excinfo:
        op(service, feature)

    assert excinfo.value.code == CODE_LEDGER_CORRUPT
    assert f"line {lineno}" in excinfo.value.message   # names the line
    assert _REG_REASON_TOKENS[cls] in excinfo.value.message
    assert _snapshot(root) == snap            # ZERO writes — byte-identical


@pytest.mark.parametrize("form_id", [fid for fid, _cls, _raw in _CORRUPT_FORMS])
def test_registration_scan_refuses_every_corrupt_form(wsf, form_id):
    """(a) form sweep: the registration-side corrupt scan
    (``scan_ledger_lines``) recognises ALL TEN injection dimensions —
    each class-1/2/3 form, injected on its own, trips the fold-dependent
    refusal (``WORKFLOW_LEDGER_CORRUPT`` naming the line, correct class
    reason, zero writes). The single shared definition (tasks.md L134) is
    proven end-to-end through the service for every dimension."""
    service, root = wsf
    feature = "specs/004-reg-corrupt"
    _dispatch(service, feature, "r001")
    raw, cls = _FORM_BY_ID[form_id]
    lineno = _inject_corrupt(root, feature, raw)

    snap = _snapshot(root)
    with pytest.raises(ServiceError) as excinfo:
        _rec(service, feature, "r001", "state_transition",
             _st("pending", "running"))

    assert excinfo.value.code == CODE_LEDGER_CORRUPT
    assert f"line {lineno}" in excinfo.value.message
    assert _REG_REASON_TOKENS[cls] in excinfo.value.message
    assert _snapshot(root) == snap


# ============================================================================
# (b) IDENTITY-LEVEL proceeds under a corrupt past — warning-bearing
# ============================================================================

# op name → registration call (research.md R7's proceed list — exactly
# these five). Each runs against the corrupt-past scaffold.
_PROCEED_OPS = {
    "session_bound": lambda s, f: _rec(s, f, "r001", "session_bound", _sb()),
    "metrics_backfilled": lambda s, f: _rec(s, f, "r001", "metrics_backfilled",
                                            _mb()),
    "commit_landed": lambda s, f: _rec(s, f, "r001", "commit_landed",
                                       _cl(sha="abc1234")),
    "run_dispatched_null_task": lambda s, f: _dispatch(s, f, "r002",
                                                       task_id=None,
                                                       round_=1),
    "recovery_scan": lambda s, f: _rec(s, f, "r001", "recovery_scan",
                                       _rs(("finding-1",))),
}


@pytest.mark.parametrize("op_name", sorted(_PROCEED_OPS))
def test_identity_level_proceeds_carry_corrupt_warning(wsf, op_name):
    """(b) N2/FR-020/A12: the five IDENTITY-LEVEL registrations PROCEED
    under a corrupt past (append really happens — the corrupt past must
    not freeze future recording), and EVERY success carries a
    ``WORKFLOW_LEDGER_CORRUPT:`` warning naming the line (attack point 4
    — T20 honest caveat: fail-visible on EVERY proceed path). Historical
    lines stay untouched (FR-008 append-only)."""
    service, root = wsf
    feature = "specs/004-proceed"
    _dispatch(service, feature, "r001")           # clean run scaffold
    raw, _cls = _FORM_BY_ID[_REPRESENTATIVE_FORMS[0]]
    lineno = _inject_corrupt(root, feature, raw)
    prefix = _ledger_bytes(root, feature)         # history incl. corrupt line
    prefix_count = _line_count(root, feature)

    res = _PROCEED_OPS[op_name](service, feature)

    assert res["ok"] is True and res["appended"] is True
    assert len(res["warnings"]) == 1              # exactly the corrupt warning
    warning = res["warnings"][0]
    assert warning.startswith(WARNING_LEDGER_CORRUPT)   # "WORKFLOW_LEDGER_CORRUPT:"
    assert f"line {lineno}" in warning            # names the line

    # the append really happened: exactly one new line, history intact
    after = _ledger_bytes(root, feature)
    assert after.startswith(prefix)               # append-only (FR-008)
    assert _line_count(root, feature) == prefix_count + 1
    # parse ONLY the new last line (the corrupt history line is, by
    # construction, not JSON-parseable — _parse_lines would choke on it)
    new = json.loads(after.decode("utf-8").splitlines()[-1])
    assert new["event_id"] == res["event_id"]
    assert new["run_id"] == res["run_id"]
    # the new line is well-formed: full envelope, object payload
    assert set(new) == {"event_id", "at", "run_id", "stage", "type",
                        "payload"}
    assert isinstance(new["payload"], dict)


def test_t20_corrupt_line_hides_its_key_proceeds_fail_visible(wsf):
    """(b) attack point 4 — the T20 honest caveat, pinned: a corrupt line
    whose OWN key fields are well-formed HIDES its idempotency key (the
    lookup consults well-formed records ONLY, data-model §6), so a
    registration whose key the corrupt line already carries PROCEEDS as a
    fresh append — the duplicate a clean ledger would have resolved is
    appended instead. The consequence is fail-visible: the success carries
    the ``WORKFLOW_LEDGER_CORRUPT:`` warning naming the line; residual
    until manual repair (A12)."""
    service, root = wsf
    feature = "specs/004-hidden-key"
    _dispatch(service, feature, "r001")           # e0001, run r001

    # a CORRUPT session_bound for r001/ses_hidden — run_id/type/payload
    # (the key fields) are well-formed; only ``stage`` violates the
    # 14-value set (class 3) ⇒ the line is corrupt AND hides its key
    hidden = json.dumps({
        "event_id": "e0002", "at": "2026-12-31T00:00:00Z",
        "run_id": "r001", "stage": "deploy", "type": "session_bound",
        "payload": {"session_id": "ses_hidden", "named": True,
                    "title": "hidden bind"},
    })
    lineno = _inject_corrupt(root, feature, hidden)

    # register the SAME effective key (session_bound is keyed by run_id —
    # ledger-contract §5): the lookup cannot see the hidden key ⇒ appends
    res = _rec(service, feature, "r001", "session_bound",
               _sb(session_id="ses_hidden"))

    assert res["ok"] is True
    assert res["appended"] is True                # NOT a duplicate hit
    assert res["duplicate"] is None               # hidden from the lookup
    assert len(res["warnings"]) == 1
    assert res["warnings"][0].startswith(WARNING_LEDGER_CORRUPT)
    assert f"line {lineno}" in res["warnings"][0]

    # the residual is REAL: the file now carries TWO lines with the same
    # effective key (the hidden corrupt line + the appended one) —
    # fail-visible via the warning, bounded by manual repair (A12)
    rawtext = _ledger_bytes(root, feature).decode("utf-8")
    assert rawtext.count("ses_hidden") == 2       # hidden + appended
    assert len(_parse_lines(rawtext.encode("utf-8"))) == 3


# ============================================================================
# (c) metrics fold fails closed UNCONDITIONALLY — FR-020/US3-AS6
# ============================================================================

@pytest.mark.parametrize("form_id", [fid for fid, _cls, _raw in _CORRUPT_FORMS])
def test_query_metrics_fails_closed_on_every_corrupt_form(wsf, form_id):
    """(c) FR-020/US3-AS6: the contrast with (b) — identity OPS proceed,
    the metrics FOLD NEVER does. ANY corrupt line (every injection
    dimension) ⇒ ``WORKFLOW_LEDGER_CORRUPT`` naming the line, fail closed,
    never a silently-skipped result (no partial result is ever returned —
    ``pytest.raises`` IS the assertion that no result came back). The
    clean-ledger baseline in each case proves the refusal is caused by
    the injected line, not by the query. Strictly read-only (FR-018/
    US3-AS5): whole-tree sha256 before/after — no create/modify/delete
    anywhere."""
    service, root = wsf
    feature = "specs/004-fold-corrupt"
    _dispatch(service, feature, "r001")

    # clean baseline: the fold query succeeds, warnings ALWAYS [] on success
    clean = service.query_metrics(feature)
    assert clean["ok"] is True and clean["ledger_present"] is True
    assert clean["warnings"] == []

    raw, cls = _FORM_BY_ID[form_id]
    lineno = _inject_corrupt(root, feature, raw)

    snap = _snapshot(root)
    with pytest.raises(ServiceError) as excinfo:
        service.query_metrics(feature)

    assert excinfo.value.code == CODE_LEDGER_CORRUPT
    assert f"line {lineno}" in excinfo.value.message   # names the line
    assert _FOLD_REASON_TOKENS[cls] in excinfo.value.message
    assert _snapshot(root) == snap            # read-only — nothing touched


# ============================================================================
# (d) T17 refusal discipline re-check — FR-011 zero creation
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
def test_t17_refusal_discipline_recheck_zero_creation(wsf, etype):
    """(d) T17 refusal-discipline re-check (FR-011; §7 step 0): a NON-
    ``run_dispatched`` type against a nonexistent ledger ⇒ honest
    ``WORKFLOW_NOT_FOUND`` with ZERO creation — the pre-lock stat refuses
    before any fs effect: NO feature directory, NO lock file, NO ledger,
    the workflow root itself still absent (re-check inside the corrupt-line
    matrix: refusal discipline holds on this file's own surface too)."""
    service, root = wsf
    feature = "specs/004-t17-recheck"
    assert not root.exists()        # fixture: root deliberately uncreated

    with pytest.raises(ServiceError) as excinfo:
        _rec(service, feature, "r001", etype, _T17_PAYLOADS[etype])

    assert excinfo.value.code == CODE_NOT_FOUND
    assert not root.exists()            # zero creation — nothing anywhere
    assert _files_under(root) == []     # no dir, no lock, no ledger

# ============================================================================
# T24 findings (r088 A5 batch) — F1 trailing-newline event_id + F5
# duplicate-hit corrupt-warning pin
# ============================================================================

def test_t24_f1_trailing_newline_event_id_is_corrupt_not_silent(wsf):
    """T24/F1: an ``event_id`` carrying a trailing newline (``"e0001\\n"`` —
    the JSON ``\\u000a`` escape; hand-tampering, the tool never produces
    one) previously passed the REGISTRATION-side scan (``EVENT_ID_RE.match``
    — Python's ``$`` matches before a trailing newline) while the fold side
    (``fullmatch``) refused the SAME line: silent well-formedness on one
    side, corruption on the other — and id reallocation could collide with
    the tampered id with NO warning (the collision passed silently).

    Post-fix both sides share ONE fullmatch discipline: the tampered line
    classifies CORRUPT at registration, and the identity-level proceed
    (recovery_scan) carries the ``WORKFLOW_LEDGER_CORRUPT:`` warning naming
    it — the collision scenario is fail-visible, never silent.

    RED-first note: pre-fix this test fails on ``len(warnings) == 1`` (the
    pre-fix registration scan was SILENT — zero warnings on this ledger);
    the query leg passes on both sides (fold already used fullmatch — the
    consistency the fix restores on the registration side).
    """
    service, root = wsf
    feature = "specs/004-t24-f1"

    # Seed ONLY the tampered line — no well-formed dispatch. This is the
    # exact scenario where id reallocation reuses the colliding base id
    # (the tampered line is invisible to id derivation on BOTH sides —
    # fullmatch — so e0001 is reallocated; the difference post-fix is that
    # the collision is now VISIBLE via the corrupt warning). The feature
    # directory is seeded manually (no dispatch yet — the only clean-state
    # creator) — fixture seeding per this file's docstring.
    (root / feature).mkdir(parents=True)
    raw = _envelope(event_id="e0001\n", type="recovery_scan",
                    payload={"findings": ["tampered"]})
    _inject_corrupt(root, feature, raw)          # line 1

    res = _rec(service, feature, "r001", "recovery_scan", _rs(("f1",)))
    assert res["ok"] is True and res["appended"] is True
    assert len(res["warnings"]) == 1
    warning = res["warnings"][0]
    assert warning.startswith(WARNING_LEDGER_CORRUPT)
    assert "line 1" in warning                   # names the tampered line
    assert "event_id" in warning                 # names the dimension

    # the fold side refuses the same line (fail-closed — unchanged by the
    # fix; the registration side now AGREES with it)
    with pytest.raises(ServiceError) as excinfo:
        service.query_metrics(feature)
    assert excinfo.value.code == CODE_LEDGER_CORRUPT
    assert "event_id" in excinfo.value.message


def test_t24_f5_duplicate_hit_under_corrupt_past_carries_warning(wsf):
    """T24/F5 pin (mutant-verified r088): the idempotent-HIT path
    (``_register_locked``'s duplicate branch) is a PROCEED path — under a
    corrupt past it MUST carry the ``WORKFLOW_LEDGER_CORRUPT:`` warning
    (A12/N2: EVERY proceed path, not only the append paths).

    Pre-pin this branch's warning propagation was untested: a mutant
    stripping it (``_duplicate_result(dup, key, payload, [])``) kept the
    whole suite green (r086 F5 — the mutant survived). This test kills
    that mutant: with the propagation stripped, ``corrupt_warnings`` is
    empty and the test goes RED (verified r088 — mutant procedure and
    evidence in the r088 report).
    """
    service, root = wsf
    feature = "specs/004-t24-f5"
    _dispatch(service, feature, "r001")                       # well-formed run
    lineno = _inject_corrupt(root, feature, "!!! not json !!!")   # line 2

    snap = _snapshot(root)
    res = _dispatch(service, feature, "r001")                 # same key ⇒ HIT
    assert res["ok"] is True
    assert res["appended"] is False                           # zero appends (§5)
    assert res["duplicate"] is not None
    assert res["event_id"]                                    # existing record's

    corrupt_warnings = [w for w in res["warnings"]
                        if w.startswith(WARNING_LEDGER_CORRUPT)]
    assert corrupt_warnings, (
        "duplicate-hit proceed path under a corrupt past must carry the "
        f"WORKFLOW_LEDGER_CORRUPT: warning — warnings={res['warnings']!r}")
    assert f"line {lineno}" in corrupt_warnings[0]

    # a hit writes NOTHING (append-only; §5)
    assert _snapshot(root) == snap
