"""Canonical gate-verdict parser — 004-mcp-workflow-tools T014 (FR-013/FR-014/FR-015).

Executable spec: ``tests/unit/test_gate_parser.py`` (T013 corpus — this module
conforms to it without editing it). Normative sources (read order):

* ``specs/004-mcp-workflow-tools/contracts/gate-verdict-contract.md`` —
  AUTHORITATIVE. §1 (L5–L12): param ``report``; input bound
  ``GATE_REPORT_MAX_BYTES`` (exceeding ⇒ typed ``WORKFLOW_VALIDATION_ERROR``
  refused BEFORE parsing — NOT a verdict); ``raw_fragment`` truncation to
  ``GATE_FRAGMENT_MAX_BYTES`` utf-8 bytes carrying the explicit marker
  ``GATE_FRAGMENT_TRUNCATION_MARKER`` (``…[gate-json fragment truncated]``);
  reason stays under ``META_MAX_BYTES`` (FR-012 explicit coverage).
  §2 (L14–L30): PINNED first-failure-wins rule order — (1) block discovery
  (0 ⇒ ``MISSING_BLOCK``; ≥2 ⇒ ``MULTIPLE_BLOCKS``; exactly one but
  substantive content follows its closing fence ⇒ ``NON_TERMINAL_BLOCK``);
  (2) JSON parse ⇒ ``JSON_UNPARSEABLE``; (3) required top-level fields
  (``gate``/``blocking``/``findings``) ⇒ ``MISSING_FIELD:<name>``; (4) types
  (``gate`` str; ``blocking`` int with bool EXCLUDED; ``findings`` list) ⇒
  ``TYPE_MISMATCH:<path>``; (5) enums N3 LOCKED (``gate`` ∈ {PASS, FAIL};
  per-finding ``severity`` ∈ {CRITICAL, HIGH, MEDIUM, LOW}) ⇒
  ``UNKNOWN_ENUM:<field>=<value>`` with the value VERBATIM (the machine-
  readable drift family, FR-014); (6) per-finding required fields ⇒
  ``MISSING_FIELD:findings[<i>].<key>``; (7) blocking arithmetic — ``blocking``
  ≥ 0 AND == count of findings with ``confirmed == true`` AND severity ∈
  {CRITICAL, HIGH} (MEDIUM/LOW never block) ⇒
  ``BLOCKING_ARITHMETIC_MISMATCH``; (8) gate/blocking consistency either
  direction (``gate=PASS`` ⇔ ``blocking=0``; ``gate=FAIL`` ⇔
  ``blocking≥1``) ⇒ ``GATE_BLOCKING_CONTRADICTION``. A6 (L30): unknown EXTRA
  fields tolerated with non-blocking ``GATE_UNKNOWN_FIELD:<path>`` warnings;
  unknown ENUM values are NOT tolerated.
* §3 (L32–L70) + ``data-model.md`` §4: result shape with EXACTLY the keys
  ``{ok, valid, gate, blocking, findings, reason, reason_code, raw_fragment,
  warnings}``; findings VERBATIM for triage (US2-AS1/AS2); invalid results
  null the declared ``gate``/``blocking`` (never echoed as trusted — L68);
  ``findings`` on invalid results are triage-aid ONLY, included iff the JSON
  parsed and per-finding shape held, else ``[]`` (L60/L69); ``ok: true``
  ALWAYS for in-bound input — a malformed verdict is a RESULT, not a tool
  error (L70; clients branch on ``valid``).
* ``spec.md`` FR-013 (L113), FR-014 (L114), FR-015 (L115), SC-001 (L146),
  [ASSUMPTION A6] (L166).

PURITY (structural determinism, FR-014/US2-AS7): no clock, no randomness, no
I/O, no state — identical input ⇒ identical result, by construction. No
routing/advancement/halting/recording (FR-015, contract §6): the result
merely CARRIES what the orchestrator needs (US2-AS8). Bounds are IMPORTED
from ``contract.py`` (T005) — never re-invented; ``META_MAX_BYTES`` is
reused from ``mcp_skills.service`` via the contract's FR-012 discipline.

Documented out-of-corpus edge resolutions (deterministic, family-consistent
with the §4 catalog; the corpus does not exercise them):

* JSON parses to a non-object (root) ⇒ ``TYPE_MISMATCH:$`` (``$`` = the
  JSONPath root — the verdict document itself carries the wrong type).
* A ``findings`` element that is not an object ⇒ ``TYPE_MISMATCH:findings[<i>]``.
* An unterminated ``gate-json`` fence (opening without closing) yields no
  complete block ⇒ it is not discovered (MISSING_BLOCK when nothing else).
* ``MULTIPLE_BLOCKS`` embeds the FIRST block in ``raw_fragment`` (blocks
  exist, so ``null`` per §3 L63 would be wrong; first = deterministic).
* A per-finding ``severity`` that is not a string is structural
  (``TYPE_MISMATCH:findings[<i>].severity`` at rule 6), NOT drift — the
  UNKNOWN_ENUM family carries string enum values outside the contract set
  (FR-014's drift-vs-malformedness distinction).
* ``findings`` triage-aid inclusion on invalid results applies once rules
  5–6 have fully held (the consistency-rule failures 7/8 — contract §3
  L60/L69, pinned by the corpus); every structural/enum failure returns ``[]``.
"""
from __future__ import annotations

import json

from mcp_skills.service import ServiceError
from mcp_skills.workflow.contract import (
    CODE_VALIDATION_ERROR,
    GATE_FRAGMENT_MAX_BYTES,
    GATE_FRAGMENT_TRUNCATION_MARKER,
    GATE_REPORT_MAX_BYTES,
    WARNING_GATE_UNKNOWN_FIELD,
)

__all__ = ["parse_gate"]

# ============================================================================
# Contract constants (gate-verdict-contract.md §2 — N3 LOCKED enums)
# ============================================================================

#: Fenced-block info string — only ``gate-json`` fences are discovered (rule 1).
_FENCE_OPEN = "```gate-json"
_FENCE_CLOSE = "```"

#: Required top-level fields, in contract order (rule 3).
_TOP_REQUIRED = ("gate", "blocking", "findings")

#: Per-finding required fields, in contract order (rule 6).
_FINDING_REQUIRED = ("id", "severity", "confirmed", "target", "summary")

#: gate enum (rule 5; contract §2 L25).
_GATE_ENUM = ("PASS", "FAIL")

#: Severity enum — N3 LOCKED (contract §2 L25; data-model §4): the JSON-value
#: universe {CRITICAL, HIGH, MEDIUM, LOW}. Case/whitespace/invention drift is
#: the FR-014 drift family, never tolerated (A6 consequence, spec L166).
_SEVERITY_ENUM = frozenset({"CRITICAL", "HIGH", "MEDIUM", "LOW"})

#: Severities that BLOCK when confirmed (rule 7 — MEDIUM/LOW never block,
#: boxer step 6 verbatim).
_BLOCKING_SEVERITIES = frozenset({"CRITICAL", "HIGH"})


# ============================================================================
# Result construction (contract §3 exact key set — FR-015: classification
# ONLY, no routing/state affordance)
# ============================================================================

def _result(*, valid: bool, gate, blocking, findings, reason, reason_code,
            raw_fragment, warnings) -> dict:
    """The §3 result dict with EXACTLY the pinned key set. ``ok`` is ALWAYS
    True for in-bound input (a malformed verdict is a RESULT, L70)."""
    return {
        "ok": True,
        "valid": valid,
        "gate": gate,
        "blocking": blocking,
        "findings": findings,
        "reason": reason,
        "reason_code": reason_code,
        "raw_fragment": raw_fragment,
        "warnings": warnings,
    }


def _invalid(reason_code: str, reason: str, raw_fragment, warnings) -> dict:
    """FAIL-equivalent malformed verdict (contract §3 L52–L66; FR-014):
    declared ``gate``/``blocking`` are NEVER echoed as trusted (L68) — nulled;
    ``findings`` omitted here (triage-aid inclusion is decided at the call
    site per L60/L69); ``reason`` is human-readable, names the violation, and
    stays under ``META_MAX_BYTES`` (server-generated reasons, FR-012)."""
    return _result(valid=False, gate=None, blocking=None, findings=[],
                   reason=reason, reason_code=reason_code,
                   raw_fragment=raw_fragment, warnings=warnings)


# ============================================================================
# Rule 1 — block discovery (contract §2 L18–L21)
# ============================================================================

def _discover_blocks(text: str):
    """Locate every fenced code block whose info string is exactly
    ``gate-json``. Returns a list of ``(body_text, close_line_index)``.

    A block = an opening fence line + body lines + a closing fence line.
    An opening fence without a closing fence yields no complete block
    (documented out-of-corpus edge — see module docstring). The info string
    match is strict: `````json` fences are NOT verdict blocks (corpus family
    1 complement)."""
    lines = text.split("\n")
    blocks = []
    i = 0
    while i < len(lines):
        if lines[i].strip() == _FENCE_OPEN:
            j = i + 1
            body: list[str] = []
            closed = False
            while j < len(lines):
                if lines[j].strip() == _FENCE_CLOSE:
                    closed = True
                    break
                body.append(lines[j])
                j += 1
            if closed:
                blocks.append(("\n".join(body), j))
                # T24/F4: resume scanning AT the line after the closing
                # fence — ``continue`` skips the loop-tail increment, which
                # would otherwise skip exactly that line (an adjacent block
                # opening on it was never discovered: misclassified
                # NON_TERMINAL_BLOCK instead of MULTIPLE_BLOCKS).
                i = j + 1
                continue
            else:
                break  # unterminated fence — no complete block exists
        i += 1
    return blocks


def _fragment(text: str) -> str:
    """Truncate offending block text to the bounded fragment (contract §1
    L12): when the block exceeds ``GATE_FRAGMENT_MAX_BYTES`` utf-8 bytes,
    the body is cut so that body + explicit marker stay within the bound,
    and the marker is carried at the tail; untruncated text carries no
    marker (it signals truncation, not every fragment)."""
    data = text.encode("utf-8")
    if len(data) <= GATE_FRAGMENT_MAX_BYTES:
        return text
    marker = GATE_FRAGMENT_TRUNCATION_MARKER
    budget = max(0, GATE_FRAGMENT_MAX_BYTES - len(marker.encode("utf-8")))
    return data[:budget].decode("utf-8", errors="ignore") + marker


# ============================================================================
# A6 tolerance — unknown EXTRA fields (contract §2 L30; spec L166)
# ============================================================================

def _collect_warnings(doc) -> list:
    """Non-blocking ``GATE_UNKNOWN_FIELD:<path>`` warnings for unknown extra
    fields (top-level or per-finding), forward schema evolution (A6).
    Deterministic order: top-level keys in document order, then findings in
    index order (their extra keys in document order). Collected BEFORE the
    rule checks so they MAY coexist with an invalid verdict (§3 L64)."""
    warnings: list[str] = []
    known_top = set(_TOP_REQUIRED)
    for key in doc:
        if key not in known_top:
            warnings.append(
                f"{WARNING_GATE_UNKNOWN_FIELD}{key} — tolerated non-blocking (A6)")
    findings = doc.get("findings")
    if isinstance(findings, list):
        known_finding = set(_FINDING_REQUIRED)
        for i, finding in enumerate(findings):
            if isinstance(finding, dict):
                for key in finding:
                    if key not in known_finding:
                        warnings.append(
                            f"{WARNING_GATE_UNKNOWN_FIELD}findings[{i}].{key} "
                            f"— tolerated non-blocking (A6)")
    return warnings


# ============================================================================
# The parser (contract §2 rule order — FIRST-FAILURE-WINS, pinned)
# ============================================================================

def parse_gate(report: str) -> dict:
    """Parse a validator report's ``gate-json`` verdict block. PURE function:
    exactly one parameter, no clock/randomness/IO/state — determinism (FR-014,
    US2-AS7) is structural. Never routes/advances/halts/records (FR-015).

    Oversized input (``len(report.encode("utf-8")) > GATE_REPORT_MAX_BYTES``)
    is refused BEFORE parsing with ``ServiceError(WORKFLOW_VALIDATION_ERROR)``
    — a typed tool error, NOT a verdict (contract §1 L11; T015 maps it to the
    tool error envelope). Every in-bound input returns the §3 result dict;
    clients MUST branch on ``valid``, not ``ok``, for routing.
    """
    # --- input bound: refused before parsing (FR-013; contract §1 L11) --------
    n_bytes = len(report.encode("utf-8"))
    if n_bytes > GATE_REPORT_MAX_BYTES:
        raise ServiceError(
            CODE_VALIDATION_ERROR,
            f"gate report too large: {n_bytes} bytes > {GATE_REPORT_MAX_BYTES} "
            f"(GATE_REPORT_MAX_BYTES — FR-013) — refused before parsing; "
            f"input-size refusal is a tool error, not a verdict.")

    # --- rule 1: block discovery ---------------------------------------------
    blocks = _discover_blocks(report)
    if not blocks:
        # raw_fragment null when no block exists to embed (contract §3 L63).
        return _invalid(
            "MISSING_BLOCK",
            "No ```gate-json fenced block found in the report — the verdict "
            "block is missing; fail closed, never PASS (US2-AS3).",
            None, [])
    if len(blocks) > 1:
        # Structural ambiguity is never resolved leniently (contract §2 L20):
        # NO block is parsed; neither block's declared values may surface.
        return _invalid(
            "MULTIPLE_BLOCKS",
            f"Found {len(blocks)} ```gate-json blocks — the verdict block must "
            f"be unique; structural ambiguity is never resolved leniently "
            f"(fail closed).",
            _fragment(blocks[0][0]), [])

    body, close_index = blocks[0]
    # Exactly one block, but substantive (non-whitespace) content follows its
    # closing fence ⇒ not terminal (contract §2 L21; trailing whitespace aside).
    trailing = "\n".join(report.split("\n")[close_index + 1:])
    if trailing.strip() != "":
        return _invalid(
            "NON_TERMINAL_BLOCK",
            "The ```gate-json block is followed by substantive content — the "
            "block must be terminal in the report (trailing whitespace aside; "
            "US2-AS6).",
            _fragment(body), [])

    # --- rule 2: JSON parse ---------------------------------------------------
    try:
        doc = json.loads(body)
    except json.JSONDecodeError as exc:
        # findings == []: included IFF the JSON parsed (contract §3 L60).
        return _invalid(
            "JSON_UNPARSEABLE",
            f"The gate-json block body is not valid JSON: {exc}",
            _fragment(body), [])

    if not isinstance(doc, dict):
        # Documented out-of-corpus edge: the root itself carries the wrong
        # type (``$`` = JSONPath root — module docstring).
        return _invalid(
            "TYPE_MISMATCH:$",
            f"The gate-json document must be a JSON object, got "
            f"{type(doc).__name__}.",
            _fragment(body), [])

    warnings = _collect_warnings(doc)  # A6 — collected before the rule checks

    # --- rule 3: required top-level fields (contract §2 L23) ------------------
    for key in _TOP_REQUIRED:
        if key not in doc:
            return _invalid(
                f"MISSING_FIELD:{key}",
                f"Required top-level field {key!r} is missing from the "
                f"gate-json document.",
                _fragment(body), warnings)

    # --- rule 4: types — bool EXCLUDED for int (contract §2 L24) --------------
    gate = doc["gate"]
    if not isinstance(gate, str):
        return _invalid(
            "TYPE_MISMATCH:gate",
            f"gate must be a string, got {type(gate).__name__}.",
            _fragment(body), warnings)
    blocking = doc["blocking"]
    if isinstance(blocking, bool) or not isinstance(blocking, int):
        # Python bool is an int subclass — the exclusion is normative (rule 4).
        return _invalid(
            "TYPE_MISMATCH:blocking",
            f"blocking must be an int (bool excluded), got "
            f"{type(blocking).__name__}.",
            _fragment(body), warnings)
    findings = doc["findings"]
    if not isinstance(findings, list):
        return _invalid(
            "TYPE_MISMATCH:findings",
            f"findings must be a list, got {type(findings).__name__}.",
            _fragment(body), warnings)

    # --- rule 5: enums — N3 LOCKED, drift family (contract §2 L25; FR-014) ---
    # (a) the gate enum, then (b) per-finding severity in index order. A
    # missing/non-str severity is NOT drift here — it surfaces at rule 6
    # (no enum value to check); a STRING value outside the locked set is the
    # machine-readable DRIFT family, carried VERBATIM (case/whitespace/
    # invention alike; A6: unknown enum values are never tolerated).
    if gate not in _GATE_ENUM:
        return _invalid(
            f"UNKNOWN_ENUM:gate={gate}",
            f"gate value {gate!r} is outside the contract enum "
            f"{list(_GATE_ENUM)} — contract drift (fail closed until a "
            f"coordinated parser/contract update).",
            _fragment(body), warnings)
    for i, finding in enumerate(findings):
        severity = finding.get("severity") if isinstance(finding, dict) else None
        if isinstance(severity, str) and severity not in _SEVERITY_ENUM:
            return _invalid(
                f"UNKNOWN_ENUM:severity={severity}",
                f"findings[{i}].severity value {severity!r} is outside the "
                f"N3 LOCKED enum {sorted(_SEVERITY_ENUM)} — contract drift "
                f"(fail closed; unknown enum values are not tolerated).",
                _fragment(body), warnings)

    # --- rule 6: per-finding required fields (contract §2 L26) ----------------
    # Presence first (a missing severity is MISSING_FIELD, not UNKNOWN_ENUM —
    # there is no value to enum-check), then per-field types.
    for i, finding in enumerate(findings):
        path = f"findings[{i}]"
        if not isinstance(finding, dict):
            return _invalid(
                f"TYPE_MISMATCH:{path}",
                f"{path} must be a finding object, got "
                f"{type(finding).__name__}.",
                _fragment(body), warnings)
        for key in _FINDING_REQUIRED:
            if key not in finding:
                return _invalid(
                    f"MISSING_FIELD:{path}.{key}",
                    f"Finding {path} is missing required field {key!r}.",
                    _fragment(body), warnings)
        if not isinstance(finding["id"], str) or not finding["id"]:
            return _invalid(
                f"TYPE_MISMATCH:{path}.id",
                f"{path}.id must be a non-empty string, got "
                f"{finding['id']!r}.",
                _fragment(body), warnings)
        if not isinstance(finding["severity"], str):
            # Structural (not drift): the UNKNOWN_ENUM family carries string
            # enum values outside the contract set (module docstring).
            return _invalid(
                f"TYPE_MISMATCH:{path}.severity",
                f"{path}.severity must be a string, got "
                f"{type(finding['severity']).__name__}.",
                _fragment(body), warnings)
        if not isinstance(finding["confirmed"], bool):
            return _invalid(
                f"TYPE_MISMATCH:{path}.confirmed",
                f"{path}.confirmed must be a bool, got "
                f"{type(finding['confirmed']).__name__}.",
                _fragment(body), warnings)
        for key in ("target", "summary"):
            if not isinstance(finding[key], str):
                return _invalid(
                    f"TYPE_MISMATCH:{path}.{key}",
                    f"{path}.{key} must be a string, got "
                    f"{type(finding[key]).__name__}.",
                    _fragment(body), warnings)

    # --- rule 7: blocking arithmetic — counts ONLY confirmed ∧ CRITICAL/HIGH --
    # (contract §2 L27; MEDIUM/LOW never block, boxer step 6 verbatim).
    # Rule 7 precedes rule 8 (pinned order — determinism requires the order).
    derived = sum(
        1 for f in findings
        if f["confirmed"] is True and f["severity"] in _BLOCKING_SEVERITIES)
    if blocking < 0 or blocking != derived:
        # Triage aid (contract §3 L60/L69; US2-AS5): JSON parsed and
        # per-finding shape held ⇒ findings still returned structured.
        return _result(
            valid=False, gate=None, blocking=None, findings=findings,
            reason=(
                f"Declared blocking={blocking} does not match the derived "
                f"count {derived} of findings with confirmed == true AND "
                f"severity ∈ {{CRITICAL, HIGH}} (MEDIUM/LOW never block)."),
            reason_code="BLOCKING_ARITHMETIC_MISMATCH",
            raw_fragment=_fragment(body), warnings=warnings)

    # --- rule 8: gate/blocking consistency, either direction (contract L28) --
    # US2-AS4: PASS with blocking=2 ⇒ FAIL-equivalent; FAIL requires ≥1.
    # (blocking ≥ 0 is already enforced by rule 7, so blocking==0 ⇔ not ≥1.)
    if (gate == "PASS") != (blocking == 0):
        return _result(
            valid=False, gate=None, blocking=None, findings=findings,
            reason=(
                f"gate={gate} contradicts blocking={blocking}: gate=PASS "
                f"requires blocking=0, gate=FAIL requires blocking≥1 "
                f"(inconsistent either way)."),
            reason_code="GATE_BLOCKING_CONTRADICTION",
            raw_fragment=_fragment(body), warnings=warnings)

    # --- valid verdict: declared values echoed, findings VERBATIM (US2-AS1/2) -
    return _result(
        valid=True, gate=gate, blocking=blocking, findings=findings,
        reason=None, reason_code=None, raw_fragment=None, warnings=warnings)
