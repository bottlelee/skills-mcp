# Contract — Gate Verdict Parser (`workflow_parse_gate`)

Normative machine-matchable contract for the canonical gate-verdict parser. Implements the fail-closed structural rule set of `speckit-boxer` step 6 + `speckit-hyperdrive` v20 rule 6 as ONE server-side parser (removes parser drift; FR-013–FR-015). The parser is a PURE FUNCTION: no clock, no randomness, no I/O, no state — determinism (FR-014, US2-AS7) is structural. It NEVER routes, advances, halts, or records (FR-015, Principle IV); residual semantic verdict-vs-body contradiction detection stays with the orchestrator (A7).

## 1. Tool signature and bounds

| Param | Type | Required | Notes |
|---|---|---|---|
| `report` | str | yes | Full validator report text. |

- **Input bound**: `GATE_REPORT_MAX_BYTES = 256 * 1024` (256 KB). Input exceeding it ⇒ tool error envelope `WORKFLOW_VALIDATION_ERROR` (typed error, NOT a verdict) — refused before parsing (FR-013). Rationale: 5× the product's 50 KB body-reject gate; no legitimate boxer report approaches it.
- **Fragment truncation**: `raw_fragment` embedded in results is truncated to `GATE_FRAGMENT_MAX_BYTES = 512` bytes (utf-8) carrying the explicit marker `…[gate-json fragment truncated]`; the full reason string stays under `META_MAX_BYTES` = 2 KB (FR-012 explicit coverage of server-generated reasons).

## 2. Structural rules (fail-closed set — complete per FR-013)

Evaluation order is pinned (first failure wins; identical input ⇒ identical reason — determinism):

1. **Block discovery**: locate every fenced code block whose info string is `gate-json`.
   - 0 blocks ⇒ `MISSING_BLOCK`.
   - ≥2 blocks ⇒ `MULTIPLE_BLOCKS` (no block is parsed — structural ambiguity is never resolved leniently).
   - Exactly one, but substantive (non-whitespace) content follows its closing fence ⇒ `NON_TERMINAL_BLOCK` (contract: block must be terminal; trailing whitespace aside).
2. **JSON parse** of the block body ⇒ failure: `JSON_UNPARSEABLE`.
3. **Required top-level fields**: `gate`, `blocking`, `findings` ⇒ missing: `MISSING_FIELD:<name>`.
4. **Types**: `gate` str; `blocking` int (bool EXCLUDED — `isinstance(x, bool)` rejected); `findings` list ⇒ violation: `TYPE_MISMATCH:<path>`.
5. **Enums**: `gate` ∈ {`PASS`, `FAIL`}; per-finding `severity` ∈ {`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`} (N3 LOCKED — boxer step 6 names MEDIUM/LOW in the JSON-universe prose; step 4's three-severity header governs the human report format, not the JSON value domain; r003/r007 empirical verdicts use this universe) ⇒ violation: `UNKNOWN_ENUM:<field>=<value>` — the machine-readable DRIFT family (FR-014: distinguishes contract drift from structural malformedness; A6: enum evolution stays fail-closed until a coordinated parser/contract update).
6. **Per-finding required fields**: each finding object MUST carry `id` (non-empty str), `severity` (str, enum-checked above), `confirmed` (bool — `TYPE_MISMATCH` otherwise), `target` (str), `summary` (str) ⇒ missing: `MISSING_FIELD:findings[<i>].<key>`.
7. **Blocking arithmetic**: `blocking` ≥ 0 AND `blocking` == count of findings with `confirmed == true` AND severity ∈ {CRITICAL, HIGH} ⇒ violation: `BLOCKING_ARITHMETIC_MISMATCH` (MEDIUM/LOW never block — boxer step 6 verbatim).
8. **Gate/blocking consistency**: `gate=PASS` ⇔ `blocking=0`; `gate=FAIL` ⇔ `blocking≥1` ⇒ violation either way: `GATE_BLOCKING_CONTRADICTION` (US2-AS4: PASS with blocking=2 ⇒ FAIL-equivalent).

**Tolerated (A6)**: unknown EXTRA fields (top-level or per-finding) do NOT invalidate the verdict; each yields a non-blocking `warnings` entry starting `GATE_UNKNOWN_FIELD:<path>` (forward schema evolution). Required fields and all checks above still enforced. Unknown ENUM values are NOT tolerated (rule 5).

## 3. Result shape

Valid verdict:

```json
{
  "ok": true,
  "valid": true,
  "gate": "PASS",
  "blocking": 0,
  "findings": [ {"id": "F1", "severity": "MEDIUM", "confirmed": true, "target": "src/store.py::apply", "summary": "…"} ],
  "reason": null,
  "reason_code": null,
  "raw_fragment": null,
  "warnings": ["GATE_UNKNOWN_FIELD:<path> — tolerated non-blocking (A6)"]
}
```

- `findings` are returned VERBATIM (as produced by the validator) for triage consumption (US2-AS1/AS2).

Invalid (FAIL-equivalent — never PASS, FR-014):

```json
{
  "ok": true,
  "valid": false,
  "gate": null,
  "blocking": null,
  "findings": [ … structured findings IF the JSON parsed and per-finding shape held, else [] … ],
  "reason": "human-readable reason naming the violation",
  "reason_code": "BLOCKING_ARITHMETIC_MISMATCH",
  "raw_fragment": "… offending block text, ≤512 B + truncation marker (null when no block exists to embed)",
  "warnings": [ … GATE_UNKNOWN_FIELD entries MAY coexist … ]
}
```

- Declared `gate`/`blocking` values are NEVER echoed as trusted on invalid results (they are the suspect).
- `findings` inclusion on invalid results is triage-aid only (US2-AS5 corpus: FAIL block, blocking=1, zero confirmed CRITICAL/HIGH ⇒ arithmetic mismatch, findings still structured).
- `ok: true` ALWAYS for in-bound input: a malformed verdict is a successful parse with a FAIL-equivalent RESULT — the tool's error channel (`isError`) is reserved for input-size refusal and internal faults. Clients MUST branch on `valid`, not `ok`, for routing (policy: the orchestrator routes; the server only classifies).

## 4. Reason-code catalog (machine-readable, stable strings)

| Code | Family | Meaning |
|---|---|---|
| `MISSING_BLOCK` | structural | no `gate-json` block in the report (US2-AS3) |
| `MULTIPLE_BLOCKS` | structural | more than one block |
| `NON_TERMINAL_BLOCK` | structural | block followed by substantive content (US2-AS6) |
| `JSON_UNPARSEABLE` | structural | block body is not valid JSON |
| `MISSING_FIELD:<path>` | structural | required field absent (top-level or per-finding) |
| `TYPE_MISMATCH:<path>` | structural | wrong type (incl. bool-as-int) |
| `UNKNOWN_ENUM:<field>=<value>` | **contract drift** | enum value outside the contract set (FR-014 drift family — orchestrator can tell drift from genuine violation) |
| `GATE_BLOCKING_CONTRADICTION` | consistency | gate/blocking inconsistency, either direction |
| `BLOCKING_ARITHMETIC_MISMATCH` | consistency | declared `blocking` ≠ derived count of confirmed CRITICAL/HIGH |

## 5. SC-001 corpus obligation

The malformed-verdict test corpus covers at least 10 distinct families (SC-001 enumeration: missing block; multiple blocks; non-terminal block; unparseable JSON; missing required field; invalid severity enum; gate/blocking contradiction BOTH directions; blocking arithmetic mismatch; empty findings with nonzero blocking) plus: valid PASS, valid FAIL, unknown-extra-field tolerance, oversized input refusal, determinism (double-parse equality), fragment truncation marker. Zero inputs classify as PASS; every malformed input carries a machine-readable reason.

## 6. Independence guarantees

- No file access, no ledger access, no skills-store access — the parser consumes only the input string (independent testability per US2; pure function).
- No open-questions recording, no state mutation of any kind (US2-AS8: the response merely CARRIES what is needed for the orchestrator to record a `gate-malformed` OQ — `reason_code` + `reason` + `raw_fragment`).
- Available over all three transports identically (FR-023); no backend dependence (FR-024).