# Data Model — 004-mcp-workflow-tools (Phase 1)

Entities extend the spec's Key Entities (spec.md §Key Entities — vocabulary authoritative; this file fixes plan-stage representations). The workflow domain is **file-based and independent of the skills-store backends** (FR-024/A3): every entity below lives as pure text (JSONL / directories) under the workflow root, and behaves identically under `local` and `sqlite` server configs by construction. Machine-matchable statements live in `contracts/`.

## 1. WorkflowEvent — the ledger line

`<workflow-root>/<feature-dir>/events.jsonl`, one JSON object per line, append-only (FR-008). Line schema (envelope + typed payload):

| Field | Type | Owner | Notes |
|---|---|---|---|
| `event_id` | `e` + 4 digits (`e0001`–`e9999`) | **server** (FR-003) | allocated at append time inside the serialization boundary; caller values never accepted (US1-AS10) |
| `at` | UTC ISO-8601, `%Y-%m-%dT%H:%M:%SZ` | **server** (FR-003) | assigned at append time |
| `run_id` | `r` + 3 digits (`r001`–`r999`) | caller (auto-allocated for `run_dispatched` when omitted — FR-010) | format-validated `^r\d{3}$` |
| `stage` | enum (14 values — A13's 11 + OQ-001 adopted extension; T15) | caller | `specify \| boxer-check-specify \| clarify \| plan \| boxer-check-plan \| tasks \| boxer-check-tasks \| implement \| boxer-accept \| triage \| summary` + `precheck \| metrics \| retro` — OQ-001 resolution adopted ("期間按新值先行使用"); the ledger-skill contract text update is a post-delivery two-phase follow-up (Principle II, user consent — see plan §Observations). A13's normative content (validation follows the ledger contract's set; other names are contract changes) unchanged |
| `type` | enum (7 values) | caller | see §1.1 |
| `payload` | per-type object | caller | validated strictly (R10): required keys, types, enums, unknown keys refused |

Overflow policy: allocation past `e9999` / `r999` ⇒ `WORKFLOW_ID_EXHAUSTED`, fail-closed (FR-003/FR-010).

### 1.1 Per-type payload contracts (from `speckit-hyperdrive-ledger` v3)

| type | payload keys (required unless `?`) | idempotency key (FR-004) | registration-side enforcement |
|---|---|---|---|
| `run_dispatched` | `skill` (str), `task_id` (str \| null), `round` (int ≥1), `anchor` (`{artifacts: list[str], summary: str}`), `constitution_hash` (non-empty str), `skill_version` (str), `agent` (str), `model` (str), `blocked_by?` (list[str]) | `run_id` | FR-006 dependency gate (blocked_by ⇒ every task has a `verified` run); FR-007 round discipline (task_id non-null ⇒ round = max(existing)+1, ≤ attempt cap 3); FR-011 ledger creation (only this type creates the file) |
| `session_bound` | `session_id` (str), `named` (bool), `title` (str) | `run_id` | run must exist |
| `state_transition` | `from` (state enum), `to` (state enum), `trigger` (non-empty str — NO value enum, FR-002 note), `evidence?` (str) | — (unkeyed) | FR-005 state machine (§3); caller `from` must equal derived state else refusal |
| `metrics_backfilled` | `session_id` (str), `ended_at` (str), `duration_s` (number ≥0 \| null), `tokens` (`{input,output,reasoning,cache_read}` each int ≥0, \| null), `notes` (str) | (`run_id`, `session_id`) | run must exist; no prior session_bound required (degraded path — edge case); `null` tokens + notes = valid degraded record (A8) |
| `commit_landed` | `sha` \| `anchor` (at least one, non-empty str — R10/[ASSUMPTION P10]), `integrate?` (`{branch: str, integrated: bool}`) | (`run_id`, `stage`) | run must exist |
| `recovery_scan` | `findings` (list[str]) | — (unkeyed, legitimately repeatable) | none beyond shape |
| `ledger_migrated` | `source` (non-empty str), `rows` (int ≥0) | — (one-time) | FR-011: refused when the ledger already contains a `ledger_migrated` |

Free-text fields (`anchor.summary`, `notes`, `title`, `evidence`, `sha`/`anchor`, `session_id`, `skill`, `agent`, `model`, `task_id`, `constitution_hash`) are bounded at `META_MAX_BYTES` = 2 KB (FR-012, reused constant — R10).

### 1.2 Registration response (success envelope)

```json
{
  "ok": true,
  "appended": true,
  "event_id": "e0006",
  "at": "2026-12-31T10:20:00Z",
  "run_id": "r007",
  "stage": "plan",
  "type": "state_transition",
  "ledger": "specs/004-mcp-workflow-tools",
  "duplicate": null,
  "warnings": []
}
```

Idempotent hit ⇒ `appended: false`, envelope fields = the EXISTING record's, `duplicate` = `{key, existing_event_id, divergent_fields}` (empty list ⇒ identical payload). Divergent payload on hit ⇒ still `appended: false`, existing record returned, `duplicate.divergent_fields` non-empty + `WORKFLOW_DUPLICATE_DIVERGENT:` warning (FR-004). Corrupt-past warning ⇒ `WORKFLOW_LEDGER_CORRUPT:` warning entry (R6).

## 2. Run state machine (FR-005; hyperdrive rule 4)

States: `pending`, `running`, `verified`, `failed`, `cancelled`. Derived state = ledger fold (§6): last `state_transition.to` per run, defaulting to `pending` when only a `run_dispatched` exists.

```
            ┌─────────┐  session-bound / gate / batch-verifier / …
            │ pending │
            └─┬─┬─┬───┘
   pending→running │ │ │  pending→failed / pending→cancelled
      ┌───────┘ │ └────────────────────────┐
      ▼         ▼                          ▼
  ┌─────────┐  │                      (terminal, immutable)
  │ running │──┤ running→verified
  └─┬─┬─┬───┘  └─ running→failed / running→cancelled
    ▼ ▼ ▼
 verified failed cancelled   ← TERMINAL: every transition out is refused
                                (typed WORKFLOW_STATE_CONFLICT, zero writes)
```

The six legal transitions are exhaustive: pending→running, pending→failed, pending→cancelled, running→verified, running→failed, running→cancelled. Any other pair (including pending→verified skip, US1-AS5) ⇒ refusal. Rework/re-dispatch NEVER mutates a terminal run — it opens a new run (new `run_id`, round+1, FR-007). Caller-supplied `from` disagreeing with derived state ⇒ refusal (FR-005 fail-closed: stale-caller/corrupted-replay signal).

## 3. Dependency and attempt discipline (FR-006/FR-007)

- **Dependency gate**: `run_dispatched.blocked_by` = list of task_ids; every listed task MUST have a run whose FOLDED status is `verified` (a task with no runs at all is NOT verified — edge case). Unmet ⇒ `WORKFLOW_DEP_UNMET` naming each unmet task, zero writes. Fold-dependent ⇒ fail-closed under corrupt lines (R6).
- **Attempt discipline** (task_id non-null only): a new run for an existing task MUST carry `round` = max(existing rounds for that task) + 1; **a task with NO existing rounds ⇒ `round` MUST = 1** (the `max(∅) := 0` convention — T18: any other first-round value is refused as round≠max+1); `round` > attempt cap (3 — constant, A10, not a knob) ⇒ refusal. `WORKFLOW_ROUND_VIOLATION`, zero writes; the message distinguishes round≠max+1 (including the first-dispatch case) from cap-exceeded. Fold-dependent ⇒ fail-closed under corrupt lines (R6).

## 4. GateVerdict (FR-013/FR-014/FR-015; boxer step 6)

Parser result shape (tool success envelope; `ok: true` ALWAYS for in-bound input — a malformed verdict is a RESULT, not a tool error):

```json
{
  "ok": true,
  "valid": true,
  "gate": "PASS",
  "blocking": 0,
  "findings": [ {"id": "F1", "severity": "MEDIUM", "confirmed": true, "target": "src/x.py::f", "summary": "…"} ],
  "reason": null,
  "reason_code": null,
  "raw_fragment": null,
  "warnings": []
}
```

Invalid (FAIL-equivalent): `valid: false`, `gate`/`blocking` = null (declared values are NOT trusted), `findings` = structured findings IF the JSON parsed (triage-usable) else `[]`, `reason_code` + human `reason` populated, `raw_fragment` = offending block text truncated to 512 B + `…[gate-json fragment truncated]` marker (null when no block exists to embed — `MISSING_BLOCK`).

- **Severity enum (N3 LOCKED)**: `{CRITICAL, HIGH, MEDIUM, LOW}` — unknown value ⇒ `UNKNOWN_ENUM:severity=<v>` (drift family, FR-014).
- **blocking arithmetic**: `blocking` (int ≥ 0, bool excluded) MUST equal count of findings with `confirmed == true` AND severity ∈ {CRITICAL, HIGH}; mismatch ⇒ `BLOCKING_ARITHMETIC_MISMATCH`.
- **Consistency**: `gate=PASS` ⇔ `blocking=0`; `gate=FAIL` ⇔ `blocking≥1`; either violation ⇒ `GATE_BLOCKING_CONTRADICTION`.
- **Reason-code catalog** (first-failure-wins, pinned order structural → type → enum → consistency; determinism is structural — pure function): `MISSING_BLOCK`, `MULTIPLE_BLOCKS`, `NON_TERMINAL_BLOCK`, `JSON_UNPARSEABLE`, `MISSING_FIELD:<path>`, `TYPE_MISMATCH:<path>`, `UNKNOWN_ENUM:<field>=<value>`, `GATE_BLOCKING_CONTRADICTION`, `BLOCKING_ARITHMETIC_MISMATCH`.
- **Tolerated (A6)**: unknown EXTRA fields ⇒ `GATE_UNKNOWN_FIELD:<path>` warning, verdict still valid; unknown ENUM values remain fail-closed.
- **Never routes (FR-015)**: no advancement, halting, recording, or open-question writing — the result merely carries what the orchestrator needs (US2-AS8).

## 5. SC-002 equivalence domain (N1 LOCKED)

The crash-resume equivalence predicate (data-model's normative statement; consumed by the SC-002 test design and `contracts/ledger-contract.md` §replay):

- **Sequence domain**: keyed types (`run_dispatched`, `session_bound`, `metrics_backfilled`, `commit_landed`) + `state_transition` ONLY. `recovery_scan` / `ledger_migrated` are excluded from the equivalence sequence (they have dedicated repeatability/one-time tests — R5).
- **Predicate** — replayed ledger ≡ uninterrupted ledger iff ALL of:
  1. per-run fold state identical (status, session, ended_at, duration_s, tokens);
  2. canonical-identity multiset identical: keyed records by (idempotency key + type-specific payload); `state_transition` records by (run_id, stage, from, to); **modulo** server-owned envelope fields `event_id`/`at` (FR-003 — wall-clock `at` necessarily differs);
  3. zero duplicate keyed lines (line count per idempotency key = 1);
  4. total line count equal (keyed replays append nothing — idempotency hit; replayed `state_transition` refuses — state already moved).
- **Response-level behavior differs by type by design** (not part of the predicate): keyed repeat ⇒ duplicate-hit response; `state_transition` repeat ⇒ typed refusal. Both append nothing.

## 6. Corrupt-line model and registration classification (N2 LOCKED; FR-020/A12)

A line is **corrupt** iff ANY of: (1) JSON parse fails; (2) the line-schema type check fails (non-object / missing envelope keys / wrong-typed envelope); or (3) the line violates the envelope CONTRACT FORMAT (T22 — closes the classification vacuum): `event_id` fails `^e\d{4}$`, `run_id` fails `^r\d{3}$`, `type` is outside the 7-value set, or `stage` is outside the **14-value set** (the T15 set — A13's 11 + OQ-001's `precheck`/`metrics`/`retro`; the enumeration check MUST use 14 values, else this feature's own ledger would self-corrupt). Contract-format violations are treated AS corrupt lines: the N2 classification table below applies unchanged (fold-dependent fail-closed / identity-level proceed+warning). **"Well-formed" throughout = passes all three checks.** Fold/query over any corrupt line ⇒ `WORKFLOW_LEDGER_CORRUPT` naming the line number + byte offset + truncated excerpt, fail closed (US3-AS6). Registration under a corrupt ledger — classification per R6:

| Registration check | Class | Behavior under corrupt line |
|---|---|---|
| FR-005 state machine (state_transition) | fold-dependent | REFUSE `WORKFLOW_LEDGER_CORRUPT`, zero writes |
| FR-006 dependency gate (blocked_by) | fold-dependent | REFUSE, zero writes |
| FR-007 round/attempt (task_id non-null) | fold-dependent | REFUSE, zero writes |
| FR-011 ledger_migrated one-time | fold-dependent | REFUSE, zero writes |
| Idempotency lookup | identity-level | PROCEED over well-formed lines — honest caveat (T20): a corrupt line whose OWN key fields are well-formed HIDES its key, so under a corrupt ledger an idempotent registration CAN append a second line with the same effective key; consequence fail-visible (every PROCEED carries the `WORKFLOW_LEDGER_CORRUPT:` warning naming the line), residual risk until manual repair (A12); the PROCEED verdict itself is unchanged |
| FR-003 event_id derivation | identity-level | PROCEED (highest well-formed id + 1) |
| FR-010 run_id allocation | identity-level | PROCEED |
| Run-existence (non-dispatch types) | identity-level | PROCEED over well-formed lines; absent ⇒ honest `WORKFLOW_NOT_FOUND` |
| FR-011 ledger-file existence | identity-level | PROCEED (direct stat) |

Every PROCEED carries a `WORKFLOW_LEDGER_CORRUPT:` warning naming the line. Residual risk under a corrupt ledger (stated, T20): identity-level derivations consult ONLY the well-formed set — an idempotent registration can duplicate a hidden key, and id derivation can reallocate an id carried exclusively by a corrupt line (its id was never authoritative); both consequences are fail-visible (warning on every PROCEED) and bounded by manual repair (A12). Net effect: appends that proceed under a corrupt ledger = `session_bound`/`metrics_backfilled`/`commit_landed` (existing run), `run_dispatched` with null `task_id`, `recovery_scan`. Repair of corrupt lines = manual/orchestrator decision (A12); refusal messages name the repair path.

## 7. Run folded view and aggregates (FR-016–FR-020)

Per-run folded record (read-only query result; sources per the ledger contract's fold definition):

| Field | Source | Default / degraded handling |
|---|---|---|
| `run_id`, `stage`, `task_id`, `round`, `agent`, `model`, `skill`, `constitution_hash`, `skill_version`, `anchor`, `blocked_by` | `run_dispatched` payload / envelope | — |
| `status` | last `state_transition.to` | `pending` when only a dispatch exists |
| `resolved` | status ∈ terminal set | false ⇒ listed under `unresolved` with last known event (SC-008) |
| `session_id` | `session_bound` | null (degraded backfill without bind is legitimate — edge case) |
| `ended_at`, `duration_s`, `tokens` | last `metrics_backfilled` (last wins) | `backfill`: `full` \| `degraded` (null tokens + notes — surfaced, never missing/zero — FR-019) \| `missing` (no backfill event) |
| `notes` | last `metrics_backfilled` (last wins) | null unless the last backfill is degraded; degraded notes surface HERE and in `degraded_backfills` (same value — T21: the §2.2 example ≡ this table) |
| `last_event` | {event_id, type, at} of the run's last line | recovery-scan aid |

Aggregates (per stage AND feature-wide): `runs` count, `by_state` counts, `failure_rate` (failed / terminal-state runs — denominator reported alongside; **`terminal_runs` = 0 ⇒ `failure_rate` = 0.0**, denominator 0 reported alongside, NO division performed — T19: an early workflow legitimately has zero terminal runs; this normal state must never route to INTERNAL_ERROR), `tokens` sums per field (input/output/reasoning/cache_read — pass-through, no conversion — FR-019), `duration_s` sum, `top_consumers` (top-N, default 3, bound 1..100; ranking metric `token_sum_reported` = sum of the four reported fields, explicitly labeled — R7).

**Sum participation rule (T16 — pinned; resolves the degraded-vs-sum-consistency contradiction for the contract-legal degraded class, non-null `duration_s` + null `tokens` + non-empty `notes`)**: (a) token sums take EVERY non-null value of each field — a degraded run carries no token data, so its token contribution is zero as an AUTOMATIC consequence, not an exclusion rule; (b) the `duration_s` sum includes EVERY non-null `duration_s`, INCLUDING degraded runs (reported real data — excluding it would break sum-consistency); (c) the top-N ranking metric (`token_sum_reported`) requires all four token fields present ⇒ degraded runs are NATURALLY absent from the ranking, stated in the response. **Sum-consistency** is defined over the participation set: aggregates = per-run fold values summed, NULLS SKIPPED (SC-004/US3-AS4; the golden fixtures cover the record class that triggered the contradiction).

Rule (c) carrier (R2-F3 — one-line pin): a degraded run's absence from `top_consumers` is **evidenced by the `degraded_backfills` entries + the labeled `token_sum_reported` metric; NO additional field** is added to the result shape to express it — the `workflow_query_metrics` result carries exactly the keys of surface-contracts §2.2 + the §7 tables (per-run entry carries EVERY §7 field incl. `notes` — T21); no extra field (no `degraded`, no ranking-absence marker, nothing beyond the two tables).

Read-only guarantee (FR-018): no query path creates, modifies, or deletes any file — verified byte-identically after queries (US3-AS5).

## 8. Workflow root and containment (FR-009)

- Effective root: `MCP_SKILLS_WORKFLOW_ROOT` env, default = server-process cwd at config load (A4/[ASSUMPTION P2]); canonicalized (symlinks resolved) once at config load; frozen in `Config`.
- Ledger path resolution: caller-supplied `feature` (relative to root, or absolute) → `realpath` (non-strict: resolves symlinked existing prefixes) → containment check `resolved.is_relative_to(canonical_root)`; failure ⇒ `WORKFLOW_ROOT_ESCAPE`, no file created/modified (US1-AS9: traversal, absolute escape, symlink escape).
- Ledger file creation: only `run_dispatched` (FR-011); feature directories are created under the canonical root as needed — at append time INSIDE the serialization boundary; every refusal path creates NOTHING (non-dispatch types are stat-refused pre-lock — ledger-contract §7 step 0, T17); append temp files are created in the same directory as the target (A15 — same filesystem, inside root, atomic rename).
- Dispatch-residue clarification (R2-F1): "every refusal path creates NOTHING" above holds for NON-`run_dispatched` types (pre-lock stat — ledger-contract §7 step 0, T17) — on the `run_dispatched` path the feature directory + `.workflow-events.lock` may be created (pre-lock/lock acquisition) BEFORE an in-boundary fold-dependent check (dep gate / round discipline / id exhaustion / state conflict) refuses; that residue (directory + lock file, no `events.jsonl` line) is **expected operational state — the directory is idempotently reused by any later registration**, and NO rollback/cleanup (unlink/rmdir/compensation) is ever performed or permitted on refusal paths.
- Operational artifacts added inside the feature directory: `events.jsonl` (ledger) + `.workflow-events.lock` (lock file — [ASSUMPTION P8]); nothing else is ever written by the workflow tools.