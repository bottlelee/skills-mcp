# Quickstart — Validation Guide for 004-mcp-workflow-tools

Runnable validation scenarios proving the feature works end-to-end. This is a run/verification guide: the contracts (`contracts/*.md`) and data model (`data-model.md`) carry the normative details; implementation steps live in `tasks.md` / the implement phase.

## Prerequisites

- Linux with **podman** (or docker-compatible builder) — the container gate is the only delivery verdict (Constitution I / FR-026).
- Repo checkout on branch `004-mcp-workflow-tools`. Host-side Python is optional (iteration only; `.venv/bin/python -m pytest -q tests` is fast iteration, NOT evidence).
- Optional manual scenarios: a scratch directory, `python3` with the MCP SDK client (or any MCP inspector) to drive tools by hand.

## 1. The delivery gate (SC-006 / FR-026 — sole verdict)

```bash
make test
# ≙ podman build --format docker -t mcp-skills . &&
#   podman run --rm --entrypoint python3 mcp-skills -m pytest -q tests
```

**Expected**: all-green inside the container — the pre-feature suite green (SC-005 zero regression; SOLE sanctioned exception: the T14-approved ADDITIVE guard-matrix extension in `tests/unit/test_tool_boundary_errors.py` — three new tool entries + `WorkflowService` stub extension per the test's own failure-message protocol; existing six-tool assertions byte-verbatim; weakening/removal/exclusion forbidden) PLUS the new layered coverage:

| Layer | New modules (tasks may rename; mapping is normative) | Proves |
|---|---|---|
| unit | `tests/unit/test_workflow_contract.py` — per-type payload validation matrix, enums (stage = the 14-value set, OQ-001/T15), unknown keys, 2 KB bounds, id format/allocation/overflow, first-dispatch `round` = 1 rule (T18) | FR-002/FR-003/FR-010/FR-012 |
| unit | `tests/unit/test_workflow_paths.py` — traversal / absolute escape / symlink escape / root-unset default | FR-009, US1-AS9 |
| unit | `tests/unit/test_gate_parser.py` — SC-001 corpus (≥10 malformed families + valid PASS/FAIL + tolerance + determinism + truncation + oversized refusal) | FR-013/FR-014, SC-001 |
| unit | `tests/unit/test_workflow_fold.py` — pure fold/aggregation over fixture lines (last-wins, default pending, degraded, unresolved, corrupt-line typed error across all three corrupt classes — parse-fail / type-check / contract-format violation (T22), sum consistency (participation rule — T16), top-N, `failure_rate` = 0.0 when `terminal_runs` = 0 — no division (T19)) | FR-016–FR-020 |
| integration | `tests/integration/test_workflow_ledger_lifecycle.py` — US1 AS1–10 via the service (assigned envelope, idempotent hit, divergence warning, byte-identical refusal, terminal immutability, skip refusal, blocked_by both ways, round discipline + cap + first-dispatch round=1 (T18), WORKFLOW_NOT_FOUND zero-creation — no dir/lock file (T17), caller envelope not authoritative, first-write creation, ledger_migrated one-time) | US1, FR-001/004/005/006/007/011 |
| integration | `tests/integration/test_workflow_concurrency.py` — thread races: both lines present & well-formed; same-key race ⇒ exactly one line; ids monotonic/unique | US1-AS8, FR-004 |
| integration | `tests/integration/test_workflow_corrupt_lines.py` — N2 matrix: fold-dependent refusals (state_transition / blocked_by / task-bound dispatch / second ledger_migrated — zero writes) vs identity-level proceeds + warning; corrupt classes = parse-fail / type-check-fail / contract-format violation incl. out-of-14-value stage and bad id regex (T22); metrics fail-closed | FR-020, A12, N2 |
| integration | `tests/integration/test_workflow_metrics.py` — SC-004 golden fixtures vs manual replay (100% agreement; includes the contract-legal degraded record with non-null `duration_s` — it participates in duration sums, contributes zero tokens, and is naturally absent from top-N (T16)); SC-008 unresolved completeness; read-only byte-identity after queries; degraded reported as backfilled-without-data | US3, SC-004/SC-008, FR-018/FR-019 |
| integration | `tests/integration/test_workflow_sc007.py` — full lifecycle via the tools only, zero direct ledger edits by the caller | SC-007 |
| e2e | `tests/e2e/test_workflow_tools.py` — real uvicorn over real ports, `/mcp` + `/sse`, real SDK client: all three tools + error envelopes over the wire + SC-007 lifecycle | FR-023, SC-006 |
| e2e | `tests/e2e/test_workflow_stdio.py` — `python -m mcp_skills stdio` subprocess + SDK stdio client: the three tools | FR-023 (third transport) |

All workflow tests run dual-backend parametrized (the `workflow` fixture reuses the `backend` fixture's env) ⇒ FR-024 parity is proven, not assumed.

## 2. SC-002 crash-resume replay walk (N1 domain)

The integration test drives this scenario; manual equivalent against a scratch root:

1. Set `MCP_SKILLS_WORKFLOW_ROOT=<scratch>`; build the service (or run the server stdio).
2. Sequence A (uninterrupted): register 50 steps — a mix of `run_dispatched` (several tasks), `session_bound`, `state_transition` (legal ones), `metrics_backfilled`, `commit_landed` — to completion. Snapshot the ledger.
3. Sequence B (crash-resume): fresh feature dir; register the same 50 steps but STOP after step k (simulate interruption); then replay the FULL sequence from step 0 through the same tools.
4. **Expected**: zero duplicate lines for any idempotency key (per-key line count = 1); replayed `state_transition` steps refuse with `WORKFLOW_STATE_CONFLICT` (zero writes); B's ledger ≡ A's ledger under the data-model §5 predicate (fold state identical; canonical identities identical modulo `event_id`/`at`; line counts equal).
5. Dedicated `recovery_scan` check (OUTSIDE the equivalence domain): replaying a sequence containing `recovery_scan` appends a fresh well-formed scan line (legitimately repeatable) and leaves keyed idempotency untouched.

## 3. Gate-parser fail-closed walk (SC-001)

Unit corpus is the primary evidence (table above). Manual spot-check equivalents (any MCP client, or python REPL against the service):

| Input | Expected |
|---|---|
| report ending in one well-formed `gate-json` (PASS, blocking 0) | `valid: true`, `gate: "PASS"`, findings verbatim |
| report ending in `gate=FAIL`, blocking ≥1, findings listed | `valid: true`, `gate: "FAIL"`, structured findings |
| no `gate-json` block | `valid: false`, `reason_code: MISSING_BLOCK` — never PASS |
| `gate=PASS` but `blocking=2` | `valid: false`, `reason_code: GATE_BLOCKING_CONTRADICTION` |
| `gate=FAIL`, `blocking=1`, zero confirmed CRITICAL/HIGH | `valid: false`, `reason_code: BLOCKING_ARITHMETIC_MISMATCH` |
| two blocks / block followed by prose | `valid: false`, `reason_code: MULTIPLE_BLOCKS` / `NON_TERMINAL_BLOCK` |
| `severity: "CRITICAL "` / `"critical"` / `"BLOCKER"` | `valid: false`, `reason_code: UNKNOWN_ENUM:severity=…` (drift family) |
| same malformed input parsed twice | identical `reason_code` + `reason` (determinism) |
| > 256 KB input | tool error `WORKFLOW_VALIDATION_ERROR` (not a verdict) |
| unknown extra field in an otherwise valid verdict | `valid: true` + `GATE_UNKNOWN_FIELD:` warning (A6 tolerance) |

## 4. Metrics fold & recovery-visibility walk (SC-004/SC-008)

1. Seed a golden fixture ledger covering all seven event types, degraded null+notes backfills (**including at least one degraded record carrying non-null `duration_s` — the participation-rule case that triggered the T16 contradiction: it participates in duration sums, contributes zero tokens, and is naturally absent from `top_consumers`**), and two runs lacking terminal events (fixture shipped with the tests; manual: write it via `workflow_record_event` only — SC-007 discipline).
2. `workflow_query_metrics(feature=…)` ⇒ **Expected**: per-run fold agrees 100% with an independent manual replay of the same file (status/session/ended_at/duration/tokens — last-wins, default pending; the per-run entry carries EVERY field of the data-model §7 table — T21); degraded run reported `backfill: "degraded"` with notes surfaced; both unresolved runs listed in `unresolved` with last known events; per-stage + feature-wide aggregates sum-consistent with the per-run fold (**sum-consistency = aggregates equal per-run fold values summed, nulls skipped, over the participation set (T16)**); `top_consumers` = top-3 by `token_sum_reported`; a stage (or feature) with zero terminal runs reports `failure_rate: 0.0` (no division — T19).
3. After the query: every file in the feature directory byte-identical (read-only guarantee — compare `sha256sum` before/after).
4. Seed a corrupt line — any of the three classes (T22): JSON parse failure, line-schema type-check failure, or envelope CONTRACT-FORMAT violation (bad `event_id`/`run_id` regex, out-of-enum `type`, `stage` outside the 14-value set) — ⇒ query fails closed with `WORKFLOW_LEDGER_CORRUPT` naming the line; then `workflow_record_event` with a `session_bound` for an existing run ⇒ proceeds with a `WORKFLOW_LEDGER_CORRUPT:` warning (N2 identity-level; honest caveat T20: a corrupt line with well-formed key fields can hide its key — fail-visible via the warning, residual until manual repair A12); a `state_transition` ⇒ refused `WORKFLOW_LEDGER_CORRUPT` (N2 fold-dependent), zero writes. Also verify the T17 refusal discipline: a non-dispatch registration against a NONEXISTENT feature ledger ⇒ `WORKFLOW_NOT_FOUND` with zero creation (no feature directory, no lock file left behind).

## 5. Containment walk (FR-009)

Against `MCP_SKILLS_WORKFLOW_ROOT=<root>`:

| Attempt | Expected |
|---|---|
| `feature=../../etc` (relative traversal) | `WORKFLOW_ROOT_ESCAPE`; nothing created |
| `feature=/tmp/outside` (absolute escape) | `WORKFLOW_ROOT_ESCAPE` |
| `feature=<root>/escape-symlink` where the symlink points outside root | `WORKFLOW_ROOT_ESCAPE` (canonical comparison) |
| `feature=specs/004-mcp-workflow-tools` (valid, inside) | normal operation |
| root env unset (server cwd = scratch repo root) | capabilities operate normally against cwd (A4 default) |

## 6. Full-lifecycle server-only walk (SC-007)

Drive ONE feature through a complete lifecycle using ONLY the three new tools (no direct file edits):

`workflow_record_event(run_dispatched)` → `session_bound` → `state_transition(pending→running)` → `metrics_backfilled` → `state_transition(running→verified)` → `commit_landed` → `workflow_query_metrics`.

**Expected**: every step returns `ok: true` with the assigned envelope (`event_id` monotonic `e0001…`, `at` UTC); the final metrics query shows the run `verified`/`resolved: true` with full token fields; `events.jsonl` contains exactly the expected lines, each with a server-assigned envelope (no caller `event_id`/`at` anywhere — US1-AS10); a duplicate `run_dispatched` registration at any point returns the existing record with `appended: false`.

## 7. Zero-regression check (SC-005)

```bash
make test   # every pre-feature test runs inside the same gate
```

**Expected**: every pre-feature test passes (all green inside the gate); existing tool/resource wire surface (names, envelope shapes, behaviors) unchanged — verified by the existing e2e suites (`test_streamable_http.py`, `test_sse.py`, `test_stdio.py`, `test_legacy_surface_e2e.py`) which assert the pre-feature surface and are NOT touched by this feature. **Sole sanctioned exception (T14 ruling, plan D-16)**: `tests/unit/test_tool_boundary_errors.py` receives an ADDITIVE guard-matrix extension — three new tool entries per the test's own failure-message protocol + `WorkflowService` stub extension (hermetic: side-effect-free constructor, tmp workflow root); existing six-tool entries and assertions byte-verbatim; weakening the set-equality assertion, removing/replacing the guard, or excluding the new tools from the enumeration is forbidden (implement-stage violation = halt-level gate-cheating, rule 10). The guard ends up STRONGER: the three new tools enter the same freeze.