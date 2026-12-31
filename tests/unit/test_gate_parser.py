"""RED gate-parser corpus — 004-mcp-workflow-tools T013 (hyperdrive rule 12a).

EXECUTABLE SPEC for ``src/mcp_skills/workflow/gate.py`` (T014, not yet landed)
and its bounds constants in ``src/mcp_skills/workflow/contract.py`` (T005).
This file is deliberately RED: the top-level imports below fail at collection
time with ``ModuleNotFoundError: No module named 'mcp_skills.workflow'`` until
the package lands. T014 must green-flip this corpus WITHOUT editing it.

Authoritative sources (read order):

* ``specs/004-mcp-workflow-tools/contracts/gate-verdict-contract.md`` —
  AUTHORITATIVE. §1 (L5–L12): tool param ``report`` + bounds
  ``GATE_REPORT_MAX_BYTES = 256*1024`` (L11, oversized ⇒ typed tool error
  ``WORKFLOW_VALIDATION_ERROR``, refused BEFORE parsing, NOT a verdict) and
  fragment truncation ``GATE_FRAGMENT_MAX_BYTES = 512`` + literal marker
  ``…[gate-json fragment truncated]`` (L12). §2 (L14–L30): pinned
  first-failure-wins rule order (L16) — block discovery (L18–L21), JSON parse
  (L22), required top-level fields (L23), types with bool EXCLUDED (L24, rule
  4), enums N3 LOCKED ``{CRITICAL,HIGH,MEDIUM,LOW}`` (L25, rule 5), per-finding
  fields (L26, rule 6), blocking arithmetic counting ONLY confirmed ∧
  CRITICAL/HIGH (L27, rule 7), gate/blocking consistency either direction
  (L28, rule 8), A6 unknown-EXTRA-field tolerance (L30). §3 (L32–L70): result
  shape — findings VERBATIM (L50), invalid shape (L54–L66, raw_fragment null
  when no block exists to embed L63), declared gate/blocking NEVER echoed as
  trusted on invalid results (L68), findings-as-triage-aid (L69), ``ok:true``
  ALWAYS for in-bound input (L70). §4 (L72–L84): reason-code catalog. §5
  (L86–L88): SC-001 ≥10-family corpus obligation. §6 (L90–L94): independence —
  no fs/ledger/store access, pure function, records nothing (US2-AS8).
* ``specs/004-mcp-workflow-tools/spec.md`` — FR-013 (L113), FR-014 (L114),
  FR-015 (L115), SC-001 (L146), [ASSUMPTION A6] (L166), US2 acceptance
  scenarios AS1–AS8.
* ``specs/004-mcp-workflow-tools/tasks.md`` — T013 (this corpus) / T014
  (implementation must conform; bounds constants live in ``contract.py`` per
  T005's task text: ``GATE_REPORT_MAX_BYTES``, ``GATE_FRAGMENT_MAX_BYTES``).
* Module path pin: plan.md L88 (``workflow/gate.py — pure: gate-json parser``)
  + tasks.md T014 (``src/mcp_skills/workflow/gate.py``). Function-name pin:
  ``parse_gate`` — same family as the tool ``workflow_parse_gate`` and service
  method ``WorkflowService.parse_gate`` (surface-contracts §1 L12; tasks T015).

Pinned API surface (names/signatures fixed here; T014 conforms):

* ``mcp_skills.workflow.gate.parse_gate(report: str) -> dict`` — PURE
  function: exactly one parameter named ``report`` (the tool param,
  surface-contracts §1 L12), no clock/randomness/IO/state ⇒ determinism
  (FR-014/US2-AS7) is structural. Returns the §3 result dict with EXACTLY the
  keys ``{ok, valid, gate, blocking, findings, reason, reason_code,
  raw_fragment, warnings}`` — no routing/state affordance (FR-015).
* Oversized input (``len(report.encode("utf-8")) > GATE_REPORT_MAX_BYTES``):
  raises ``mcp_skills.service.ServiceError`` with ``code ==
  "WORKFLOW_VALIDATION_ERROR"`` — the codebase's single typed-error mechanism
  (pinned by test_workflow_contract.py's docstring; workflow-surface-
  contracts §3 L94 catalogs "gate report > 256 KB" under that code). T015's
  envelope machinery maps it to the tool error envelope; it is NOT a verdict
  (contract §1 L11).
* ``mcp_skills.workflow.contract.GATE_REPORT_MAX_BYTES`` /
  ``GATE_FRAGMENT_MAX_BYTES`` — imported (not re-invented) for bound-boundary
  tests (zero-invention discipline).

Malformed-family coverage (SC-001 requires ≥10 distinct families; this corpus
encodes 12 distinct reason families):

| # | Family (reason_code)              | Test function(s)                                  |
|---|-----------------------------------|---------------------------------------------------|
| 1 | ``MISSING_BLOCK``                 | ``test_missing_block_*`` (incl. US2-AS3)          |
| 2 | ``MULTIPLE_BLOCKS``               | ``test_multiple_blocks_*`` (US2-AS6)              |
| 3 | ``NON_TERMINAL_BLOCK``            | ``test_non_terminal_block_*`` (US2-AS6)           |
| 4 | ``JSON_UNPARSEABLE``              | ``test_json_unparseable_*``                       |
| 5 | ``MISSING_FIELD:<top-level>``     | ``test_missing_top_level_field[*]``               |
| 6 | ``MISSING_FIELD:findings[i].<k>`` | ``test_missing_finding_field[*]``                 |
| 7 | ``UNKNOWN_ENUM:severity=<v>``     | ``test_unknown_severity_enum[*]`` (drift, FR-014) |
| 8 | ``UNKNOWN_ENUM:gate=<v>``         | ``test_unknown_gate_enum_*`` (rule 5 covers gate) |
| 9 | ``GATE_BLOCKING_CONTRADICTION``   | ``test_contradiction_*`` (BOTH directions, US2-AS4)|
|10 | ``BLOCKING_ARITHMETIC_MISMATCH``  | ``test_blocking_arithmetic_*`` / ``test_empty_*`` |
|11 | ``TYPE_MISMATCH:blocking`` (bool) | ``test_bool_blocking_rejected[*]`` (contract rule 4)|
|12 | ``TYPE_MISMATCH:<other path>``    | ``test_top_level_type_mismatch[*]`` etc.          |

Plus: valid PASS verbatim (US2-AS1), valid FAIL structured (US2-AS2), A6
tolerance with ``GATE_UNKNOWN_FIELD:`` warnings, determinism double-parse
(US2-AS7), fragment truncation (512 B + marker; null on ``MISSING_BLOCK``),
oversized-input refusal (typed error, not verdict), ``ok:true`` ALWAYS, and
FR-015 no-side-effect assertions (signature pin + tmp-fs inventory).

Pure unit corpus: only one ``tmp_path`` use (the FR-015 fs-inventory check);
no backend fixture, no store, no env.
"""
from __future__ import annotations

import inspect
import json

import pytest

from mcp_skills.service import META_MAX_BYTES, ServiceError

# --- the modules under test do not exist yet (T005/T014 own them) ------------
# These imports ARE the intended red: pytest reports a collection error
# (ModuleNotFoundError: No module named 'mcp_skills.workflow') until the
# workflow package lands.
from mcp_skills.workflow.contract import (  # noqa: F401  (RED-first import)
    GATE_FRAGMENT_MAX_BYTES,
    GATE_REPORT_MAX_BYTES,
)
from mcp_skills.workflow.gate import parse_gate  # noqa: F401  (RED-first import)

# Literal marker pinned by gate-verdict-contract.md §1 L12 (contract §5 L88
# requires the truncation-marker family in the SC-001 corpus).
MARKER = "…[gate-json fragment truncated]"

FENCE = "```gate-json"

# Exact result-shape key set (contract §3 L36–L47 / §3 L54–L65; data-model §4).
# FR-015 encoding: the result carries classification ONLY — no routing /
# advancement / halt / record affordance may exist in the shape.
RESULT_KEYS = {
    "ok", "valid", "gate", "blocking", "findings",
    "reason", "reason_code", "raw_fragment", "warnings",
}


# --- helpers -----------------------------------------------------------------

def finding(fid="F1", severity="MEDIUM", confirmed=True, target="src/x.py::f",
            summary="finding summary", **extra):
    """One well-formed per-finding object (contract §2 rule 6 required keys)."""
    d = {"id": fid, "severity": severity, "confirmed": confirmed,
         "target": target, "summary": summary}
    d.update(extra)
    return d


def report(body: str, trailing: str = "") -> str:
    """Wrap a block body in the validator-report shape (one fence, terminal)."""
    return f"# Validator report\n\n{FENCE}\n{body}\n```\n{trailing}"


def assert_result_shape(r):
    assert set(r) == RESULT_KEYS  # contract §3 exact key set (FR-015: no extras)


def assert_valid(r, *, gate, blocking, findings):
    """Valid verdict — contract §3 L36–L47; findings VERBATIM (L50, US2-AS1/AS2)."""
    assert_result_shape(r)
    assert r["ok"] is True               # ok:true ALWAYS for in-bound input (L70)
    assert r["valid"] is True
    assert r["gate"] == gate
    assert r["blocking"] == blocking
    assert r["findings"] == findings     # verbatim, as produced by the validator
    assert r["reason"] is None
    assert r["reason_code"] is None
    assert r["raw_fragment"] is None
    assert isinstance(r["warnings"], list)


def assert_invalid(r, code):
    """FAIL-equivalent malformed verdict — contract §3 L52–L66 + FR-014."""
    assert_result_shape(r)
    assert r["ok"] is True               # malformed verdict is a RESULT, not an error (L70)
    assert r["valid"] is False           # SC-001: zero malformed inputs classify as PASS
    assert r["gate"] is None             # declared values NEVER echoed as trusted (L68)
    assert r["blocking"] is None
    assert r["reason_code"] == code      # machine-readable reason (FR-014)
    assert isinstance(r["reason"], str) and r["reason"]  # human-readable, names violation
    # FR-012 explicit coverage (contract §1 L12): reason stays under META_MAX_BYTES
    assert len(r["reason"].encode("utf-8")) <= META_MAX_BYTES
    assert isinstance(r["warnings"], list)


# --- family 1: MISSING_BLOCK (SC-001; US2-AS3) -------------------------------

def test_missing_block_no_block_at_all():
    # US2-AS3: no gate-json block ⇒ FAIL-equivalent "block missing", never PASS.
    r = parse_gate("# Validator report\n\nAll checks passed.\n")
    assert_invalid(r, "MISSING_BLOCK")
    # raw_fragment is null when no block exists to embed (contract §3 L63; T013).
    assert r["raw_fragment"] is None


def test_missing_block_other_fence_info_string_not_discovered():
    # Contract §2 rule 1 (L18): only fences whose info string is `gate-json`
    # are discovered; a plain ```json fence does NOT count as a verdict block.
    text = "# Report\n\n```json\n{\"gate\": \"PASS\", \"blocking\": 0, \"findings\": []}\n```\n"
    r = parse_gate(text)
    assert_invalid(r, "MISSING_BLOCK")


# --- family 2: MULTIPLE_BLOCKS (US2-AS6) --------------------------------------

def test_multiple_blocks_never_parsed_leniently():
    # Contract §2 rule 1 (L20): ≥2 blocks ⇒ MULTIPLE_BLOCKS; NO block is parsed
    # (structural ambiguity is never resolved leniently) — neither block's
    # declared values may surface.
    b1 = json.dumps({"gate": "PASS", "blocking": 0, "findings": []})
    b2 = json.dumps({"gate": "FAIL", "blocking": 1,
                     "findings": [finding(severity="CRITICAL")]})
    text = f"{FENCE}\n{b1}\n```\n\ninterim prose\n\n{FENCE}\n{b2}\n```\n"
    r = parse_gate(text)
    assert_invalid(r, "MULTIPLE_BLOCKS")


# --- family 3: NON_TERMINAL_BLOCK (US2-AS6) -----------------------------------

def test_non_terminal_block_substantive_content_after_fence():
    # Contract §2 rule 1 (L21): exactly one block but substantive (non-
    # whitespace) content follows the closing fence ⇒ NON_TERMINAL_BLOCK.
    body = json.dumps({"gate": "PASS", "blocking": 0, "findings": []})
    r = parse_gate(report(body, trailing="The validator also noted follow-up items."))
    assert_invalid(r, "NON_TERMINAL_BLOCK")


def test_trailing_whitespace_after_block_is_terminal_and_valid():
    # Complement to rule 1's "trailing whitespace aside" clause (contract §2
    # L21): whitespace-only trailing content keeps the block terminal ⇒ valid.
    body = json.dumps({"gate": "PASS", "blocking": 0, "findings": []})
    r = parse_gate(report(body, trailing="   \n\t\n"))
    assert_valid(r, gate="PASS", blocking=0, findings=[])


# --- family 4: JSON_UNPARSEABLE ------------------------------------------------

def test_json_unparseable_trailing_comma():
    # Contract §2 rule 2 (L22): block body is not valid JSON ⇒ JSON_UNPARSEABLE.
    # findings == []: included IFF the JSON parsed (contract §3 L60; T013).
    body = '{\n  "gate": "PASS",\n  "blocking": 0,\n  "findings": [],\n}'
    r = parse_gate(report(body))
    assert_invalid(r, "JSON_UNPARSEABLE")
    assert r["findings"] == []


# --- family 5: MISSING_FIELD (top-level, contract §2 rule 3 L23) --------------

@pytest.mark.parametrize("missing", ["gate", "blocking", "findings"])
def test_missing_top_level_field(missing):
    doc = {"gate": "PASS", "blocking": 0, "findings": [finding()]}
    del doc[missing]
    r = parse_gate(report(json.dumps(doc)))
    assert_invalid(r, f"MISSING_FIELD:{missing}")


# --- family 6: MISSING_FIELD (per-finding, contract §2 rule 6 L26) ------------

@pytest.mark.parametrize("key", ["id", "severity", "confirmed", "target", "summary"])
def test_missing_finding_field(key):
    # Path form pinned by contract §2 L26: MISSING_FIELD:findings[<i>].<key>.
    # (A missing `severity` is MISSING_FIELD here, NOT UNKNOWN_ENUM — there is
    # no value to enum-check; enum drift is family 7 below.)
    f = finding()
    del f[key]
    doc = {"gate": "PASS", "blocking": 0, "findings": [f]}
    r = parse_gate(report(json.dumps(doc)))
    assert_invalid(r, f"MISSING_FIELD:findings[0].{key}")


# --- family 7: UNKNOWN_ENUM severity (drift family, FR-014; N3 LOCKED) --------

@pytest.mark.parametrize("drifted", ["critical", "CRITICAL ", "BLOCKER"])
def test_unknown_severity_enum_drift_family(drifted):
    # Contract §2 rule 5 (L25): per-finding severity ∈ {CRITICAL, HIGH, MEDIUM,
    # LOW} (N3 LOCKED); anything else ⇒ UNKNOWN_ENUM:severity=<value> — the
    # machine-readable DRIFT family that lets the orchestrator tell contract
    # evolution apart from a genuine violation (FR-014; A6 consequence, spec
    # L166: unknown enum values are NOT tolerated). The <value> is carried
    # verbatim — case drift ("critical"), whitespace drift ("CRITICAL ") and
    # invention ("BLOCKER") each yield their exact string.
    f = finding(severity=drifted, confirmed=True)
    doc = {"gate": "FAIL", "blocking": 1, "findings": [f]}
    r = parse_gate(report(json.dumps(doc)))
    assert_invalid(r, f"UNKNOWN_ENUM:severity={drifted}")


def test_unknown_gate_enum_drift():
    # Rule 5 covers the gate enum too: gate ∈ {PASS, FAIL} (contract §2 L25)
    # ⇒ UNKNOWN_ENUM:gate=<value> on case drift.
    doc = {"gate": "pass", "blocking": 0, "findings": []}
    r = parse_gate(report(json.dumps(doc)))
    assert_invalid(r, "UNKNOWN_ENUM:gate=pass")


def test_locked_severity_enum_all_four_members_valid():
    # N3 enum LOCKED completeness (contract §2 L25; plan D-10 landing notes):
    # every member parses; the blocking arithmetic counts ONLY confirmed ∧
    # CRITICAL/HIGH — a confirmed MEDIUM/LOW finding never blocks (rule 7 L27;
    # plan: "LOW confirmed finding ⇒ valid verdict, non-blocking").
    for sev in ("CRITICAL", "HIGH", "MEDIUM", "LOW"):
        f = finding(severity=sev, confirmed=True)
        blocking = 1 if sev in ("CRITICAL", "HIGH") else 0
        gate = "FAIL" if blocking else "PASS"
        doc = {"gate": gate, "blocking": blocking, "findings": [f]}
        r = parse_gate(report(json.dumps(doc)))
        assert_valid(r, gate=gate, blocking=blocking, findings=[f])


# --- family 8: GATE_BLOCKING_CONTRADICTION, BOTH directions (rule 8 L28) ------

def test_contradiction_pass_blocking_two_us2_as4():
    # US2-AS4 verbatim: gate=PASS with blocking=2 ⇒ FAIL-equivalent
    # "gate/blocking inconsistency". The findings are arithmetic-consistent
    # (2 confirmed CRITICAL ⇒ rule 7 passes) so rule 8 — not rule 7 — is the
    # violation, per the pinned first-failure-wins order (contract §2 L16).
    findings = [
        finding(fid="F1", severity="CRITICAL", confirmed=True, target="src/a.py::x", summary="crash"),
        finding(fid="F2", severity="CRITICAL", confirmed=True, target="src/b.py::y", summary="crash 2"),
    ]
    doc = {"gate": "PASS", "blocking": 2, "findings": findings}
    r = parse_gate(report(json.dumps(doc)))
    assert_invalid(r, "GATE_BLOCKING_CONTRADICTION")
    # Declared gate/blocking NEVER echoed as trusted on invalid results
    # (contract §3 L68) — the suspect values are nulled, not repeated.
    assert r["gate"] is None
    assert r["blocking"] is None


def test_contradiction_fail_blocking_zero():
    # The OTHER direction (contract §2 L28 "either way"): gate=FAIL requires
    # blocking≥1; blocking=0 with arithmetic-consistent findings (zero
    # confirmed CRITICAL/HIGH ⇒ rule 7 passes) ⇒ GATE_BLOCKING_CONTRADICTION.
    findings = [finding(severity="MEDIUM", confirmed=True)]
    doc = {"gate": "FAIL", "blocking": 0, "findings": findings}
    r = parse_gate(report(json.dumps(doc)))
    assert_invalid(r, "GATE_BLOCKING_CONTRADICTION")


# --- family 9: BLOCKING_ARITHMETIC_MISMATCH (rule 7 L27) ----------------------

def test_blocking_arithmetic_mismatch_us2_as5():
    # US2-AS5 verbatim: block says gate=FAIL, blocking=1, but ZERO confirmed
    # CRITICAL/HIGH findings ⇒ FAIL-equivalent "blocking arithmetic mismatch"
    # (the declared count does not match the findings).
    findings = [
        finding(fid="F1", severity="MEDIUM", confirmed=True, target="src/a.py::x", summary="s1"),
        finding(fid="F2", severity="LOW", confirmed=False, target="src/b.py::y", summary="s2"),
    ]
    doc = {"gate": "FAIL", "blocking": 1, "findings": findings}
    r = parse_gate(report(json.dumps(doc)))
    assert_invalid(r, "BLOCKING_ARITHMETIC_MISMATCH")
    # Triage aid (contract §3 L60/L69; US2-AS5/AS8): JSON parsed and per-finding
    # shape held ⇒ findings still returned structured.
    assert r["findings"] == findings


def test_empty_findings_nonzero_blocking():
    # SC-001 family "empty findings with nonzero blocking" (contract §5 L88):
    # derived count 0 ≠ declared 2 ⇒ rule 7 fires (rule 7 precedes rule 8, so
    # this is arithmetic — not consistency — even though gate=FAIL/blocking=2
    # would itself be consistent).
    doc = {"gate": "FAIL", "blocking": 2, "findings": []}
    r = parse_gate(report(json.dumps(doc)))
    assert_invalid(r, "BLOCKING_ARITHMETIC_MISMATCH")


def test_arithmetic_checked_before_consistency_pinned_order():
    # Pinned first-failure-wins order (contract §2 L16): an input violating
    # BOTH rule 7 and rule 8 (PASS + blocking=2 + zero confirmed CRITICAL/HIGH)
    # carries rule 7's code — determinism requires the order, not leniency.
    doc = {"gate": "PASS", "blocking": 2, "findings": [finding(severity="MEDIUM", confirmed=True)]}
    r = parse_gate(report(json.dumps(doc)))
    assert_invalid(r, "BLOCKING_ARITHMETIC_MISMATCH")


def test_missing_field_checked_before_enum_pinned_order():
    # Same discipline one level up: rule 3 (required top-level fields) precedes
    # rule 5 (enums) — `findings` missing AND gate enum drifted ⇒ MISSING_FIELD.
    doc = {"gate": "MAYBE", "blocking": 0}
    r = parse_gate(report(json.dumps(doc)))
    assert_invalid(r, "MISSING_FIELD:findings")


# --- family 10: TYPE_MISMATCH bool-as-int (contract §2 rule 4 L24) ------------

@pytest.mark.parametrize("value", [True, False])
def test_bool_blocking_rejected(value):
    # Rule 4 (L24): `blocking` int with bool EXCLUDED — isinstance(x, bool)
    # rejected (Python bool is an int subclass; the exclusion is normative).
    # Tasks.md T013 global-rule-4 reference: bool-as-int ⇒ TYPE_MISMATCH.
    doc = {"gate": "PASS", "blocking": value, "findings": []}
    r = parse_gate(report(json.dumps(doc)))
    assert_invalid(r, "TYPE_MISMATCH:blocking")


@pytest.mark.parametrize("field,value", [("gate", 123), ("findings", "not-a-list")])
def test_top_level_type_mismatch(field, value):
    # Rule 4 (L24): gate str; findings list ⇒ TYPE_MISMATCH:<path>.
    doc = {"gate": "PASS", "blocking": 0, "findings": []}
    doc[field] = value
    r = parse_gate(report(json.dumps(doc)))
    assert_invalid(r, f"TYPE_MISMATCH:{field}")


def test_finding_confirmed_non_bool_type_mismatch():
    # Rule 6 (L26): per-finding `confirmed` must be bool — TYPE_MISMATCH
    # otherwise (severity "MEDIUM" is enum-valid, so rule 5 passes first).
    f = finding(confirmed="yes")
    doc = {"gate": "PASS", "blocking": 0, "findings": [f]}
    r = parse_gate(report(json.dumps(doc)))
    assert_invalid(r, "TYPE_MISMATCH:findings[0].confirmed")


# --- valid PASS (US2-AS1) ------------------------------------------------------

def test_valid_pass_findings_verbatim_us2_as1():
    # US2-AS1: report ending in a single well-formed gate-json block
    # (gate=PASS, blocking=0, findings present) ⇒ valid PASS with the
    # structured findings returned VERBATIM for triage (contract §3 L50).
    findings = [
        finding(fid="F1", severity="MEDIUM", confirmed=True,
                target="src/store.py::apply", summary="stale index entry"),
        finding(fid="F2", severity="LOW", confirmed=False,
                target="src/util.py::f", summary="cosmetic nit"),
    ]
    doc = {"gate": "PASS", "blocking": 0, "findings": findings}
    r = parse_gate(report(json.dumps(doc)))
    assert_valid(r, gate="PASS", blocking=0, findings=findings)
    assert r["warnings"] == []


def test_valid_pass_empty_findings():
    # Valid PASS with zero findings: blocking=0 ⇔ PASS, arithmetic 0 == 0.
    doc = {"gate": "PASS", "blocking": 0, "findings": []}
    r = parse_gate(report(json.dumps(doc)))
    assert_valid(r, gate="PASS", blocking=0, findings=[])


# --- valid FAIL (US2-AS2) ------------------------------------------------------

def test_valid_fail_structured_findings_us2_as2():
    # US2-AS2: gate=FAIL, blocking≥1, findings listed ⇒ valid FAIL; findings
    # returned structured (id/severity/confirmed/target/summary) for triage.
    # The confirmed LOW finding is EXCLUDED from the arithmetic (rule 7 L27:
    # MEDIUM/LOW never block — boxer step 6 verbatim).
    findings = [
        finding(fid="F1", severity="CRITICAL", confirmed=True, target="src/a.py::x", summary="crash"),
        finding(fid="F2", severity="HIGH", confirmed=True, target="src/b.py::y", summary="leak"),
        finding(fid="F3", severity="LOW", confirmed=True, target="src/c.py::z", summary="nit"),
    ]
    doc = {"gate": "FAIL", "blocking": 2, "findings": findings}
    r = parse_gate(report(json.dumps(doc)))
    assert_valid(r, gate="FAIL", blocking=2, findings=findings)
    assert r["warnings"] == []


# --- A6 tolerance: unknown EXTRA fields (contract §2 L30; spec L166) -----------

def test_unknown_top_level_extra_field_tolerated():
    # A6 (forward schema evolution): an unknown top-level field does NOT
    # invalidate the verdict; it yields a non-blocking warning starting
    # GATE_UNKNOWN_FIELD:<path> (contract §3 L46; T003 pins the
    # WARNING_GATE_UNKNOWN_FIELD token prefix "GATE_UNKNOWN_FIELD:").
    findings = []
    doc = {"gate": "PASS", "blocking": 0, "findings": findings, "schema_version": 2}
    r = parse_gate(report(json.dumps(doc)))
    assert_valid(r, gate="PASS", blocking=0, findings=findings)
    assert any(w.startswith("GATE_UNKNOWN_FIELD:") and "schema_version" in w
               for w in r["warnings"])


def test_unknown_finding_extra_field_tolerated():
    # Same tolerance per-finding; findings remain VERBATIM incl. the tolerated
    # extra field (contract §3 L50).
    findings = [finding(fid="F1", severity="MEDIUM", confirmed=True,
                        target="src/x.py::f", summary="s", extra_hint="x")]
    doc = {"gate": "PASS", "blocking": 0, "findings": findings}
    r = parse_gate(report(json.dumps(doc)))
    assert_valid(r, gate="PASS", blocking=0, findings=findings)
    assert any(w.startswith("GATE_UNKNOWN_FIELD:") and "extra_hint" in w
               for w in r["warnings"])


def test_a6_enum_drift_not_tolerated():
    # A6 consequence (spec L166): tolerance covers unknown FIELDS only —
    # unknown ENUM values remain fail-closed (cross-check of family 7).
    doc = {"gate": "PASS", "blocking": 0, "findings": [finding(severity="BLOCKER", confirmed=False)]}
    r = parse_gate(report(json.dumps(doc)))
    assert_invalid(r, "UNKNOWN_ENUM:severity=BLOCKER")


# --- determinism (US2-AS7; FR-014) ---------------------------------------------

def test_determinism_double_parse_identical():
    # US2-AS7: the same malformed input parsed repeatedly ⇒ verdict and reason
    # identical every time (FR-014: determinism is structural — pure function,
    # no clock/randomness; contract L3, §2 L16). Full-result equality pins
    # reason_code + reason + everything else.
    malformed_inputs = [
        "no block at all\n",
        report('{\n  "gate": "PASS",\n}'),  # JSON_UNPARSEABLE (trailing comma)
        report(json.dumps({"gate": "PASS", "blocking": 2, "findings": []})),  # arithmetic
        report(json.dumps({"gate": "FAIL", "blocking": 0, "findings": []})),  # contradiction
        report(json.dumps({"gate": "PASS", "blocking": 0,
                           "findings": [finding(severity="critical")]})),    # enum drift
    ]
    for text in malformed_inputs:
        first = parse_gate(text)
        second = parse_gate(text)
        assert first == second  # identical verdict AND reason, every time
        assert first["valid"] is False  # SC-001: zero malformed inputs classify as PASS
    valid_text = report(json.dumps({"gate": "FAIL", "blocking": 1,
                                    "findings": [finding(severity="CRITICAL")]}))
    assert parse_gate(valid_text) == parse_gate(valid_text)


# --- fragment truncation (contract §1 L12, §3 L63; FR-012/FR-013) --------------

def test_raw_fragment_truncated_with_marker():
    # An oversized offending block ⇒ raw_fragment truncated to the bounded
    # fragment length carrying the explicit marker `…[gate-json fragment
    # truncated]` at its tail (contract §1 L12 literal; §3 L63). Bound check
    # covers both readings of L12 (marker inside the 512 B, or body ≤512 B +
    # appended marker): total ≤ GATE_FRAGMENT_MAX_BYTES + marker bytes.
    huge = "x" * (GATE_FRAGMENT_MAX_BYTES * 8)  # ~4 KB summary ⇒ oversized block
    findings = [finding(fid="F1", severity="CRITICAL", confirmed=True,
                        target="src/a.py::x", summary=huge)]
    # Malformed (declared blocking 0 ≠ derived 1) so a raw_fragment is embedded.
    doc = {"gate": "FAIL", "blocking": 0, "findings": findings}
    r = parse_gate(report(json.dumps(doc, indent=2)))
    assert_invalid(r, "BLOCKING_ARITHMETIC_MISMATCH")
    frag = r["raw_fragment"]
    assert isinstance(frag, str) and frag
    assert frag.endswith(MARKER)  # explicit truncation marker at the tail
    assert len(frag.encode("utf-8")) <= GATE_FRAGMENT_MAX_BYTES + len(MARKER.encode("utf-8"))
    assert len(frag.encode("utf-8")) < len(huge)  # truncation actually happened
    # FR-012 explicit coverage (contract §1 L12): the full reason string stays
    # under META_MAX_BYTES even for a huge offending block.
    assert len(r["reason"].encode("utf-8")) <= META_MAX_BYTES


# --- oversized input: typed tool ERROR, NOT a verdict (contract §1 L11) --------

def test_oversized_input_typed_error_not_verdict():
    # > GATE_REPORT_MAX_BYTES (256 KB) ⇒ refused BEFORE parsing with the typed
    # error WORKFLOW_VALIDATION_ERROR (workflow-surface-contracts §3 L94) —
    # NOT a verdict dict. ServiceError is the codebase's single typed-error
    # mechanism (test_workflow_contract.py docstring; FR-021 envelope mapping).
    base = report(json.dumps({"gate": "PASS", "blocking": 0, "findings": []}))
    oversized = base + " " * (GATE_REPORT_MAX_BYTES + 1 - len(base.encode("utf-8")))
    assert len(oversized.encode("utf-8")) == GATE_REPORT_MAX_BYTES + 1
    with pytest.raises(ServiceError) as excinfo:
        parse_gate(oversized)
    assert excinfo.value.code == "WORKFLOW_VALIDATION_ERROR"


def test_input_at_exact_bound_still_parses():
    # "Input EXCEEDING it" (contract §1 L11) refuses; input AT the bound is
    # in-bound ⇒ a parsed verdict (boundary faithfulness). Trailing whitespace
    # padding keeps the block terminal (rule 1 "trailing whitespace aside").
    base = report(json.dumps({"gate": "PASS", "blocking": 0, "findings": []}))
    padded = base + " " * (GATE_REPORT_MAX_BYTES - len(base.encode("utf-8")))
    assert len(padded.encode("utf-8")) == GATE_REPORT_MAX_BYTES
    r = parse_gate(padded)
    assert_valid(r, gate="PASS", blocking=0, findings=[])


# --- ok:true ALWAYS for in-bound input (contract §3 L70) -----------------------

def test_ok_true_always_for_in_bound_input():
    # A malformed verdict is a successful parse with a FAIL-equivalent RESULT —
    # the tool's error channel is reserved for input-size refusal and internal
    # faults. Clients MUST branch on `valid`, not `ok`, for routing (the
    # orchestrator routes; the server only classifies — FR-015).
    texts = [
        "no block\n",
        report("{oops"),  # JSON_UNPARSEABLE
        report(json.dumps({"gate": "PASS", "blocking": 9, "findings": []})),  # arithmetic
    ]
    for text in texts:
        r = parse_gate(text)
        assert r["ok"] is True
        assert r["valid"] is False


# --- FR-015: parser never routes/advances/halts/records -------------------------

def test_parser_never_routes_advances_halts_or_records(tmp_path, monkeypatch):
    # FR-015 (spec L115) + contract §6 (L90–L94): the parser consumes ONLY the
    # input string — no file access, no ledger access, no skills-store access,
    # no state mutation, no recording; the result merely CARRIES what the
    # orchestrator needs (US2-AS8).
    # (a) API pin: exactly one parameter, named `report` — the pure function
    #     signature (surface-contracts §1 L12 pins the tool param).
    params = list(inspect.signature(parse_gate).parameters)
    assert params == ["report"]
    # (b) No fs mutation: parse valid + malformed + oversized-refusal inputs
    #     under a tmp CWD; the tree inventory must be byte-identical before/after.
    monkeypatch.chdir(tmp_path)

    def inventory():
        return {str(p): (p.stat().st_size, p.stat().st_mtime_ns)
                for p in sorted(tmp_path.rglob("*"))}

    before = inventory()
    parse_gate(report(json.dumps({"gate": "PASS", "blocking": 0, "findings": []})))
    parse_gate(report("{not json"))
    parse_gate("no block\n")
    with pytest.raises(ServiceError):
        parse_gate("x" * (GATE_REPORT_MAX_BYTES + 1))
    assert inventory() == before  # nothing created/modified/deleted
    # (c) No routing/state affordance in the result: the exact key set
    #     (RESULT_KEYS, asserted by assert_valid/assert_invalid on EVERY result
    #     above) carries classification only — no next-action/state fields.
