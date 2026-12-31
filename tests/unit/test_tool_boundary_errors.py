"""T054 — FR-021/FR-022 (F9 / SC-009) tool-boundary error unit matrix.

Provenance (shapes pinned VERBATIM from the contract artifacts):

* contracts/error-and-config-contracts.md §2.1 (FR-021 / D-10)::

      {"ok": false, "error": "VALIDATION_ERROR",
       "message": "required parameter '<name>' was not provided"}

  or for explicit-null: ``"message": "parameter '<name>' must not be null"}``.
  "sentinel/placeholder tokens (``...``) never propagate into service logic and
  never appear in any user-visible message (SC-009); applies to every tool
  parameter declared required via the ``...`` default convention today
  (action, scope, reason, proposal_id, …)."

* contracts/error-and-config-contracts.md §2.2 (FR-022 / D-09)::

      {"ok": false, "error": "INTERNAL_ERROR",
       "message": "<ExceptionTypeName> (internal details suppressed; see server logs)"}

  "at most a short exception-type token + truncated/genericized detail — no
  original exception message, no traceback, no internal paths/vars in any
  caller-visible field; the full traceback and original exception are recorded
  **server-side only** (logs)".

* spec.md Edge L154: "Explicit null vs omitted parameter: both produce
  named-parameter validation errors; whether the wording distinguishes 'missing'
  from 'explicitly empty' is left to plan, behavior class is identical." — plan
  D-10 fixes the two distinct wordings above (same ``VALIDATION_ERROR`` code).

Required-parameter matrix derivation (from src/mcp_skills/server.py at base
HEAD 2465cfc — the param specs whose declared default is the ``...`` sentinel):

* ``propose_skill_change`` (server.py L256–264): action, scope, reason
* ``apply_skill_change``   (L265–267, the only _register_write_tool tool): proposal_id
* ``discard_proposal``     (L268–271): proposal_id
* ``record_skill_run``     (L275–279): scope, skill_id, outcome
* ``search_skills`` / ``list_proposals``: no required params (defaults None)

Layer adjudication (plan coverage-map rows FR-021/FR-022: "unit-level wrapper
tests + e2e spot-check via real SDK client"): this module drives the dynamic
wrapper callables produced by the PRODUCTION ``build_server()`` registration
code (with the service layer stubbed and FastMCP tool-schema construction
intercepted) — i.e. exactly the code T055/T056 will change — WITHOUT touching
storage or transport. Consequences:

* no conftest ``backend`` parametrization: these legs are wrapper-level only;
  validation refusal must happen BEFORE any service/store interaction, so a
  store fixture would be meaningless here (single-instance adjudication per
  the T025/T031 doc/static-audit precedent);
* the wire path (real pydantic schema + real transport) is pinned separately in
  ``tests/e2e/test_error_quality_wire.py``;
* drift guard: ``test_required_param_enumeration_*`` behaviorally enumerates
  each PRODUCTION-registered tool's required set through the wrapper itself, so
  a future required-param addition/removal turns the gate red instead of going
  silently uncovered. The enumeration is wording-driven (it parses the §2.1
  pinned refusal message), hence implementation-shape agnostic — it survives
  T055's choice of how to let missing/null arguments reach the boundary check.

RED-first attribution: at HEAD every omission/explicit-null matrix leg and both
forced-fault legs are designed reds (flipped by T055 / T056 respectively); the
enumeration legs for the four write tools are also designed reds → T055 (HEAD
forwards the ``...`` sentinel into service logic instead of refusing). The five
green-first legs (tool-surface freeze, valid passthrough, ServiceError envelope
freeze, and the two no-required-param enumerations) pin behavior that is true
today and must stay true after T055/T056.

004/T012 — surface-freeze EQUALITY UPDATE rationale (the reversal-rationale
deliverable, T14 ruling / plan D-16(e)): this module is the ONE pre-feature
test file 004-mcp-workflow-tools modifies, and only ADDITIVELY. Why the
legacy set-equality guard is legitimately UPDATED rather than weakened or
bypassed:

* the test's OWN failure-message protocol demands it — the surface-freeze
  assertion's failure text says verbatim: "update REQUIRED_PARAMS/TOOL_METHOD
  in this module and re-derive from server.py registrations". A faithful
  FR-022/A14 registration of ``workflow_record_event`` (r055/T011) turns the
  six-tool equality red BY CONSTRUCTION; updating the pinned matrix is the
  protocol's sanctioned response, not gate-cheating;
* additive-only discipline: the six legacy REQUIRED_PARAMS/TOOL_METHOD
  entries and ALL existing assertions above stay BYTE-VERBATIM; the
  set-equality assertion is NOT weakened — it now pins SEVEN tools, a
  STRONGER guard; the new tool is NOT excluded from any enumeration;
* the stub loop's service dispatch (TOOL_TARGET below) is the D-16(a)
  sanctioned mechanical extension itself (boxer-check-tasks F2
  pre-adjudication) — NOT an assertion rewrite, so tripwire ii does not
  fire; tripwire ii fires only on rewriting assertion legs, the six legacy
  entries, or weakening the set-equality assertion;
* comparability for T028: the cumulative feature-end diff audit
  byte-compares this file against the feature base; keeping the legacy
  surface byte-verbatim keeps that audit a pure additions-only check.
"""
from __future__ import annotations

import asyncio
import inspect
import json
import logging
import re
from typing import Any

import pytest
from mcp.server.fastmcp import FastMCP

from mcp_skills.service import ServiceError, SkillsService
from mcp_skills.workflow import WorkflowService
import mcp_skills.server as server_mod

# --- pinned contract constants (verbatim; duplicated from the e2e module by
# design — the two allowed surfaces are these files + tasks.md, so no shared
# helper file may be added; edit BOTH if a contract artifact is ever amended) --
REQUIRED_WORDING = "required parameter '{name}' was not provided"
NULL_WORDING = "parameter '{name}' must not be null"
INTERNAL_MSG_TEMPLATE = "{type_name} (internal details suppressed; see server logs)"

# tool -> required params (derived from the `...` sentinel param specs in
# build_server, server.py L256–279 at base HEAD 2465cfc)
REQUIRED_PARAMS: dict[str, tuple[str, ...]] = {
    "propose_skill_change": ("action", "scope", "reason"),
    "apply_skill_change": ("proposal_id",),
    "discard_proposal": ("proposal_id",),
    "record_skill_run": ("scope", "skill_id", "outcome"),
    "search_skills": (),
    "list_proposals": (),
    # 004/T012 (D-16(a) additive entry): re-derived from the actual
    # build_server() registration (server.py L425–435) per this module's own
    # surface-freeze failure-message protocol — param_spec
    # {"feature": (str, ...), "run_id": (str | None, None),
    # "stage": (str, ...), "type": (str, ...), "payload": (dict, ...)}: the
    # `...`-sentinel-declared set is feature/stage/type/payload (declaration
    # order); run_id is deliberately NON-sentinel (nullable optional —
    # run_dispatched auto-allocation, ledger-contract §4), hence NOT
    # boundary-required.
    "workflow_record_event": ("feature", "stage", "type", "payload"),
    # 004/T016 (D-16(a) additive entry): re-derived from the actual
    # build_server() registration (server.py L452–458) per this module's own
    # surface-freeze failure-message protocol — param_spec
    # {"report": (str, ...)}: the SINGLE `...`-sentinel-declared param,
    # UNCONDITIONALLY required per gate-verdict-contract.md §1 L9 (no
    # legitimate-omission path — contrast record_event's run_id, whose
    # nullable omission is ledger-contract §4), hence the boundary-required
    # set is exactly ("report",).
    "workflow_parse_gate": ("report",),
    # 004/T020 (D-16(a) additive entry): re-derived from the actual
    # build_server() registration (server.py L483–497) per this module's own
    # surface-freeze failure-message protocol — param_spec
    # {"feature": (str, ...), "top_n": (int | None, 3)}: the SINGLE
    # `...`-sentinel-declared param, UNCONDITIONALLY required per
    # workflow-surface-contracts.md §1 (no ledger to query without a feature
    # identity), hence the boundary-required set is exactly ("feature",);
    # top_n is deliberately NON-sentinel — a TRUE optional with DECLARED
    # default 3 (r065/T019 registration: omission AND explicit-null both
    # resolve to 3 via the boundary's null-fill), and the 1..100 bound is
    # fold's single validation source (surface §2.2), hence NOT
    # boundary-required.
    "workflow_query_metrics": ("feature",),
}
# tool -> SkillsService method that the registration binds (hermetic stubbing)
TOOL_METHOD = {
    "propose_skill_change": "propose",
    "apply_skill_change": "apply",
    "discard_proposal": "discard",
    "record_skill_run": "record_skill_run",
    "search_skills": "search_skills",
    "list_proposals": "list_proposals",
    # 004/T012 (D-16(a) additive entry): the registration binds
    # WorkflowService.record_event (server.py L425) — note the stub target
    # class differs from the legacy six (dispatch via TOOL_TARGET below).
    "workflow_record_event": "record_event",
    # 004/T016 (D-16(a) additive entry): the registration binds
    # WorkflowService.parse_gate (server.py L452) — note the stub target
    # class differs from the legacy six (dispatch via TOOL_TARGET below).
    "workflow_parse_gate": "parse_gate",
    # 004/T020 (D-16(a) additive entry): the registration binds
    # WorkflowService.query_metrics (server.py L483) — note the stub target
    # class differs from the legacy six (dispatch via TOOL_TARGET below).
    "workflow_query_metrics": "query_metrics",
}

# 004/T012 — tool -> service class the registration binds (hermetic stub
# dispatch). boxer-check-tasks F2 pre-adjudication (binding for T016/T020):
# _build_captured's stub loop used to hardcode SkillsService per TOOL_METHOD
# entry, and SkillsService has NO record_event attribute (verified at base) —
# a bare workflow entry would raise AttributeError; the naive form is
# impossible. The parallel TOOL_TARGET dict is the PREFERRED dispatch form
# precisely because the six legacy REQUIRED_PARAMS/TOOL_METHOD entries then
# stay BYTE-VERBATIM (global rule 2). This mechanical dispatch extension IS
# the D-16(a) sanctioned additive mechanism itself and does NOT trigger
# tripwire ii (which fires only on assertion-leg rewrites, the six legacy
# entries, or a weakened set-equality assertion).
TOOL_TARGET: dict[str, type] = {
    "propose_skill_change": SkillsService,
    "apply_skill_change": SkillsService,
    "discard_proposal": SkillsService,
    "record_skill_run": SkillsService,
    "search_skills": SkillsService,
    "list_proposals": SkillsService,
    "workflow_record_event": WorkflowService,
    # 004/T016 (D-16(a) additive entry): rides T012's pre-adjudicated
    # dispatch — WorkflowService is already an established stub target, so
    # NO mechanical stub-loop extension is needed (tripwire ii not fired).
    "workflow_parse_gate": WorkflowService,
    # 004/T020 (D-16(a) additive entry): rides T012's pre-adjudicated
    # dispatch — WorkflowService is already an established stub target, so
    # NO mechanical stub-loop extension is needed (tripwire ii not fired).
    "workflow_query_metrics": WorkflowService,
}
REGISTERED_TOOL_NAMES = frozenset(REQUIRED_PARAMS)

_REQUIRED_RE = re.compile(r"required parameter '(.+)' was not provided")


class _ForcedInternalFault(RuntimeError):
    """Injected internal fault with caller-visible leak bait baked in."""

    DETAIL = "t054-fault-detail secret=/srv/t054/internal.py line 42"

    def __init__(self) -> None:
        super().__init__(self.DETAIL)


# --- harness ------------------------------------------------------------------
class _CapturingFastMCP(FastMCP):
    """FastMCP stand-in that records registrations instead of building them.

    Overriding ``add_tool`` skips pydantic Tool-schema construction, so the
    captured ``dynamic`` callables can be driven directly with arbitrary
    (missing/null) argument dicts — the unit layer tests the WRAPPER boundary
    itself; schema/transport behavior is pinned in the e2e module.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.captured_tools: dict[str, Any] = {}

    def add_tool(self, fn, **kwargs):  # noqa: D102 - interception only
        self.captured_tools[kwargs["name"]] = fn


def _build_captured(monkeypatch, tmp_path, *, overrides=None):
    """Build the PRODUCTION server registration path hermetically.

    Stubs every registered SkillsService method with a recorder (or an
    ``overrides`` replacement), points config at a throwaway local store, and
    intercepts tool registration so we get ``(tools, calls)``:
    ``tools[name] -> dynamic wrapper callable``, ``calls = [(method, kwargs)]``.
    Zero storage interaction, zero src modification (test-process monkeypatching
    only, restored by pytest).

    T012 (D-16/T14 additive): the stub loop dispatches each entry's target
    class through TOOL_TARGET (SkillsService for the legacy six,
    WorkflowService for the workflow tools — same monkeypatch-stub form), and
    config pins MCP_SKILLS_WORKFLOW_ROOT at a tmp_path subdirectory;
    WorkflowService's constructor is side-effect-free (D-16 hermeticity pin,
    T010), so no further hermeticity measure is needed.
    """
    monkeypatch.setenv("MCP_SKILLS_STORE", "local")
    monkeypatch.setenv("MCP_SKILLS_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("MCP_SKILLS_PROJECT", str(tmp_path / "project"))
    monkeypatch.setenv("MCP_SKILLS_DATA", str(tmp_path / "skills.db"))
    # 004/T012: hermetic workflow root for WorkflowService(config.workflow_root)
    monkeypatch.setenv("MCP_SKILLS_WORKFLOW_ROOT", str(tmp_path / "workflow"))
    monkeypatch.delenv("MCP_SKILLS_PROJECT_SLUG", raising=False)
    (tmp_path / "home").mkdir(parents=True, exist_ok=True)
    (tmp_path / "project").mkdir(parents=True, exist_ok=True)

    overrides = overrides or {}
    calls: list[tuple[str, dict]] = []

    def _make_stub(name: str):
        def stub(*args, **kwargs):
            calls.append((name, dict(kwargs)))
            return {"ok": True, "stub": name}
        stub.__name__ = name
        return stub

    for tool, method in TOOL_METHOD.items():
        replacement = overrides.get(method)
        # T012 service dispatch (F2 pre-adjudication — the D-16(a) sanctioned
        # mechanical extension): pick each entry's target class explicitly;
        # the legacy six resolve to SkillsService (behavior identical).
        target = TOOL_TARGET[tool]
        monkeypatch.setattr(target, method, replacement or _make_stub(method))

    monkeypatch.setattr(server_mod, "FastMCP", _CapturingFastMCP)
    srv = server_mod.build_server()
    assert isinstance(srv, _CapturingFastMCP)
    return srv.captured_tools, calls


def _call_tool(dyn, kwargs: dict):
    """Invoke a captured wrapper directly (Context slot filled for write tools)."""
    sig = inspect.signature(dyn)
    args: tuple = ()
    if "context" in sig.parameters:  # _register_write_tool shape
        args = (object(),)
    result = dyn(*args, **kwargs)
    if inspect.isawaitable(result):
        result = asyncio.run(result)
    return result


def _result_text(result) -> str:
    return result.content[0].text


def _payload(raw: str):
    try:
        parsed = json.loads(raw)
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


# --- matrix legs (designed reds → T055) --------------------------------------
_CASES = [
    (tool, param, mode)
    for tool, params in REQUIRED_PARAMS.items()
    for param in params
    for mode in ("omission", "explicit-null")
]


@pytest.mark.parametrize("tool,param,mode", _CASES,
                         ids=[f"{t}::{p}::{m}" for t, p, m in _CASES])
def test_required_param_matrix(tool, param, mode, monkeypatch, tmp_path):
    """One-round-trip §2.1 VALIDATION_ERROR naming the exact parameter.

    Every OTHER required param is filled with a benign value so the refusal —
    once T055 lands — can only name ``param``; no implementation ordering can
    make the assertion ambiguous.
    """
    tools, calls = _build_captured(monkeypatch, tmp_path)
    dyn = tools[tool]

    kwargs = {p: "x" for p in REQUIRED_PARAMS[tool] if p != param}
    if mode == "explicit-null":
        kwargs[param] = None  # omission simply leaves it out

    expected_msg = (REQUIRED_WORDING.format(name=param) if mode == "omission"
                    else NULL_WORDING.format(name=param))
    result = _call_tool(dyn, kwargs)
    raw = _result_text(result)
    payload = _payload(raw)
    tool_calls = [c for c in calls if c[0] == TOOL_METHOD[tool]]

    shape_ok = (
        result.isError is True
        and payload is not None
        and set(payload) == {"ok", "error", "message"}
        and payload.get("ok") is False
        and payload.get("error") == "VALIDATION_ERROR"
        and payload.get("message") == expected_msg
    )
    assert shape_ok, (
        f"[T055 flip target — D-10/§2.1] {tool} with '{param}' {mode} must return the "
        f"boundary VALIDATION_ERROR {{\"ok\": false, \"error\": \"VALIDATION_ERROR\", "
        f"\"message\": \"{expected_msg}\"}} in one round trip; observed isError="
        f"{result.isError} raw={raw!r}; service-layer calls recorded={tool_calls!r}"
    )
    # SC-009: no sentinel/placeholder token user-visible, ever.
    assert "..." not in raw, (
        f"[SC-009] placeholder token '...' leaked into the user-visible message for "
        f"{tool}::{param}::{mode}: {raw!r}"
    )
    # FR-021: nothing refusal-bound reaches service-layer logic at all.
    assert tool_calls == [], (
        f"[T055 flip target — FR-021] service logic was reached for "
        f"{tool}::{param}::{mode} with {tool_calls!r}; the boundary must refuse "
        f"BEFORE the service call runs"
    )


# --- behavioral enumeration / drift guard -------------------------------------
@pytest.mark.parametrize("tool", sorted(REGISTERED_TOOL_NAMES))
def test_required_param_enumeration(tool, monkeypatch, tmp_path):
    """The wrapper's required set == the declared matrix (behaviorally derived).

    Fills nothing, reads each §2.1-shaped refusal, fills the named param with a
    benign value and repeats until the boundary stops refusing. Wording-driven,
    so it stays valid across T055 implementation choices — but any ADDITION or
    REMOVAL of a required param in build_server turns this gate red until the
    pinned matrix above is updated (the executable form of "cover them ALL").
    """
    tools, calls = _build_captured(monkeypatch, tmp_path)
    # Surface freeze first: registration drift shows up here directly.
    assert set(tools) == set(REGISTERED_TOOL_NAMES), (
        f"registered tool surface drifted: {sorted(tools)} != "
        f"{sorted(REGISTERED_TOOL_NAMES)} — update REQUIRED_PARAMS/TOOL_METHOD "
        f"in this module and re-derive from server.py registrations"
    )
    dyn = tools[tool]
    expected = set(REQUIRED_PARAMS[tool])

    filled: dict[str, str] = {}
    found: set[str] = set()
    for _ in range(len(expected) + 10):  # generous guard against non-terminating loops
        result = _call_tool(dyn, dict(filled))
        payload = _payload(_result_text(result))
        msg = (payload or {}).get("message") if (payload or {}).get(
            "error") == "VALIDATION_ERROR" else None
        match = _REQUIRED_RE.fullmatch(msg) if isinstance(msg, str) else None
        if not match:
            break
        name = match.group(1)
        assert name not in found, f"{tool}: boundary named '{name}' twice — harness fault"
        found.add(name)
        filled[name] = "x"

    tool_calls = [c for c in calls if c[0] == TOOL_METHOD[tool]]
    assert found == expected, (
        f"[T055 flip target — SC-009 coverage] behavioral enumeration of {tool} "
        f"found required params {sorted(found)} but the pinned matrix declares "
        f"{sorted(expected)}. At HEAD this fails because the wrapper forwards the "
        f"'...' sentinel instead of refusing; service-layer calls recorded="
        f"{tool_calls!r}"
    )
    # FR-021: once every required param is supplied, the service call that runs
    # must carry zero placeholder-like values.
    for _, kwargs in tool_calls:
        leaks = {k: v for k, v in kwargs.items() if v is Ellipsis}
        assert not leaks, (
            f"[FR-021] sentinel leaked into service logic for {tool}: kwargs={kwargs!r}"
        )


# --- forced internal fault legs (designed reds → T056) ------------------------
def _raiser(*args, **kwargs):
    raise _ForcedInternalFault()


_FAULT_CASES = [
    ("propose_skill_change", "propose"),   # sync _register_tool wrapper path
    ("apply_skill_change", "apply"),       # async _register_write_tool wrapper path
]


@pytest.mark.parametrize("tool,method", _FAULT_CASES, ids=[t for t, _ in _FAULT_CASES])
def test_forced_fault_internal_error_contained(tool, method, monkeypatch, tmp_path,
                                               caplog):
    """§2.2 containment: genericized caller response + logs-only full traceback."""
    tools, _ = _build_captured(monkeypatch, tmp_path, overrides={method: _raiser})
    dyn = tools[tool]
    kwargs = {p: "x" for p in REQUIRED_PARAMS[tool]}

    caplog.set_level(logging.DEBUG)
    result = _call_tool(dyn, kwargs)
    raw = _result_text(result)
    payload = _payload(raw)
    expected_msg = INTERNAL_MSG_TEMPLATE.format(
        type_name=_ForcedInternalFault.__name__)

    shape_ok = (
        result.isError is True
        and payload is not None
        and set(payload) == {"ok", "error", "message"}
        and payload.get("ok") is False
        and payload.get("error") == "INTERNAL_ERROR"
        and payload.get("message") == expected_msg
    )
    assert shape_ok, (
        f"[T056 flip target — D-09/§2.2] forced fault through {tool} must return "
        f"{{\"ok\": false, \"error\": \"INTERNAL_ERROR\", \"message\": \"{expected_msg}\"}}; "
        f"observed isError={result.isError} raw={raw!r}"
    )
    # FR-022 leak negatives: no original message / traceback / internal paths in
    # ANY caller-visible field.
    for bait in (_ForcedInternalFault.DETAIL, "/srv/t054", "Traceback"):
        assert bait not in raw, (
            f"[T056 flip target — FR-022] internal detail {bait!r} leaked into the "
            f"caller-visible response for {tool}: {raw!r}"
        )
    # SC-009 recoverability: 100% of forced-fault cases leave the FULL traceback
    # server-side. Harness is in-process, so caplog IS the server log capture.
    assert "Traceback (most recent call last)" in caplog.text, (
        f"[T056 flip target — SC-009] no full traceback recoverable from server logs "
        f"for the forced {tool} fault; captured log text={caplog.text!r}"
    )
    assert _ForcedInternalFault.DETAIL in caplog.text, (
        f"[T056 flip target — SC-009] the original exception detail is absent from "
        f"server logs for the forced {tool} fault; captured={caplog.text!r}"
    )


# --- green-first legs (true at HEAD; must stay true after T055/T056) ----------
def test_valid_call_passthrough_unchanged(monkeypatch, tmp_path):
    """A fully-supplied call still reaches the service with its given values.

    Pins the frozen pass-through semantics: every supplied kwarg arrives at the
    service UNCHANGED (the wrapper's default-filling for omitted OPTIONAL params
    is pre-existing behavior and not what this leg pins), no sentinel value is
    ever forwarded, and a fully-valid call yields ok JSON with isError=False.
    """
    tools, calls = _build_captured(monkeypatch, tmp_path)
    kwargs = {"action": "create", "scope": "global", "skill_id": "svc-x",
              "reason": "r-x"}
    result = _call_tool(tools["propose_skill_change"], kwargs)
    assert result.isError is False
    payload = _payload(_result_text(result))
    assert payload == {"ok": True, "stub": "propose"}, payload
    assert len(calls) == 1, f"expected exactly one service call, got {calls!r}"
    method, received = calls[0]
    assert method == "propose"
    for key, value in kwargs.items():
        assert received.get(key) == value, (
            f"service received drifted kwarg {key}={received.get(key)!r}, expected "
            f"{value!r}; full record={calls!r}"
        )
    leaks = {k: v for k, v in received.items() if v is Ellipsis}
    assert not leaks, (
        f"[FR-021] sentinel leaked into a fully-valid pass-through: kwargs={received!r}"
    )


def test_service_error_envelope_shape_frozen(monkeypatch, tmp_path):
    """The existing ServiceError -> §envelope mapping (§1.2 frozen codes) is intact.

    Freezes the B6 shaping (``_fail``: ok/error/message + isError) that §2.1/§2.2
    responses build on — T055/T056 must not reshape it for other code classes.
    """
    def envelope_raiser(*args, **kwargs):
        raise ServiceError("VALIDATION_ERROR", "stub-envelope-probe")

    tools, _ = _build_captured(monkeypatch, tmp_path,
                               overrides={"apply": envelope_raiser})
    result = _call_tool(tools["apply_skill_change"], {"proposal_id": "p-x"})
    assert result.isError is True
    payload = _payload(_result_text(result))
    assert payload == {"ok": False, "error": "VALIDATION_ERROR",
                       "message": "stub-envelope-probe"}, payload