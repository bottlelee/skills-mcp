# Tasks: MCP Workflow Tools (P3-06 — Dispatch / Gate / Metrics as MCP Tools)

**Input**: [Design documents](./) — plan.md (D-01..D-16), data-model.md, contracts/ (ledger-contract.md, gate-verdict-contract.md, workflow-surface-contracts.md), spec.md (26 FR / 8 SC), quickstart.md, triage-log.md (absorb items R2-F1/F2/F3)

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/ — all present and gated.

**Tests**: INCLUDED — explicitly mandated by spec (FR-023 e2e over real transports; FR-026 layered suite) and pinned by plan §Testing strategy (authoritative for this file). Every workflow test runs **dual-backend parametrized** (the `workflow` fixture reuses the `backend` env — FR-024 parity proven, not assumed).

**Organization**: Tasks are grouped by user story (US1 ledger P1 / US2 gate P1 / US3 metrics P2) so each is an independently testable increment.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: US1 / US2 / US3 (setup & foundational & cross-cutting carry no story label)
- **🔴 RED-first**: test task — the test MUST be observed failing for the intended reason BEFORE its implementation task lands (hyperdrive rule 12a failure evidence). Record the red evidence in the implement run.
- **Depends**: explicit prerequisite task ids — the implement dependency gate must NOT dispatch a task whose `Depends` are not yet verified.
- **Deps on shared files**: tasks touching `workflow/service.py`, `server.py`, or `tests/unit/test_tool_boundary_errors.py` are serialized across stories (same-file conflicts) — see Dependencies section.

## Global rules (bind every task; plan §Observations 9 / D-16)

1. **Delivery verdict** = `make test` all-green in the container (Principle I / FR-026 / SC-006). Host-side pytest is iteration only.
2. **Zero-regression discipline** (FR-022/SC-005/T14/D-16): the existing six tools' `REQUIRED_PARAMS`/`TOOL_METHOD` entries and ALL existing assertions in `tests/unit/test_tool_boundary_errors.py` stay BYTE-VERBATIM; the set-equality assertion is NOT weakened; the guard is NOT removed/replaced/skipped; new tools are NOT excluded from the enumeration. Violation = halt-level gate-cheating (rule 10). Additive-only failure (tripwire ii) ⇒ STOP + escalate.
3. **Unsatisfiable-acceptance tripwire** (armed — T1/T14 family): every acceptance criterion self-checked "faithfully satisfiable by a faithful implementation"; a 4th instance, an additive-only failure on the guard matrix, or a re-report of the fixed T1/T14 defects ⇒ halt + user escalation.
4. **Stage enum = the 14-value set** (T15/T22/OQ-001 consumed): `specify | boxer-check-specify | clarify | plan | boxer-check-plan | tasks | boxer-check-tasks | implement | boxer-accept | triage | summary | precheck | metrics | retro`. The corrupt-line format check AND the server validation enum both use 14 values (an 11-value copy-back would self-corrupt this feature's own ledger).
5. **Forbidden files** (this feature's orchestrator ledgers + frozen artifacts): `events.jsonl`, `open-questions.jsonl`, `hyperdrive-state.md`, `triage-log.md`, `spec.md`, `plan.md`, `contracts/`, `data-model.md`, skills files — read-only. **Exception (OQ-016 — RESOLVED: authorized)**: bounded line-level edits to frozen files WITHIN this feature directory, ONLY as the §Absorb adjudication guides direct (additive line-level text only; no structural rewrites), executed by the implement run, landing re-checked by T029 + boxer. (The R2-F1/F2/F3 absorb records live in §Absorb below.)

---

## Absorb section — R2-F1 / R2-F2 / R2-F3 (boxer-check-plan r2 non-blocking findings; normative text carried here because the target artifacts are FROZEN)

> boxer-check-plan r2 findings target `contracts/ledger-contract.md` §6, `data-model.md` §7/§8, and `plan.md` Project Structure — all frozen (read-only) for the implement stage. Per the dispatch contract the three items are absorbed here as normative task-level text; the implement stage follows this text. The bounded frozen-file edits are AUTHORIZED per OQ-016 (RESOLVED): within this feature directory only, §Absorb-adjudication-guided line-level additive edits only, executed by the implement run, landing re-checked by T029 + boxer. Verification task: T029.

### R2-F1 — dispatch-side mkdir+lock refusal residue is EXPECTED operational state; NO rollback mechanism

- **Clarification (intended landing: ledger-contract §6 zero-writes header + data-model §8)**: on the `run_dispatched` path the feature directory + `.workflow-events.lock` may be created (pre-lock/lock acquisition, ledger-contract §7) BEFORE an in-boundary fold-dependent check refuses (dep gate / round discipline / id exhaustion / state conflict). That residue (directory + lock file, no `events.jsonl` line) is **expected operational state — the directory is idempotently reused by any later registration**. The §6 "all refusal paths: zero writes" header and FR-011's creation discipline apply to the NON-dispatch types via the pre-lock stat (T17, already landed in ledger-contract §7 step 0); they do NOT extend to a rollback requirement on the dispatch path.
- **Explicit prohibition**: implementing any rollback/cleanup mechanism (unlink of the lock file, rmdir of the feature directory, or any compensation on refusal paths) is FORBIDDEN — the unlink race is more dangerous than the harmless residue.
- **Test obligation**: the integration matrix carries a "dispatch-side refusal directory state" observation point — after an in-boundary refusal on a fresh directory: (a) directory + lock residue exists (expected), (b) NO rollback was attempted (files remain), (c) a subsequent valid `run_dispatched` reuses the directory idempotently and succeeds. Landing: T007 (assertion) + T009 (implementation rule).

### R2-F2 — plan.md Project Structure tree comment is stale

- **Correction (intended landing: plan.md Project Structure `spec.md # (input; gated — untouched this phase)` line)**: the comment predates rework r013, which landed the single T14-authorized one-line SC-005 audit-trail note in `spec.md`. The accurate statement: spec.md is gated and received EXACTLY ONE sanctioned delta (the SC-005 audit-trail note, triage r012/T14; SC-002-note precedent) — no other spec edit. No code or test impact; recorded here as the correction of record. The bounded plan.md comment edit is AUTHORIZED per OQ-016 (RESOLVED) — feature-directory-scoped, line-level additive, executed by the implement run, landing re-checked by T029 + boxer.

### R2-F3 — data-model §7 participation rule (c): carrier of degraded absence pinned

- **One-line pin (intended landing: data-model §7 rule (c) + surface-contracts §2.2 semantics pins)**: a degraded run's absence from `top_consumers` is **evidenced by the `degraded_backfills` entries + the labeled `token_sum_reported` metric; NO additional field** is added to the result shape to express it. The `workflow_query_metrics` result carries exactly the keys of surface-contracts §2.2 + data-model §7 tables (per-run entry carries EVERY §7 field incl. `notes` — T21); no extra field (no `degraded`, no ranking-absence marker, nothing beyond the two tables). Test obligation: exact-key-set assertions in T017 (fold unit) and T021 (metrics integration).

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: config knob + test fixture both stories and the foundational core depend on.

- [x] T001 Add `workflow_root` field to `src/mcp_skills/config.py`: read `MCP_SKILLS_WORKFLOW_ROOT`, canonicalize (resolve symlinks) ONCE at `load_config()` time, freeze in `Config` (a mid-life cwd change can never move the containment boundary); default = server-process cwd at load. Refs: data-model.md §8 (Workflow root), contracts/workflow-surface-contracts.md §4. **FR-009, FR-025** (env semantics documented later in T026/T027)
- [x] T002 Add ADDITIVE `workflow` fixture to `tests/conftest.py`: dual-backend parametrization reusing the existing `backend` fixture's env (FR-024 parity by construction), pointing `MCP_SKILLS_WORKFLOW_ROOT` at a `tmp_path` subdirectory; no existing fixture/assertion modified. **FR-024**

**Checkpoint**: config knob + fixture ready; foundational core can begin.

---

## Phase 2: Foundational (Pure Core — blocks US1/US2/US3)

**Purpose**: the pure-function core (`contract.py`, `paths.py`) consumed by all three stories. **⚠️ CRITICAL**: no story work on shared files before this phase is complete.

- [x] T003 🔴 [P] RED contract-test matrix in `tests/unit/test_workflow_contract.py` (pure, no fs): per-type payload validation for all 7 types per data-model.md §1.1 (required keys/types/shapes incl. `anchor`, `tokens` {input,output,reasoning,cache_read} each int ≥0 | null, `integrate`, `commit_landed` sha|anchor at-least-one [P10], `constitution_hash`/`ended_at` non-empty-str type-level [P11/P12]); unknown payload key REFUSED naming the key [P7]; `trigger` required non-empty str with NO value enum (FR-002 note — server must not invent one); `task_id` str|null; **stage enum asserted as EXACT SET EQUALITY against the 14-value literal set (global rule 4 — attack point 3: catches an 11-value copy-back)**; id format math (`^e\d{4}$` next-past-highest, `^r\d{3}$`) + overflow both directions ⇒ `WORKFLOW_ID_EXHAUSTED` (data-model.md §1 WorkflowEvent.event_id/.run_id); first-dispatch `round` MUST = 1 (`max(∅) := 0`, T18; data-model.md §3); `MAX_ATTEMPTS_PER_TASK = 3` constant; META_MAX_BYTES = 2 KB bounds on every free-text field per data-model.md §1.1 (FR-012 zero-invention reuse of `src/mcp_skills/service.py` constant); warning tokens (`WORKFLOW_LEDGER_CORRUPT:`, `WORKFLOW_DUPLICATE_DIVERGENT:`, `GATE_UNKNOWN_FIELD:`). **FR-002, FR-003, FR-007, FR-010, FR-012**
- [x] T004 🔴 [P] RED containment-test matrix in `tests/unit/test_workflow_paths.py` (tmp fs + symlinks): relative traversal / absolute escape / symlink escape (canonical comparison — realpath non-strict prefix resolution) / non-existent path / root-unset cwd default / valid inside-root path. Refs: data-model.md §8. **FR-009 (US1-AS9)**
- [ ] T005 Implement `src/mcp_skills/workflow/contract.py` (pure): enums (type 7; state 5 + terminal set {verified,failed,cancelled}; **stage 14-value set — data-model.md §1 WorkflowEvent.stage, T15/T22**; legal transitions 6 exhaustive), per-type payload validators per data-model.md §1.1, id format/allocation math + overflow fail-closed (data-model.md §1 WorkflowEvent.event_id/.run_id), size-bound constants (META_MAX_BYTES reuse; `GATE_REPORT_MAX_BYTES = 256 * 1024`; `GATE_FRAGMENT_MAX_BYTES = 512` + `…[gate-json fragment truncated]` marker), `MAX_ATTEMPTS_PER_TASK = 3`, round-discipline helper (`max(∅) := 0`, data-model.md §3, T18), warning-token constants. Green-flips T003. **FR-002, FR-003, FR-007, FR-010, FR-012, FR-013 (bounds constants)** — Depends: T003
- [ ] T006 [P] Implement `src/mcp_skills/workflow/paths.py` (pure): root canonicalization + containment resolution (`realpath` non-strict → `is_relative_to(canonical_root)`; failure ⇒ `WORKFLOW_ROOT_ESCAPE`, creates/modifies nothing). Refs: data-model.md §8. Green-flips T004. **FR-009** — Depends: T004

**Checkpoint**: pure core unit-tested; US1/US2/US3 may begin (file-conflict serialization per Dependencies section).

---

## Phase 3: User Story 1 — Crash-safe run ledger registration (Priority: P1) 🎯 MVP

**Goal**: `workflow_record_event` — validated, idempotent, state-machine-enforced, flock-serialized append-only registration of all 7 ledger-contract types into `<root>/<feature>/events.jsonl`.

**Independent Test**: drive a simulated dispatch lifecycle (dispatch → session bind → transitions → commit landing) against a scratch root; replay the sequence as crash-resume and assert zero duplicate lines (SC-002); attempt every illegal transition and terminal mutation and assert refusal with byte-identical ledger (SC-003). No gate/metrics involvement.

### Tests for User Story 1 🔴 (RED-first; dual-backend via `workflow` fixture)

- [ ] T007 🔴 [P] [US1] RED integration matrix in `tests/integration/test_workflow_ledger_lifecycle.py` (via `WorkflowService.record_event`, no direct file edits except fixture seeding): US1-AS1 server-assigned envelope + monotonic `event_id`/`at` (FR-003); AS2 idempotent hit `appended:false` returning existing record (FR-004); AS3 malformed payload (missing field / wrong type / unknown status / unknown stage) ⇒ typed refusal + byte-identical ledger (FR-002); AS4 terminal `verified`→`failed` refused, ledger still shows `verified` (FR-005, SC-003); AS5 `pending`→`verified` skip refused (FR-005); AS6 `blocked_by` unmet ⇒ `WORKFLOW_DEP_UNMET` naming each unmet task, zero writes; all-verified ⇒ registers (FR-006); AS7 round discipline: round=max+1, cap 3, first-dispatch round=1 rule (T18), message distinguishes causes (FR-007); AS9 containment refusals (FR-009); AS10 caller-supplied `event_id`/`at` never authoritative (FR-003); first-write creation: only `run_dispatched` creates the file; non-dispatch against nonexistent ledger ⇒ `WORKFLOW_NOT_FOUND` with **zero creation — no feature directory, no lock file (T17)**; empty existing file = valid empty ledger; `ledger_migrated` one-time (second ⇒ refusal); divergence: idempotency hit + divergent payload ⇒ existing record + `WORKFLOW_DUPLICATE_DIVERGENT:` warning naming key+fields, zero appends (FR-004); **SC-002**: 50-step mixed keyed+`state_transition` sequence, crash at step k, replay full sequence ⇒ data-model.md §5 equivalence predicate (per-run fold state identical; canonical-identity multiset identical modulo `event_id`/`at`; zero duplicate keyed lines; equal line counts); dedicated `recovery_scan` repeatability test OUTSIDE the equivalence domain (fresh well-formed line appended; keyed idempotency untouched — ledger-contract §8); **R2-F1 observation point**: `run_dispatched` refused in-boundary on a fresh directory (e.g. `blocked_by` unmet) ⇒ directory+lock residue EXISTS (expected operational state), NO rollback attempted, subsequent valid registration reuses the directory idempotently (Absorb §R2-F1) **FR-001, FR-002, FR-003, FR-004, FR-005, FR-006, FR-007, FR-009, FR-010, FR-011, FR-012, SC-002, SC-003**. **Capacity exemption (F7 ruling, orchestrator-adjudicated, on record)**: this task is the US1 integration matrix spanning AS1–AS10 + SC-002 replay + the R2-F1 observation point — the per-task attempt budget applies as usual, but the single-run capacity assumption is EXEMPTED (do NOT split this task).
- [ ] T008 🔴 [P] [US1] RED concurrency matrix in `tests/integration/test_workflow_concurrency.py`: N thread writers appending concurrently ⇒ every line present, complete, well-formed, non-interleaved (FR-008); same-idempotency-key race ⇒ exactly ONE appended line (FR-004, US1-AS8); ids monotonic + unique across processes/threads; flock per open-file-description serializes cross-process AND same-process (D-04) **FR-004, FR-008**

### Implementation for User Story 1

- [ ] T009 [US1] Implement `src/mcp_skills/workflow/ledger.py` — `LedgerIO`, the single serialization boundary (D-04; ledger-contract §7): (0) PRE-LOCK pure sequence creating NOTHING — containment via `paths.py`, then for NON-`run_dispatched` types `stat` the ledger ⇒ absent ⇒ `WORKFLOW_NOT_FOUND` with zero creation (no dir, no lock — T17; TOCTOU-safe per ledger-contract §7 step 0); (1–6) inside ONE blocking `flock` on `<feature-dir>/.workflow-events.lock` (own minimal flock helper — ~10 lines, workflow-package independence per FR-024; no `store/lock.py` import): read all lines → corrupt scan → idempotency lookup → fold-dependent enforcement hooks (state machine / dep gate / round discipline / ledger_migrated one-time — D-08/D-09) → id derivation (data-model.md §1 WorkflowEvent.event_id/.run_id: next past highest WELL-FORMED contract-format id, restart-safe) → build server-envelope line → append via `tempfile.mkstemp` (prefix `.events-`) in the SAME directory + `fsync` + `os.replace` (A15 atomic rename; readers see old-or-new — FR-008). Corrupt scan = ALL THREE classes (data-model.md §6, T22): JSON parse fail / line-schema type-check fail / envelope CONTRACT-FORMAT violation (`event_id` `^e\d{4}$`, `run_id` `^r\d{3}$`, `type` ∈ 7-set, `stage` ∈ **14-value set**). **R2-F1 rule (Absorb §R2-F1): NO rollback mechanism on any refusal path — dispatch-side directory+lock residue after in-boundary refusal is expected operational state (idempotent reuse); unlink/rmdir compensation is explicitly forbidden (unlink race more dangerous than residue)**. O(filesize) append cost accepted (documented limit, research R3). Green-flips T007/T008. **FR-003, FR-004, FR-005, FR-006, FR-007, FR-008, FR-009, FR-010, FR-011, FR-020 (corrupt scan), FR-024 (no store import)** — Depends: T005, T006, T007, T008. **Capacity exemption (F7 ruling, orchestrator-adjudicated, on record)**: this task owns the single serialization boundary over the full ledger sequence (pre-lock step 0 + flock steps 1–6 + corrupt scan + atomic-append machinery) — the per-task attempt budget applies as usual, but the single-run capacity assumption is EXEMPTED (do NOT split this task).
- [ ] T010 [US1] Implement `src/mcp_skills/workflow/service.py` — `WorkflowService`: `__init__(workflow_root)` **side-effect-free** (D-16 hermeticity pin: construction creates NO directory, writes NO file, touches NO store — FR-011 creation happens only at `run_dispatched` append; root canonicalization at config load is pure path resolution); `record_event` tool method: pure shape validation (may run pre-boundary) → delegation into `LedgerIO` boundary → error mapping to the `WORKFLOW_*` catalog (contracts/workflow-surface-contracts.md §3: every refusal names the offending field/line/value + repair path where one exists) → envelope shaping reusing the existing `_ok`/`_fail`/`_wrap` discipline (FR-021; blanket `INTERNAL_ERROR` containment); success envelope per data-model.md §1.2 (`appended`/`event_id`/`at`/`run_id`/`stage`/`type`/`ledger`/`duplicate`/`warnings`); `workflow/__init__.py` exports `WorkflowService`. Package NEVER imports `store/` (FR-024). Green-flips T007/T008. **FR-001, FR-002, FR-003, FR-004, FR-005, FR-006, FR-007, FR-011, FR-012, FR-021, FR-024** — Depends: T007, T008, T009
- [ ] T011 [US1] Wire `src/mcp_skills/server.py`: `build_server()` constructs `WorkflowService(config.workflow_root)` beside `SkillsService`; register `workflow_record_event` through the existing `_register_tool` + param_spec machinery (D-01/D-03; additive — envelope machinery reused verbatim; no new resources, no `changed_uris`; params per contracts/ledger-contract.md §1: `feature`, `run_id` (nullable), `stage`, `type`, `payload`; no wire channel for `event_id`/`at` — US1-AS10). Existing registrations untouched. **FR-021, FR-022, FR-023, FR-001** — Depends: T010
- [ ] T012 [US1] **Guard-matrix dedicated task #1** (D-16/T14 — the SOLE sanctioned pre-feature test modification): ADDITIVE extension of `tests/unit/test_tool_boundary_errors.py` — add the `workflow_record_event` entry to `REQUIRED_PARAMS`/`TOOL_METHOD` **re-derived from the actual `build_server()` registrations per the test's own failure-message protocol** (no guessing); extend the hermetic stub mechanism to `WorkflowService` (its method monkeypatch-stubbed exactly as the existing `SkillsService` methods; harness additionally sets `MCP_SKILLS_WORKFLOW_ROOT` to a `tmp_path` subdirectory — additive lines only; constructor hermetic per D-16/T010). **Pre-adjudicated stub-dispatch pattern (boxer-check-tasks F2 — binding for T016/T020 as well)**: the `_build_captured` stub loop hardcodes `monkeypatch.setattr(SkillsService, …)` per `TOOL_METHOD` entry, and `SkillsService` has NO `record_event` attribute (verified at base) — so a bare `workflow_record_event` entry added to `TOOL_METHOD` makes the loop raise `AttributeError`; the naive form is impossible. Pre-adjudicated additively-safe extension: the stub loop gains a **service-dispatch line** selecting each entry's target service class (`SkillsService` vs `WorkflowService`) — either a parallel dict (e.g. `TOOL_TARGET` mapping every tool to its service class; PREFERRED form, because the six legacy `REQUIRED_PARAMS`/`TOOL_METHOD` entries then stay BYTE-VERBATIM, honoring global rule 2) or target-class metadata carried alongside the entries. **This mechanical dispatch extension IS the D-16(a) sanctioned additive mechanism itself and does NOT trigger tripwire ii**; tripwire ii (global rules 2/3) fires ONLY on rewriting assertion legs, the six legacy tool entries, or weakening the set-equality assertion. Hard constraints: existing six tools' entries + ALL existing assertions BYTE-VERBATIM; set-equality NOT weakened; guard NOT removed/replaced/skipped; new tool NOT excluded from enumeration. **Deliverable (003-H1 附带 precedent, plan §Observations 8): the reversal rationale — why a legacy test file is modified — is recorded in this task's implement-stage notes (T14 ruling: faithful FR-022/A14 registration turns the six-tool equality red by construction; the guard ends up STRONGER — the new tool enters the same freeze).** Verification (implement gate, attack point 2): `git diff` of this file vs feature base shows additions-only w.r.t. the six legacy entries. **FR-022, SC-005 (T14)** — Depends: T011

**Checkpoint (MVP)**: US1 independently testable — ledger lifecycle green dual-backend; guard green (seven-tool set equality); `make test` subset runnable.

---

## Phase 4: User Story 2 — Canonical gate verdict parsing (Priority: P1)

**Goal**: `workflow_parse_gate` — pure, deterministic, fail-closed canonical parser over validator report text; never routes.

**Independent Test**: feed the SC-001 corpus (each malformed family + valid PASS/FAIL) directly to the parser — every malformed input classifies FAIL-equivalent with a machine-readable reason, zero classify PASS; identical input ⇒ identical output. Fully independent of US1/US3 machinery except the service/registration wiring.

### Tests for User Story 2 🔴 (RED-first; pure — no fixture needed beyond tmp input strings)

- [ ] T013 🔴 [P] [US2] RED corpus in `tests/unit/test_gate_parser.py`: SC-001 ≥10 malformed families — missing block (`MISSING_BLOCK`); multiple blocks (`MULTIPLE_BLOCKS`); non-terminal block (`NON_TERMINAL_BLOCK`); unparseable JSON (`JSON_UNPARSEABLE`); missing required top-level/per-finding field (`MISSING_FIELD:<path>`); invalid severity enum — `critical` (case drift), `"CRITICAL "` (whitespace), `BLOCKER` (invention) all ⇒ `UNKNOWN_ENUM:severity=<v>` (drift family, FR-014; N3 enum LOCKED {CRITICAL,HIGH,MEDIUM,LOW}); gate/blocking contradiction BOTH directions (`GATE_BLOCKING_CONTRADICTION`, incl. US2-AS4 PASS+blocking=2); blocking arithmetic mismatch (`BLOCKING_ARITHMETIC_MISMATCH` — incl. US2-AS5: FAIL/blocking=1/zero confirmed CRITICAL+HIGH); empty findings + nonzero blocking; bool-as-int rejected (`TYPE_MISMATCH`, rule 4); valid PASS (findings verbatim, US2-AS1) + valid FAIL structured findings (US2-AS2); A6 tolerance: unknown EXTRA fields ⇒ `GATE_UNKNOWN_FIELD:` warning, verdict still valid; determinism: double-parse identical reason_code+reason (US2-AS7, FR-014); fragment truncation: `raw_fragment` ≤512 B + `…[gate-json fragment truncated]` marker, null when no block (`MISSING_BLOCK`); oversized input (>256 KB) ⇒ typed tool ERROR `WORKFLOW_VALIDATION_ERROR`, NOT a verdict; `ok:true` ALWAYS for in-bound input — invalid verdict is a RESULT (`valid:false`, gate/blocking null — declared values never echoed as trusted), findings included iff JSON parsed (triage aid, US2-AS5/AS8); parser never routes/advances/halts/records (FR-015 — no fs/state access asserted) **FR-013, FR-014, FR-015, SC-001**

### Implementation for User Story 2

- [ ] T014 [P] [US2] Implement `src/mcp_skills/workflow/gate.py` — PURE function (no clock/randomness/IO/state ⇒ determinism structural): pinned first-failure-wins rule order per contracts/gate-verdict-contract.md §2 (block discovery → terminal-in-report → JSON parse → required fields → types (bool excluded) → enums → per-finding fields → blocking arithmetic (counts ONLY confirmed ∧ severity ∈ {CRITICAL,HIGH}) → gate/blocking consistency); bounds from `contract.py` (`GATE_REPORT_MAX_BYTES`, `GATE_FRAGMENT_MAX_BYTES` + marker; reason under META_MAX_BYTES — FR-012 explicit coverage); result shape per contracts/gate-verdict-contract.md §3 (data-model.md §4 GateVerdict) **FR-013, FR-014, FR-015** — Depends: T005, T013
- [ ] T015 [US2] Add `WorkflowService.parse_gate` method (`src/mcp_skills/workflow/service.py`) + register `workflow_parse_gate` in `src/mcp_skills/server.py` via `_register_tool` (param `report` str required; envelope per contracts/workflow-surface-contracts.md §1). Same additive discipline as T011; no routing logic anywhere (FR-015; policy stays with the orchestrator). **FR-013, FR-015, FR-021, FR-022** — Depends: T011, T014
- [ ] T016 [US2] **Guard-matrix dedicated task #2** (D-16 additive discipline identical to T012): add the `workflow_parse_gate` entry to `tests/unit/test_tool_boundary_errors.py` (re-derived from actual registration; stub dispatch rides T012's pre-adjudicated pattern — D-16(a) mechanism, does NOT trip tripwire ii); all prior entries (six legacy + `workflow_record_event`) stay BYTE-VERBATIM; no weakening/removal/exclusion. **FR-022, SC-005 (T14)** — Depends: T015

**Checkpoint**: US2 independently testable; parser corpus green; suite green (eight-tool set equality).

---

## Phase 5: User Story 3 — Metrics fold and aggregation query (Priority: P2)

**Goal**: `workflow_query_metrics` — strictly read-only fold + aggregation over `events.jsonl`; degraded/unresolved honest; corrupt-past fail-closed.

**Independent Test**: against golden fixture ledgers (all 7 event types + degraded null+notes backfills incl. the T16 record class + unresolved runs), run the fold query and compare every reconstructed run state and aggregate against an independent manual replay: 100% agreement (SC-004); then verify zero file modifications after any query (sha256 before/after).

### Tests for User Story 3 🔴 (RED-first)

> T021/T022 below carry NO 🔴 and are POST-IMPL integration tasks (RED-first waived — see Dependencies §"RED-first waiver adjudication"); they are serialized on their Depends, not RED-scheduled.

- [ ] T017 🔴 [P] [US3] RED fold-unit matrix in `tests/unit/test_workflow_fold.py` (pure — fixture lines, no fs): fold per ledger-contract fold definition — status = last `state_transition.to` defaulting `pending` (data-model.md §7 RunFoldedView.status; FR-016); session from `session_bound` (null when degraded-unbound — legitimate edge); last `metrics_backfilled` wins for `ended_at`/`duration_s`/`tokens`; degraded (null tokens + notes) ⇒ `backfill:"degraded"` + notes surfaced in the per-run entry AND `degraded_backfills` (same value — T21), never missing/never silent zero (FR-019, US3-AS2); unresolved (non-terminal) ⇒ complete `unresolved` list with last known event (SC-008, US3-AS3); corrupt-line typed error for ALL THREE classes (data-model.md §6, T22: parse-fail / type-check / contract-format violation incl. out-of-14-value stage + bad id regex) (FR-020, US3-AS6); aggregates per stage + feature-wide (data-model.md §7 Aggregates; FR-017): `by_state` counts, `failure_rate` = failed/terminal with denominator reported and **`terminal_runs` = 0 ⇒ `failure_rate` = 0.0 — NO division performed (T19 — never INTERNAL_ERROR)**, token sums per field pass-through (FR-019 no conversion), duration sums, `top_consumers` top-N (default 3, bound 1..100) by explicitly-labeled `token_sum_reported` (no OTel composite invented); **T16 participation rule (a)/(b)/(c)**: token sums take EVERY non-null field value (degraded token contribution = zero automatically, not by exclusion); duration sums include degraded runs' non-null `duration_s`; top-N requires all four token fields ⇒ degraded NATURALLY absent; **sum-consistency = per-run fold values summed, NULLS SKIPPED**; **R2-F3 carrier pin (Absorb §R2-F3): assert the EXACT key set of per-run entry + aggregates + `degraded_backfills` entries + top_consumers entries (surface-contracts §2.2 + data-model §7 tables) — NO additional field anywhere expresses degraded absence** **FR-016, FR-017, FR-018 (read-only precondition shape), FR-019, FR-020, SC-004, SC-008**
- [ ] T018 [P] [US3] Implement `src/mcp_skills/workflow/fold.py` — pure fold replay + aggregation over parsed lines (data-model.md §7; contracts/workflow-surface-contracts.md §2.1 steps 3–6): reads whole file without lock (rename atomicity guarantees completeness — FR-008); corrupt line ⇒ typed error naming line number + byte offset + truncated excerpt (FR-020); result entries carry EVERY data-model.md §7 field (T21) **FR-016, FR-017, FR-019, FR-020** — Depends: T005, T017
- [ ] T019 [US3] Add `WorkflowService.query_metrics` method + register `workflow_query_metrics` in `src/mcp_skills/server.py` (params `feature` str req, `top_n` int|null default 3): containment resolution (FR-009 — `WORKFLOW_ROOT_ESCAPE` outside root); missing ledger ⇒ `{ok:true, ledger_present:false, runs:[], unresolved:[], aggregates:<zeroed>}` — empty result NOT an error ([ASSUMPTION P5]; containment still enforced); ANY corrupt line ⇒ `WORKFLOW_LEDGER_CORRUPT` fail-closed (FR-020); `top_n` out of 1..100 ⇒ `WORKFLOW_VALIDATION_ERROR` (data-model.md §7 Aggregates.top_consumers bound; contracts/workflow-surface-contracts.md §2.2); strictly read-only (FR-018) **FR-009, FR-016, FR-017, FR-018, FR-019, FR-020, FR-021** — Depends: T011, T018
- [ ] T020 [US3] **Guard-matrix dedicated task #3** (D-16 additive discipline): add the `workflow_query_metrics` entry to `tests/unit/test_tool_boundary_errors.py` (stub dispatch rides T012's pre-adjudicated pattern — D-16(a) mechanism, does NOT trip tripwire ii); all prior entries BYTE-VERBATIM; final state = nine-tool set equality (six legacy + three workflow) — guard STRONGER than pre-feature (SC-005 compliance clause, spec SC-005 note). **FR-022, SC-005 (T14)** — Depends: T019
- [ ] T021 [US3] Integration matrix — POST-IMPL (RED-first waived, F3 adjudication; serialized on deps) in `tests/integration/test_workflow_metrics.py`: SC-004 golden fixtures vs INDEPENDENT manual replay — 100% agreement on every run's state/session/ended_at/duration/tokens and every aggregate (fixture covers all 7 event types + degraded backfills incl. **at least one degraded record with non-null `duration_s` — the T16 contradiction-triggering class: participates in duration sums, contributes zero tokens, naturally absent from `top_consumers`** + unresolved runs); SC-008 unresolved completeness (100%, one query suffices); read-only byte-identity — sha256 of EVERY file in the feature directory before/after any query (FR-018, US3-AS5); missing-ledger empty result (P5); `top_n` bound refusal; zero-terminal stage ⇒ `failure_rate: 0.0` (T19); **R2-F3 exact-shape assertions (Absorb §R2-F3)** **FR-016, FR-017, FR-018, FR-019, SC-004, SC-008** — Depends: T019
- [ ] T022 [US3] N2 corrupt-line matrix — POST-IMPL (RED-first waived, F3 adjudication; serialized on deps) in `tests/integration/test_workflow_corrupt_lines.py`: corrupt classes = parse-fail / type-check-fail / contract-format violation (bad `event_id`/`run_id` regex, out-of-7-set `type`, out-of-**14-value** `stage` — T22); (a) four FOLD-DEPENDENT refusals under corrupt past — state_transition / blocked_by scan / task-bound dispatch round scan / second `ledger_migrated` — each ⇒ `WORKFLOW_LEDGER_CORRUPT` naming the line, ZERO writes (byte-identity asserted); (b) IDENTITY-LEVEL proceeds — session_bound / metrics_backfilled / commit_landed (existing run) / `run_dispatched` with null task_id / recovery_scan — each success carries a **`WORKFLOW_LEDGER_CORRUPT:` warning naming the line (attack point 4 — T20 honest caveat: EVERY proceed path carries the warning; a corrupt line whose own key fields are well-formed can hide its key — fail-visible via the warning, residual until manual repair A12)**; (c) metrics fold fails closed unconditionally (FR-020/US3-AS6); (d) T17 refusal discipline re-check (non-dispatch against nonexistent ledger ⇒ zero creation) **FR-004, FR-005, FR-006, FR-007, FR-011, FR-020 (A12, N2, T20)** — Depends: T009, T010, T018, T019

### Implementation notes for US3

- Fold/metrics implementation rides T018/T019 (above); the corrupt-line class definition is shared with T009's ledger scan (single definition in `workflow/contract.py` or `ledger.py` — no duplication).

**Checkpoint**: all three stories complete and independently green; guard at nine-tool equality.

---

## Phase 6: Polish & Cross-Cutting Concerns

- [ ] T023 [P] SC-007 server-only lifecycle integration in `tests/integration/test_workflow_sc007.py`: full lifecycle (dispatch → session bind → pending→running → metrics backfill → running→verified → commit landing → `workflow_query_metrics`) using ONLY the three tools — zero direct ledger-file edits by the caller at any step; final query shows `verified`/`resolved:true` with full token fields; `events.jsonl` carries server-assigned envelopes only (no caller `event_id`/`at` anywhere — US1-AS10); duplicate `run_dispatched` at any point ⇒ existing record, `appended:false` **SC-007, FR-001, FR-003** — Depends: T015, T020
- [ ] T024 [P] e2e HTTP in `tests/e2e/test_workflow_tools.py`: extend the existing `tests/_e2eutil.py` real-uvicorn harness (never replaced) — real server, real ports, real MCP SDK client over `/mcp` AND `/sse`: all three tools over the wire; error envelopes + `isError` over the wire; SC-007 lifecycle over the wire; auth semantics unchanged (`MCP_SKILLS_HTTP_TOKEN` Bearer, unauthenticated `/health`); pre-feature e2e suites (`test_streamable_http.py`, `test_sse.py`, `test_legacy_surface_e2e.py`, …) stay UNMODIFIED (subset-style assertions — additive-safe) **FR-023, SC-006, SC-005** — Depends: T020
- [ ] T025 [P] e2e stdio in `tests/e2e/test_workflow_stdio.py`: `python -m mcp_skills stdio` subprocess + SDK stdio client (third transport; `tests/e2e/test_stdio.py` pattern): the three tools exercised **FR-023** — Depends: T020
- [ ] T026 [P] README.md operator docs (FR-025/D-15; contracts/workflow-surface-contracts.md §5): three tool-table rows (`workflow_record_event`/`workflow_parse_gate`/`workflow_query_metrics` with kind + one-line notes); `MCP_SKILLS_WORKFLOW_ROOT` env-table row (default = server-process working directory; containment-root purpose); governance subsection carrying BOTH obligations verbatim-equivalent: (a) non-stdio deployments SHOULD explicitly configure the workflow root — the default root (server cwd) may be uncontrolled in a central deployment and ledgers could be written beneath it; (b) under shared-token HTTP auth any token holder can register workflow events against ANY feature ledger under the root — integrity exposure (none per-client attribution; mirrors the shared-token limitation recorded for feature 003 (its FR-020(b))) — narrow the root per deployment **FR-025**
- [ ] T027 [P] docs/design.md §8 env table: add the `MCP_SKILLS_WORKFLOW_ROOT` row (same semantics as T026 — the two operator surfaces stay consistent) **FR-025**
- [ ] T028 Guard-matrix FINAL diff audit (attack point 2 — implement-gate verification, D-16/T14 tripwire ii): verify the cumulative `git diff` of `tests/unit/test_tool_boundary_errors.py` vs the feature base — (i) the six legacy tools' `REQUIRED_PARAMS`/`TOOL_METHOD` entries and ALL pre-feature assertions BYTE-VERBATIM (byte-compare, not eyeball); (ii) every change is additive (three new tool entries + `WorkflowService` stub-extension lines); (iii) set-equality assertion intact (not weakened/subset form/per-tool exemption); (iv) guard not removed/replaced/skipped; (v) no new tool excluded from enumeration. ANY violation ⇒ STOP + user escalation (halt-level gate-cheating). Re-run the guard test green. **FR-022, SC-005 (T14)** — Depends: T012, T016, T020
- [ ] T029 Absorb landing verification (R2-F1/F2/F3 — dispatch contract item 5): confirm each absorb item's implement-side landing exists — (F1) `workflow/ledger.py` carries the no-rollback rule (comment/docstring) AND `tests/integration/test_workflow_ledger_lifecycle.py` carries the dispatch-side-refusal directory-state observation point (residue expected + idempotent reuse + no rollback); (F2) the stale plan.md Project-Structure comment correction is recorded in tasks.md §Absorb (this file — no code impact; the bounded plan.md comment edit is AUTHORIZED per OQ-016 and executed by the implement run — verify it landed); (F3) `tests/unit/test_workflow_fold.py` + `tests/integration/test_workflow_metrics.py` carry exact-key-set assertions proving NO additional field expresses degraded absence. Also verify the three OQ-016 bounded frozen-file edits landed correctly (ledger-contract §6 clarification line, data-model §7/§8 carrier line, plan.md comment correction) — line-level additive, feature-directory-scoped, no structural rewrite. Report any unlanded item to the orchestrator **FR-020 (A12), FR-017 (T16), SC-005** — Depends: T009, T017, T021
- [ ] T030 Full-suite host iteration: `.venv/bin/python -m pytest -q tests` — ALL green (iteration only, NOT delivery evidence — AGENTS.md/Principle I); both-backend parametrization observed for every workflow test (FR-024) **FR-024, FR-026 (pre-gate iteration)** — Depends: T022, T023, T024, T025, T028, T029
- [ ] T031 **Delivery verdict**: `make test` — podman image build + full suite inside the container, ALL green (Constitution Principle I / FR-026 / SC-006 — the SOLE acceptance verdict); then run the quickstart.md validation walks (§1 gate, §2 SC-002 replay, §3 SC-001 spot-checks, §4 metrics/corruption, §5 containment, §6 SC-007 lifecycle, §7 zero-regression) as delivery evidence **FR-026, SC-006, SC-005, SC-001, SC-002, SC-004, SC-007, SC-008, SC-003, FR-009, FR-013** — Depends: T030

---

## Dependencies & Execution Order

### Phase dependencies

- **Phase 1 (Setup)**: no dependencies — start immediately. T001 ∥ T002.
- **Phase 2 (Foundational)**: depends on Phase 1. T003 ∥ T004 (RED tests); then T005 (dep T003) ∥ T006 (dep T004). BLOCKS all stories.
- **Phase 3 (US1)**: after Phase 2. T007 ∥ T008 (RED) → T009 → T010 → T011 → T012.
- **Phase 4 (US2)**: after Phase 2 (NOT after US1 — independent). T013 → T014; then T015 (needs `service.py`/`server.py` from US1: dep T011) → T016.
- **Phase 5 (US3)**: after Phase 2. T017 → T018; then T019 (dep T011) → T020; T021 (dep T019, post-impl — RED-first waived per F3 adjudication); T022 (dep T009, T010, T018, T019, post-impl).
- **Phase 6**: T023/T024/T025 need all registrations (dep T015/T020); T026 ∥ T027 (docs, any time); T028 (dep T012/T016/T020); T029 (dep T009/T017/T021); T030 (all tests); T031 final.

### RED-first waiver adjudication (T021/T022 — boxer-check-tasks finding F3)

T021/T022 are reclassified from 🔴 RED-first to post-impl integration tasks and drop [P] (T021 dep T019; T022 dep T009/T010/T018/T019). **Ruling — boxer remediation option (b)**: both tasks drive the fully-wired three-tool surface, so any failure observable before their deps land could only be ImportError/AttributeError (evidence of absence, not of an acceptance criterion failing for its intended behavioral reason — weak rule-12a evidence). The intended-red evidence for the underlying logic is already carried where it IS producible: T017 (fold-unit RED) for the metrics logic, T007/T008 (ledger RED) for the registration path. T021/T022's acceptance weight is the eventual green dual-backend runs feeding the SC-004/SC-008/FR-020 mapping and T030/T031. Wave F loses T021; both tasks move to the sequential tail.

### Same-file serialization (hard — do NOT dispatch in parallel)

- `src/mcp_skills/workflow/service.py`: T010 → T015 → T019 (sequential).
- `src/mcp_skills/server.py`: T011 → T015 → T019 (sequential).
- `tests/unit/test_tool_boundary_errors.py`: T012 → T016 → T020 → T028 (sequential).
- `src/mcp_skills/workflow/contract.py`: T005 owns it; US2/US3 tasks CONSUME constants only.

### [P] parallel groups (N=3 default — pick 3 non-conflicting per wave)

- Wave A: T001, T002 (+ nothing else pending)
- Wave B: T003, T004
- Wave C: T005, T006, T013 (RED gate corpus — pure, needs no incomplete task)
- Wave D: T007, T008, T017 (three RED test files, different files) — after T005/T006
- Wave E: T009 (ledger) ∥ T014 (gate impl) ∥ T018 (fold impl) — different files, all deps met
- Wave F: T026, T027 (docs)
- Wave G: T024, T025, T023 (e2e ×2 + SC-007 — different files)
- Sequential tails: T010→T011→T012; T015→T016; T019→T020; then T021 (dep T019), T022, T028, T029, T030, T031.

### Independent test criteria per story

- US1: lifecycle matrix (T007) + concurrency matrix (T008) green dual-backend; guard green.
- US2: gate corpus (T013) green; determinism + never-PASS assertions.
- US3: fold unit (T017) + metrics integration (T021) + corrupt matrix (T022) green dual-backend.

### Parallel example (Wave E)

```text
Task: "Implement src/mcp_skills/workflow/ledger.py (T009)"
Task: "Implement src/mcp_skills/workflow/gate.py (T014)"
Task: "Implement src/mcp_skills/workflow/fold.py (T018)"
```

---

## FR / SC Coverage Matrix (self-report — boxer cross-check basis; every FR/SC ≥ 1 task)

| Req | Tasks | Req | Tasks |
|---|---|---|---|
| FR-001 | T007, T010, T011, T023 | FR-014 | T013, T014 |
| FR-002 | T003, T005, T007, T010 | FR-015 | T013, T014, T015 |
| FR-003 | T003, T005, T007, T009, T010, T023 | FR-016 | T017, T018, T019, T021 |
| FR-004 | T007, T008, T009, T010, T022 | FR-017 | T017, T018, T019, T021, T029 |
| FR-005 | T007, T009, T010, T022 | FR-018 | T017, T019, T021 |
| FR-006 | T007, T009, T010, T022 | FR-019 | T017, T018, T019, T021 |
| FR-007 | T003, T005, T007, T009, T010, T022 | FR-020 | T009, T017, T018, T019, T022, T029 |
| FR-008 | T008, T009, T018 | FR-021 | T010, T011, T015, T019 |
| FR-009 | T001, T004, T006, T007, T009, T019, T031 | FR-022 | T011, T012, T015, T016, T020, T028 |
| FR-010 | T003, T005, T007, T009 | FR-023 | T011, T024, T025 |
| FR-011 | T007, T009, T010, T022 | FR-024 | T002, T009, T010, T030 |
| FR-012 | T003, T005, T007, T010, T014 | FR-025 | T001, T026, T027 |
| FR-013 | T005, T013, T014, T015, T031 | FR-026 | T030, T031 |
| — | — | SC-001 | T013, T031 |
| SC-002 | T007, T031 | SC-005 | T012, T016, T020, T024, T028, T029, T031 |
| SC-003 | T007, T031 | SC-006 | T024, T031 |
| SC-004 | T017, T021, T031 | SC-007 | T023, T024, T031 |
| SC-008 | T017, T021, T031 | — | — |

**Gaps: NONE** — all 26 FRs and all 8 SCs covered (boxer cross-check target: full coverage, zero gaps self-declared).

---

## [ASSUMPTION] register (tasks stage — HYPERDRIVE ON; recommended dispositions, not blockers)

| # | Item | Disposition | Rationale |
|---|---|---|---|
| P-t1 | Guard-matrix landing cadence | Incremental per story: T012/T016/T020 each add ONE tool entry (dedicated task each, D-16(e) honored per increment); T028 audits the cumulative diff. | A single consolidated guard task after all three registrations would leave the set-equality guard red at every intermediate checkpoint (suite must be green per checkpoint); incremental additive entries keep the guard green AND dedicated at every step, and the final state is identical (nine-tool freeze). |
| P-t2 | R2-F1/F2/F3 documentation-side lines target FROZEN artifacts (`contracts/ledger-contract.md` §6, `data-model.md` §7/§8, `plan.md` Project Structure) | Normative text carried in tasks.md §Absorb (this file); implement stage follows it unconditionally; bounded edits to the frozen files AUTHORIZED via OQ-016 (RESOLVED — feature-directory-scoped, §Absorb-guided line-level additive edits only, executed by the implement run, T029 + boxer re-check). | The dispatch contract freezes plan/spec/contracts/data-model for the implement pipeline; the absorb duty is satisfied by explicit tasks.md carriage + landing-verification task (T029), mirroring the SC-005/SC-002 note precedent (audit trail inside the mutable artifact). |
| P-t3 | SC-007 lifecycle test (T023) placed in Phase 6 | Cross-phase placement: SC-007 spans all three tools, so it cannot live inside any single story phase. | Spec's SC-007 is by definition an integration criterion over the full surface; quickstart §6 maps it to the combined surface. |
| P-t4 | `recovery_scan` repeatability test inside T007 (not a separate file) | Dedicated test function inside `test_workflow_ledger_lifecycle.py`, explicitly OUTSIDE the SC-002 equivalence domain. | Plan N1 landing points name the same module for both; splitting files would add no isolation value. |

---

## Notes

- **Reversal rationale (T14, plan §Observations 8 / D-16(e))**: `tests/unit/test_tool_boundary_errors.py` is the ONE pre-feature test file this feature modifies — additively only (three new tool entries + `WorkflowService` stub extension per the test's own failure-message protocol; existing six-tool entries and assertions byte-verbatim; weakening/removal/exclusion forbidden). Recorded here as a deliverable; each guard task (T012/T016/T020) restates it in its implement-stage notes.
- **Tripwire duty (T1/T14 family, plan §Observations 9)**: this tasks.md self-checked — every acceptance/test criterion cites a satisfiable behavior (no wall-clock byte-identity, no unsatisfiable literal); implement runs re-affirm the duty per criterion; a 4th unsatisfiable-acceptance instance, an additive-only failure on the guard matrix, or a re-report of fixed T1/T14 defects ⇒ halt + user escalation.
- [P] tasks = different files, no dependencies on incomplete tasks; `Depends` markers gate dispatch (unverified prerequisite ⇒ do not dispatch).
- RED-first tasks (🔴): record failure evidence BEFORE the corresponding implementation task lands (rule 12a).
- Every workflow test dual-backend (local + sqlite) — a green run on one backend only is incomplete (AGENTS.md).
- Commit after each task or logical group; `make test` (T031) is the ONLY delivery verdict.