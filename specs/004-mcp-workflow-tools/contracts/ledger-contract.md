# Contract — Workflow Event Ledger (`workflow_record_event`)

Normative machine-matchable contract for the ledger-registration tool. Implements the `speckit-hyperdrive-ledger` v3 format contract + `speckit-hyperdrive` v20 rules 4/5/7/14/15 as SERVER MECHANISM (policy — when to record, how to route — stays in the skill layer, Principle IV). Spec anchors: FR-001…FR-012, FR-020, FR-021, FR-024.

## 1. Tool signature

| Param | Type | Required | Notes |
|---|---|---|---|
| `feature` | str | yes | Feature directory containing `events.jsonl`, relative to the workflow root (or absolute inside it). Containment enforced (§6). |
| `run_id` | str \| null | yes for all types EXCEPT `run_dispatched` (optional there) | Format `^r\d{3}$`. `run_dispatched` + omitted ⇒ auto-allocation (§4). Any other type + omitted ⇒ `WORKFLOW_VALIDATION_ERROR`. |
| `stage` | str | yes | Stage enum (§2). |
| `type` | str | yes | One of the seven contract types (§2). |
| `payload` | dict | yes | Per-type payload (§3). Strict validation: unknown keys refused. |

The wire contract has NO channel for `event_id` / `at` — envelope identity is server-owned (FR-003, US1-AS10). Extra kwargs at the MCP boundary are dropped by the existing FastMCP kwargs filter; the stored line always carries the server-assigned envelope.

## 2. Enums

- **type** (7): `run_dispatched`, `session_bound`, `state_transition`, `metrics_backfilled`, `commit_landed`, `recovery_scan`, `ledger_migrated`.
- **state** (5): `pending`, `running`, `verified`, `failed`, `cancelled`. Terminal: `verified`, `failed`, `cancelled` — immutable.
- **stage** (14 — A13's 11 + the OQ-001 adopted extension; T15): `specify`, `boxer-check-specify`, `clarify`, `plan`, `boxer-check-plan`, `tasks`, `boxer-check-tasks`, `implement`, `boxer-accept`, `triage`, `summary`, `precheck`, `metrics`, `retro`. The three additions CONSUME OQ-001's already-adopted resolution ("期間按新值先行使用") — not a new scope decision; A13's normative content (validation follows the ledger contract's set; other names are contract changes) is unchanged. Updating the ledger-skill contract text itself is a post-delivery follow-up via the Principle II two-phase propose→apply flow (user consent; OQ-001 `prompt_fix_candidate`) — tracked in plan §Observations. The corrupt-line format check (data-model §6, T22) uses THIS 14-value set.
- **Legal transitions** (6, exhaustive): pending→running, pending→failed, pending→cancelled, running→verified, running→failed, running→cancelled.

Any value outside an enum ⇒ `WORKFLOW_VALIDATION_ERROR` naming the field and value.

## 3. Per-type payload rules

Required keys, types, and bounds per data-model.md §1.1 (authoritative table). Additional normative points:

1. `trigger` (state_transition): required, non-empty string. NO value enumeration exists in ledger contract v3 and the server MUST NOT invent one (FR-002 note); trigger legality is carried semantically by the state-machine check.
2. `task_id` (run_dispatched): key required; value str or null (null = stage-level run, per the contract's own example). Round discipline applies only when non-null.
3. `metrics_backfilled.tokens`: object with exactly the four OTel GenAI semconv fields `input`, `output`, `reasoning`, `cache_read`, each int ≥ 0 — or the whole `tokens` value null (degraded). `null` tokens + non-empty `notes` = valid degraded record (A8): counts as covered for the idempotency key; no superseding retry accepted for the same (run_id, session_id). Values pass through without conversion (FR-019).
4. `metrics_backfilled` registration does NOT require a prior `session_bound` (degraded path — edge case).
5. `commit_landed`: at least one of `sha` / `anchor` required (non-empty str); `integrate` optional object (`branch` str + `integrated` bool when present).
6. `blocked_by` (run_dispatched): optional list[str]. Every listed task_id must have a run whose folded status is `verified` at registration time (FR-006); a task with no runs at all is NOT verified.
7. All free-text string fields bounded at `META_MAX_BYTES` = 2 KB (utf-8 length) — oversized ⇒ `WORKFLOW_VALIDATION_ERROR` naming the field (FR-012). List-element bound (T24/F3): every element of the caller-controlled `list[str]` fields (`recovery_scan.findings`, `run_dispatched.blocked_by`, `run_dispatched.anchor.artifacts`) is subject to the same 2 KB-per-element bound (same rule; the refusal names the element index, content not echoed), and refusal messages echo caller-controlled values truncated (≤200 chars, explicit marker).

## 4. ID allocation (FR-003 / FR-010)

- `event_id`: `e` + 4 digits. Allocated at append time INSIDE the serialization boundary (§7): next id = one past the highest well-formed contract-format id present in the ledger (restart-safe; derived from the authoritative ledger, never a process-local counter). Next id would exceed `e9999` ⇒ `WORKFLOW_ID_EXHAUSTED` (fail closed; no wrapping, no format extension).
- `run_id`: `r` + 3 digits. Auto-allocated ONLY for `run_dispatched` when omitted: next unused id after the highest present (scan-derived). Next would exceed `r999` ⇒ `WORKFLOW_ID_EXHAUSTED`. Explicit `run_id` honored (format-validated) subject to idempotency (§5).
- `at`: UTC `%Y-%m-%dT%H:%M:%SZ` at append time.
- Caller-supplied `event_id`/`at` are never accepted as authoritative (US1-AS10) — there is no parameter for them.

## 5. Idempotency and divergence (FR-004)

Keys: `run_dispatched` → (`run_id`); `session_bound` → (`run_id`); `metrics_backfilled` → (`run_id`, `session_id`); `commit_landed` → (`run_id`, `stage`). Unkeyed: `state_transition` (state-machine governed), `recovery_scan` (legitimately repeatable — each registration appends), `ledger_migrated` (one-time per §8).

Lookup + append share ONE serialization boundary (§7). On hit:

- Identical type-specific payload ⇒ `{ok: true, appended: false, event_id/at = existing record's, duplicate: {key, existing_event_id, divergent_fields: []}}`, zero lines appended.
- Divergent payload ⇒ same shape, `divergent_fields` non-empty + warning entry starting `WORKFLOW_DUPLICATE_DIVERGENT:` naming the key and the divergent field(s). Existing record returned; stored records are NEVER modified (append-only); divergence is fail-visible, not silent.

Envelope fields (`event_id`, `at`) are excluded from divergence comparison (server-owned).

## 6. Enforcement rules (all refusal paths: zero writes, typed code)

Clarification (R2-F1 — dispatch-side residue): on the `run_dispatched` path the feature directory + `.workflow-events.lock` may be created (pre-lock/lock acquisition, §7) BEFORE an in-boundary fold-dependent check (dep gate / round discipline / id exhaustion / state conflict) refuses. That residue (directory + lock file, NO `events.jsonl` line) is **expected operational state — the directory is idempotently reused by any later registration**. The "zero writes" header and FR-011's creation discipline apply to NON-dispatch types via the pre-lock stat (§7 step 0, T17); they do NOT extend to a rollback requirement on the dispatch path — any rollback/cleanup (unlink of the lock file, rmdir of the feature directory, or any compensation on refusal paths) is FORBIDDEN (the unlink race is more dangerous than the harmless residue).

| Rule | Code | Condition |
|---|---|---|
| State machine (FR-005) | `WORKFLOW_STATE_CONFLICT` | transition not among the six legal; from a terminal state; unknown run_id; caller `from` ≠ derived state (fold authoritative — fail-closed stale-caller signal) |
| Dependency gate (FR-006) | `WORKFLOW_DEP_UNMET` | any `blocked_by` task lacks a `verified` run (fold-dependent scan) |
| Round/attempt (FR-007) | `WORKFLOW_ROUND_VIOLATION` | task_id non-null AND (round ≠ max(existing)+1 OR round > 3) — a task with NO existing rounds ⇒ round MUST = 1 (`max(∅) := 0` convention, T18; any other first-round value violates round≠max+1); message distinguishes the two causes. Cap 3 = constant (A10), not a knob |
| Ledger creation (FR-011) | `WORKFLOW_NOT_FOUND` | non-`run_dispatched` type against a nonexistent ledger (empty existing file = valid empty ledger, not an error) — decided by a PRE-LOCK stat (§7 step 0); zero creation: no feature directory, no lock file (T17) |
| Run existence | `WORKFLOW_NOT_FOUND` | non-dispatch lifecycle event referencing an unknown run_id |
| `ledger_migrated` one-time (FR-011) | `WORKFLOW_STATE_CONFLICT` | ledger already contains a `ledger_migrated` event |
| Containment (FR-009) | `WORKFLOW_ROOT_ESCAPE` | resolved ledger path outside the canonical workflow root (traversal / absolute escape / symlink escape); no file created or modified |
| Validation (FR-002/FR-012) | `WORKFLOW_VALIDATION_ERROR` | missing required field, wrong type, enum violation, unknown payload key, oversized string, bad `run_id`/`stage`/`type` value, missing `trigger`, malformed `anchor`/`tokens`/`integrate` shape |
| Corrupt past, fold-dependent checks (FR-020/A12/N2) | `WORKFLOW_LEDGER_CORRUPT` | corrupt line present AND the registration requires a fold-dependent check (state machine / dep gate / round discipline / ledger_migrated one-time) — names the offending line (number + byte offset + truncated excerpt); repair is manual/orchestrator decision |
| Corrupt past, identity-level ops (FR-020/A12/N2) | (warning, not error) | idempotency lookup / id derivation / run-existence / file-existence proceed over well-formed lines; success response carries a warning entry starting `WORKFLOW_LEDGER_CORRUPT:` naming the line |

N2 classification table (authoritative): data-model.md §6. Fold/query capability fails closed on ANY corrupt line unconditionally (separate contract section below).

Clarification (T24/F2 — recovery_scan run-existence exemption): `recovery_scan` is EXEMPT from the run-existence row — its job is to record findings about runs whose records are incomplete or MISSING, so a scan referencing an unknown run_id is legitimate (the run-existence check would break recovery semantics). Documented expected consequence: the fold shows such a run as a ghost entry (status `pending`, every identity field null) — honest visibility of a run that was only ever scanned, never dispatched; not a fold defect.

## 7. Serialization boundary (FR-003/FR-004/FR-008, A15)

One registration = a PRE-LOCK pure sequence, then (only when the decision is "continue") one critical section acquired as a blocking advisory `flock` on `<feature-dir>/.workflow-events.lock`:

0. **Pre-lock (pure — creates NOTHING)**: (i) containment resolution (FR-009 — `WORKFLOW_ROOT_ESCAPE` on escape, nothing created/modified); (ii) for NON-`run_dispatched` types, `stat` the ledger — absent ⇒ `WORKFLOW_NOT_FOUND` with ZERO creation (no feature directory, no lock file — T17: the §6 zero-writes header and FR-011's creation discipline apply to EVERY refusal path). Only `run_dispatched` (or a non-dispatch type whose ledger EXISTS) proceeds to lock acquisition. TOCTOU note: if a concurrent registration creates the ledger between the pre-lock stat and the lock acquisition, the in-boundary recheck (step 1) finds it and proceeds normally — the refusal is conditioned on absence AT THE DECISION POINT, so the race is safe.
1. read all lines of `events.jsonl` (inside the boundary the file exists for every type EXCEPT `run_dispatched`, whose first append creates it at step 5);
2. corrupt scan (collect corrupt line positions/excerpts);
3. shape validation is pure and may run before acquisition; ALL ledger-derived checks (idempotency lookup, run existence, fold-dependent enforcement, id derivation) run INSIDE;
4. build the new line (server envelope);
5. append via temp file in the SAME directory (`tempfile.mkstemp` prefix `.events-`), `fsync`, `os.replace` — atomic rename; readers never observe partial content;
6. release.

`run_dispatched` MAY create the ledger file (and missing parent feature directories under the canonical root) — all other types were refused at the pre-lock stat (step 0) when it is absent (FR-011). Concurrent same-key registrations resolve to exactly one appended line (US1-AS8); concurrent appends serialize (no interleaved/torn lines; ids monotonic and unique). flock is per open-file-description ⇒ serializes cross-process AND same-process threads.

## 8. Replay semantics (SC-002 domain, N1)

Crash-resume replay of a registration sequence:

- keyed types: repeat ⇒ idempotency hit, existing record returned, zero appends (100% of repeats per SC-002);
- `state_transition`: repeat ⇒ `WORKFLOW_STATE_CONFLICT` refusal (state already moved — `from` ≠ derived), zero appends;
- `recovery_scan`: repeat ⇒ appends a fresh well-formed event (legitimately repeatable; findings reflect ledger state at scan time) — excluded from SC-002 equivalence;
- `ledger_migrated`: second registration ⇒ refusal (§6).

SC-002 equivalence predicate: data-model.md §5 (keyed + state_transition sequence domain; fold state + canonical identity modulo `event_id`/`at`; zero duplicate keyed lines; equal line counts).

## 9. Concurrency observations (documented limits)

- The critical section is O(ledger size) per append (full-file read + temp+rename). At workflow scale (10²–10³ events, ~10²–10³ B/line) this is milliseconds; blocking flock on the server event loop is accepted for this scale (research R3).
- The lock file `.workflow-events.lock` is an operational artifact inside the feature directory; it carries no ledger data.
- Workflow tools never read/write the skills store (FR-024): behavior is identical under `local` and `sqlite` server configs.