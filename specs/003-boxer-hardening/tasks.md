# Tasks: Boxer Audit Hardening (F1–F9)

**Input**: [Design documents](./) — spec.md, plan.md (D-01…D-15), research.md (R1–R12), data-model.md, quickstart.md, contracts/{dependency-validation,error-and-config-contracts,proposal-lifecycle-contracts}.md
**Branch**: `003-boxer-hardening` | **Governing freeze**: triage-log.md §「Tasks dispatch 输入冻结版 v2.0」(C-0…C-12) — every task below cites its ledger origin; no deliverable outside the frozen list was invented (see §Coverage Ledger).

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/, quickstart.md.

**Tests**: INCLUDED and MANDATORY — spec NFR-001 requires layered tests for every hardened behavior; the frozen v2.0 list additionally mandates guard/probe/audit deliverables. TDD ordering note: tasks marked **RED-first** must be authored and observed failing against pre-hardening code before the matching implementation task lands (template rule). Guard/replay tasks that pin *already-shipped* defenses are expected GREEN immediately — their value is regression detection for later changes; each says which kind it is.

**Organization**: Tasks grouped by user story per spec.md priorities (US1–US3 P1, US4 P2, US5–US8 P3), enabling independent implementation/testing of each story. Delivery verdict is exclusively `make test` all-green in the container (Constitution Principle I / SC-010); a host-side pytest run is never evidence.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: US1–US8 map to spec.md user stories; Setup/Foundational/Polish carry no story label
- Every task lists **出处** (spec FR/SC #, plan D-decision #, contract §, frozen v2.0 C-item / ledger register item) and **验收** (acceptance criteria). Refusal-path tests assert the machine-matchable error code from contracts/error-and-config-contracts.md §1 **verbatim** — names are binding (frozen #4/A9; no re-derivation allowed).
- Dual-backend rule: every behavior test is parametrized over `tests/conftest.py::backend` (local + sqlite); observable divergence = defect (NFR-004, restated in plan coverage map row NFR-004).

## Path Conventions

Single-project layout at repo root (plan §Project Structure): implementation under `src/mcp_skills/`, tests layered `tests/unit/` · `tests/integration/` · `tests/e2e/` (real uvicorn over real ports, `/mcp` + `/sse` via the real SDK client using the `tests/_e2eutil.py` pattern; transport never mocked — Constitution I).

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: The repository already exists; no scaffolding is needed. The single setup deliverable is the frozen baseline gate that must pass before any other phase begins.

- [x] T001 Frozen-baseline declaration + C-0 self-check gate — run and record at implement kickoff: `grep -rnF '\"' specs/003-boxer-hardening/contracts/*.md` MUST return zero hits; non-zero means the RQ-1/RQ-2 micro-pass is not landed → **halt and report to orchestrator, do NOT self-clean or work around**. Additionally: any citation of proposal-lifecycle-contracts.md §5 in code comments/tasks/tests MUST carry the FR-009 marking qualification sentence verbatim — "the early return gates retention-based pruning only; the FR-009 expired-marking duty (§2/§6) applies regardless of retention knobs" (C-0 citation rule).
  - 出处: frozen v2.0 C-0 (triage-log.md L438); RQ micro-pass commit `eb237f0` (hyperdrive-state.md RQ line); acceptance conditions at triage-log.md r5 §验收四条.
  - 验收: self-check command output recorded in the implement run notes; zero grep hits confirmed; lifecycle-§5 citation rule acknowledged for all downstream tasks referencing retention defaults (notably T023, T035).

---

## Phase 2: Foundational (Blocking Prerequisites) — NFR-002 defense-guard matrix closure

**Purpose**: Close the five gap/partial rows of the plan §NFR-002 guard coverage matrix (frozen #5 / A-table item 5 carry-forward; frozen v2.0 C-5: "逐項 named") BEFORE story work begins, so every subsequent change is regression-guarded and the final `make test` gate can fail delivery on any defense regression (NFR-002). These guards pin shipped behavior; except where noted they are GREEN-first by nature.

**⚠️ CRITICAL**: No user-story implementation lands until this phase's guard suite exists — it is the regression net for all story work and the SC-010 final gate.

- [x] T002 [P] MO3 gap 1/5 — constant-time auth property spy: create `tests/unit/test_defense_guards.py` (new module) with a unit spy test pinning `_authorized` through `hmac.compare_digest`: monkeypatch-capture both byte strings passed to the comparison in web.py's auth path, so a future `==` regression turns the suite red. Behavior coverage already exists (test_boxer_fixes.py L23–49; e2e/test_sse.py L84–97); only the constant-time *property* was unasserted.
  - 出处: plan §NFR-002 matrix row "HTTP fail-closed auth + constant-time comparison" (verdict *Missing guard (property)*, action cell); research.md R5; spec NFR-002 defense #3; frozen v2.0 C-5 item 1.
  - 验收: unit test captures `hmac.compare_digest` invocation with both candidate bytes under a wrong-token and right-token scenario; GREEN on arrival (pins shipped behavior); mutation `compare_digest`→`==` makes it RED (defense-regression detection).

- [x] T003 uuid4 proposal-id guard — append to `tests/unit/test_defense_guards.py`: unit guard asserting the proposal-id shape `prop-\d{8}-\d{6}-[0-9a-f]{12}` exactly as pinned in the plan matrix row (service.py `new_proposal_id` L45–53), uniqueness over a same-frozen-second batch (freeze the time source), and that the suffix decodes as 12-hex. No test referenced uuid at all at plan time (grep empty).
  - 出处: plan §NFR-002 matrix row "uuid4 proposal ids" (verdict *Missing*, action cell text consumed verbatim); spec NFR-002 defense #5; frozen v2.0 C-5 item 3.
  - 验收: shape regex + uniqueness-under-frozen-clock + hex-decode assertions all GREEN on arrival; any id-format drift turns the suite red.

- [x] T004 difflib shim branch pin — append to `tests/unit/test_defense_guards.py`: unit test asserting `unified_diff` output correctness (store/diff.py) AND branch-pinning capture of the kwargs actually passed to `difflib.unified_diff` under both signature shapes (monkeypatch), so the py3.14 shim (`n`/`context` kwarg, diff.py L19–27) cannot silently rot on either Python (NFR-002; host/dev on 3.14, container base python:3.12-slim per plan §Technical Context).
  - 出处: plan §NFR-002 matrix row "py3.14 difflib shim" (verdict *Missing*); research.md R5; spec NFR-002 defense #7; frozen v2.0 C-5 item 4.
  - 验收: both kwarg-shape branches exercised via capture; output-equality assertions pass on container Python and host dev Python alike.

- [x] T005 [P] MO3 gap 4/5 — cell-escaping injection payload across BOTH formatters: extend `tests/unit/test_review_regressions.py` with a parameterized guard covering the index `_cell` escaping (store/index.py L117–130) AND the history-table formatter `_md_cell` (server.py L64–76), including payload `x\n| INJECTION | row |`. Current coverage is partial: only the index cap-pressure surface is asserted (test_review_regressions.py L151–176).
  - 出处: plan §NFR-002 matrix row "index/history cell escaping" (verdict *Partial*, action cell); spec NFR-002 defense #2; frozen v2.0 C-5 item 5 (`_cell`/`_md_cell`).
  - 验收: both formatters reject containment-breaking payloads via parameterized cases; GREEN on arrival; weakening either escape turns it red.

- [x] T006 [P] MO3 gap 5/5 — sqlite pragma + transaction rollback atomicity: create `tests/integration/test_sqlite_txn_atomicity.py`: (a) pragma assertions on a fresh sqlite db (`journal_mode==wal`, busy_timeout set; sqlite.py L76–80); (b) injected mid-apply failure ⇒ rollback leaves zero partial rows across skills/versions/audit and sibling statuses untouched. Doubles as the SC-006 parity anchor per plan matrix action cell — US3 task T027 extends this family with audit-store end-state assertions on both backends.
  - 出处: plan §NFR-002 matrix row "sqlite BEGIN IMMEDIATE single-transaction apply + WAL/busy_timeout" (verdict *Missing*, action cells a+b); spec NFR-002 defense #4; frozen v2.0 C-5 item 2; cross-ref lifecycle-contracts.md §4 Atomic-batch row.
  - 验收: both assertion families GREEN on arrival; any partial-write leak under injected failure turns it red (dual-backend where applicable — the pragma leg is sqlite-specific by defense definition).

**Checkpoint**: Foundation ready — guard net in place; user-story implementation can now begin (stories themselves are independent of each other except as noted in Dependencies).

---

## Phase 3: User Story 1 - Delete protection that holds end-to-end (Priority: P1) 🎯 MVP [F1, F2]

**Goal**: apply-time delete-protection re-verification with persisted force consent and fail-closed dependent recomputation; propose+apply dependency-existence validation; FR-023 grandfathering of legacy dangling edges with warning + named repair surface (FR-001/002/003/004/023).

**Independent Test** (spec US1): reproduce the F1 attack sequence and the F2 typo sequence in both backends — both fail closed with specified errors and zero unintended writes while ordinary deletes still succeed; plus the FR-023 preservation path (scenario 6) end-to-end including the named surface.

### Tests for User Story 1 (RED-first against pre-hardening code unless noted)

- [x] T007 [US1] [P] Integration tests — propose-time existence validation (checkpoint C1 / FR-003): F2 typo replay (`depends_on:["typo-ed-nonexistent-id"]` → `VALIDATION_ERROR` listing the offending ids, nothing stored); entry-level comparison semantics cases per contracts/dependency-validation.md §2 — representation-change smuggling rejected, reorder/dedup/quoting changes launder nothing, a new unresolvable entry alongside preserved base entries is refused. File: `tests/integration/test_propose_dependency_existence.py`. Dual-backend (NFR-004).
  - 出处: spec FR-003/SC-001(F2 trigger)/US1-s4; plan D-03, coverage-map FR-003 row; contracts/dependency-validation.md §1-C1/§2/§3; research.md R3; boxer-findings F2.
  - 验收: each seeded refusal names offending ids via `VALIDATION_ERROR`; zero proposal records stored on rejection; exemption cases pass only under entry-level口径 (whole-document-byte or list-serialization comparisons would misbehave — those are explicitly NOT the comparison, §2 item 3).

- [x] T008 [US1] [P] Integration tests — apply-time revalidation + disappearance anchor (checkpoint C2 / FR-004 / SC-013): a pending create whose declared dependency existed at propose time but was deleted before apply is refused with `DEPENDENCY_UNRESOLVED` naming the missing id; zero writes (no partial skill creation, no silent dropping of stale entries — A2 whole-proposal refusal). File: `tests/integration/test_apply_revalidation_disappearance.py`. Dual-backend.
  - 出处: spec FR-004/SC-013 (incl. falsifiability clause)/US1-s5; plan D-03/D-04 item 3, coverage-map FR-004 row; contracts/dependency-validation.md §1-C2 + error catalog §1.1 `DEPENDENCY_UNRESOLVED` row (single shared identifier); frozen #4 (R2-M3/MO2/R3-F01 resolve here, not split).
  - 验收: refusal code `DEPENDENCY_UNRESOLVED` verbatim; missing id named in message; store byte-identical after refused apply.

- [x] T009 [US1] [P] Integration tests — SC-011 fail-closed unparseable-dependent closure, BOTH recomputation paths (FR-001/FR-002 identical semantics): seed a stored skill whose frontmatter fails strict parse AND which declares `depends_on` on the delete target; path A = ordinary (unforced) dependent scan → apply refuses with `DEPENDENCY_REQUIRED` naming it; path B = forced-delete companion-coverage computation → likewise fail closed naming it rather than proceeding on a possibly undercounted set. Detection must not rely on exceptions alone (`split_markdown` degrades corrupt YAML to `fm={}` silently, skill.py L96–103). File: `tests/integration/test_failclosed_dependent_scan.py`. Dual-backend — both backends refuse and name the unparseable candidate.
  - 出处: spec FR-001/FR-002 (identical-semantics binding clause)/SC-011 (falsifiability: silent-skip ⇒ red); plan D-14/D-13, coverage-map FR-001/FR-002 rows; contracts/dependency-validation.md §4 + error catalog §1.2 bullet 3; triage r2 M5/R2-M1 closure text.
  - 验收: both paths refuse with the unparseable skill named; zero writes on refusal; test is the designated mutation target for removal-probe (f) in T058.

- [x] T010 [US1] [P] Integration tests — persisted force consent + companion coverage (checkpoint C4 / FR-002): US1-s1 F1 window replay (pending delete `b` created with no dependents → create `c-skill depends_on:[b]` applied mid-window → apply(delete b) refused `DEPENDENCY_REQUIRED` listing `c-skill`, `b` remains active); US1-s2 (no recorded marker ⇒ refuse; textual insistence in chat/reason never substitutes — Edge "Force consent persistence" L148, marker survives store round-trips AND server restarts via the extras channel: data-model.md §1 rows `forced` / `companion_proposal_ids`); US1-s3 forced-delete happy path = 002 behavior preserved; mid-flight discard/expire variant (companion no longer live-pending ⇒ refuse naming each uncovered dependent, nothing deleted). File: `tests/integration/test_force_consent_companion_coverage.py`. Dual-backend.
  - 出处: spec FR-002/US1-s1–s3 + Edge L148; plan D-13/D-04 items 6–7; contracts/dependency-validation.md §1-C4 (live-pending ≡ recorded status exactly `"pending"`, lifecycle-contracts.md §1); data-model.md §1 Proposal additions rows.
  - 验收: marker absence ⇒ not-forced regardless of reason text; coverage evaluated per dependent id via `companion_proposal_ids`; uncovered dependents each named in refusal; zero writes on refusal.

- [x] T011 [US1] [P] Integration tests — FR-023 preservation full sequence (SC-012 / US1-s6), both backends end-to-end: seed stored base carrying `depends_on:[ghost]` → propose byte-identical-preserving update succeeds with non-blocking warning listing `ghost` shown with diff → apply passes via stored-base exemption and skill remains functional/readable → the named machine-readable surface (`search_skills` response, per-skill field `unresolved_legacy_dependencies`, key present **iff** non-empty) exposes the surviving edge; plus quickstart §3 step 5: adding a NEW unresolvable entry alongside `[ghost]` is refused (absolutism holds while legacy edges survive). File: `tests/integration/test_legacy_edge_grandfathering.py`. NFR-004 equivalence on both backends.
  - 出处: spec FR-023/SC-012 (falsifiability: removing exemption/warning/surfacing ⇒ red)/US1-s6; plan D-03/D-04 item 5 (named surface, derived-on-read), coverage-map FR-023 row; contracts/dependency-validation.md §2–§3 + §6 (presence rule + boundary pin); frozen #13 alignment (surface name is canonical).
  - 验收: warning lists EACH unresolved legacy id; exemption applies only to entries byte-identically present in parsed base (§2); surface field content = extractable declared ids of current stored content that don't resolve.

- [x] T012 [US1] [P] Integration tests — D-08 rollback dependency-family wiring: ACTION_ROLLBACK joins C1/C2 with exemption base = entries present in the CURRENT stored base; propose-time structural parse defect on the archived version's `depends_on` ⇒ `VALIDATION_ERROR` naming the structural defect, proposal NOT stored (code choice pinned, non-discretionary — catalog §1.2 fifth placement bullet); apply-time unresolvable id ⇒ `DEPENDENCY_UNRESOLVED` with repair-path guidance (update with repaired content, or recreate the target dep skill). Side-effect regression: today's uncaught `extract_depends_on` raise inside `_propose_rollback` no longer escapes as INTERNAL_ERROR. File: `tests/integration/test_rollback_dependency_wiring.py`. Dual-backend.
  - 出处: plan D-08 (OQ-007 resolution; grounded in FR-023 L210 absolutism "by any path"); contracts/error-and-config-contracts.md §1.2 bullet 5 (VALIDATION_ERROR pin + rationale); spec FR-023/FR-004; research.md R12.
  - 验收: both stages refuse per pinned code placement rules; repair-path guidance text present in apply refusal message; no INTERNAL_ERROR from structural defects on this path.

- [x] T013 [US1] [P] e2e — one FR-023 surface round-trip over the real wire: query `search_skills` through the real SDK client (transport never mocked) and assert the per-skill `unresolved_legacy_dependencies` field per the conditional-presence rule, closing plan §Testing-strategy item 1's "one FR-023 surface round-trip" clause. File: `tests/e2e/test_legacy_surface_e2e.py`, extending `tests/_e2eutil.py` patterns (`http_server`, real SDK client).
  - 出处: plan §Testing strategy item 1 (e2e layer list) + coverage-map FR-023 row (NFR-004 equivalence); contracts/dependency-validation.md §6.
  - 验收: wire-level field presence/content assertions pass; no transport mocking anywhere in the task's code path.

- [x] T014 [US1] [P] SC-002 legacy-test rewrite (frozen #6 / H1 — the ONE named affected test): rewrite `test_dependencies_are_scope_local` @ tests/integration/test_dependency_guard.py L133–148 per plan §SC-002 named-list handling: positive half seeds skill `b` in BOTH scopes so project-scope `a` depends on a resolvable project-local `b`, then deleting **global** `b` remains unblocked (dependent scan is scope-local); negative half asserts cross-scope dangling create now fails `VALIDATION_ERROR` naming the id. The reversal rationale is recorded as a deliverable in §SC-002 Legacy-Test Register below this file (C-10a standing rule: any modified legacy test lists its reversal rationale here — this tasks.md IS the register). RED-first for the negative half; positive half GREEN before and after.
  - 出处: spec SC-002 (named-exception + "MUST be listed with the reversal rationale in the tasks deliverables") / Edge Case L149 first option; plan §SC-002 named list (+ pre-drafted reversal-rationale paragraph, consumed verbatim into the register below); frozen v1.0 #6 + A-table item 6; triage r1 H1 verdict.
  - 验收: rewritten test green under hardening; scope-locality intent preserved (not relaxed); reversal rationale present in §SC-002 register; all other `depends_on=[...]` seeds (plan §SC-002 audit: the remaining sites) stay untouched and green — verified by the T062 gate run.

### Implementation for User Story 1

- [x] T015 [US1] Implement entry-level comparison + FR-003 propose-time existence validation in `src/mcp_skills/service.py`: wire at the `_propose_create` L345–354 / `_propose_simple` L389–403 choke points (plan coverage-map FR-003 row); every declared id must name an existing active skill in the same scope except §2/§3-exempt entries; violations ⇒ `VALIDATION_ERROR` listing offending ids, nothing stored. Comparison helper implements contracts/dependency-validation.md §2 exactly (parse both sides via `parse_depends_on_value`; per-entry exact string equality; fail-closed edge: unparseable base ⇒ empty exemption set).
  - 出处: spec FR-003/FR-023; plan D-03, coverage-map FR-003 row; contracts/dependency-validation.md §1-C1/§2/§3; research.md R3. (Depends on T007 red.)
  - 验收: no proposal stored on violation; exemption decisions match §2 falsifiable consequences (smuggling rejected).

- [x] T016 [US1] Implement FR-004 apply-time revalidation in `src/mcp_skills/service.py::_do_apply` CREATE/UPDATE branches (refactor points L686–716 per plan coverage-map FR-004 row: validate inside the serialization boundary BEFORE any put_skill/history/audit write): same existence rule recomputed against current store state, base entries exempt via T015 helper; missing id ⇒ `DEPENDENCY_UNRESOLVED` naming it; zero writes (no partial creation, no silent dropping).
  - 出处: spec FR-004/A2; plan coverage-map FR-004 row + Constitution Check II row (check inside two-phase flow); contracts/dependency-validation.md §1-C2. (Depends on T015; RED-first via T008.)
  - 验收: store byte-identical after refusal; code string verbatim from error catalog §1.1.

- [x] T017 [US1] Implement FR-001/D-13 ACTION_DELETE rework in `src/mcp_skills/service.py::_do_apply` DELETE branch (refactor point L735–747: insert recomputation after base check L737, before `archive_skill` L743 — plan coverage-map FR-001 row): recompute active dependents inside the boundary; D-14 fail-closed strict parse probe of raw stored content (independent of `extract_depends_on`; treat probe failures AND extraction raises alike as *potentially dependent*, skill.py L96–103 silent-degradation rationale); if dependents exist and proposal lacks recorded `forced` marker ⇒ `DEPENDENCY_REQUIRED` listing them; forced path verifies per-dependent coverage by applied or live-pending companions from `companion_proposal_ids` (D-13), uncovered ⇒ refuse naming each. Persist the markers: `_propose_delete` records `"forced": true` and `companion_proposal_ids` via the existing extras channel — data-model.md §1 rows `forced` (bool, absent ⇒ not forced) / `companion_proposal_ids` (list[str]). Zero writes on every refusal; zero-write discipline per contracts/dependency-validation.md §7.
  - 出处: spec FR-001/FR-002 (+identical-semantics clause); plan D-13/D-14/D-04 items 6–7, coverage-map FR-001/FR-002 rows; contracts/dependency-validation.md §1-C3/C4/§4/§7; data-model.md §1; A9 ledger items 6–7. (Depends on T015/T016 boundary primitives; RED-first via T009/T010.)
  - 验收: both paths (ordinary + forced) fail closed naming unparseable candidates identically; marker never inferred from free text (Edge L148); 002 happy path preserved (T010 s3 green).

- [x] T018 [US1] Implement FR-023 warning obligation + named repair surface in `src/mcp_skills/service.py`: propose emits a NON-BLOCKING warning listing EACH unresolved legacy id under existing warning semantics (shown with diff); compute the per-skill field `unresolved_legacy_dependencies` for the `search_skills` tool response — derived-on-read from parsed stored content, key present iff non-empty, service-layer computation ⇒ identical on both backends for free (NFR-004; Constitution III safe: no new persisted state, index untouched). Surface boundary per contracts/dependency-validation.md §6 pin: extractable declared ids only; parse-failed skills contribute nothing here (they are named by delete-side refusals instead).
  - 出处: spec FR-023/US1-s6/SC-012 surfacing obligation; plan D-04 item 5 + coverage-map FR-023 row; contracts/dependency-validation.md §3 triple obligation (items 2–3) / §6; A9 ledger item 5. (Depends on T015.)
  - 验收: surface equivalence across backends asserted via the shared service path; conditional-presence rule holds (empty ⇒ key absent).

- [x] T019 [US1] Implement D-08 rollback wiring in `src/mcp_skills/service.py` (`_propose_rollback` L429–456 + ACTION_ROLLBACK apply branch): join the C1/C2 dependency family with current-stored-base-relative exemption and repair-path guidance; remove today's uncaught `extract_depends_on` raise as a side effect (plan D-08 side-effect clause); structural parse defect at propose ⇒ `VALIDATION_ERROR` naming the defect per error catalog §1.2 bullet 5 (pinned, not discretionary).
  - 出处: plan D-08/OQ-007; contracts/error-and-config-contracts.md §1.2 bullet 5 + §1.1 rows; research.md R12; spec FR-023 absolutism L210. (Depends on T015/T016.)
  - 验收: rollback propose+apply refusals carry pinned codes; MOVE stays untouched this batch (qualification below, Notes P-C).

- [x] T020 [US1] FR-001 documentation duty — operator-facing statement that delete-protection recomputation FAILS CLOSED naming unparseable stored skills (documentation duty attached to the fail-closed path, not an exemption permitting exclusion), shipped in the same delivery as D-14; same delivery documents the surface split: `unresolved_legacy_dependencies` lists extractable declared ids only, parse-failed skills are named by delete-side refusals, never surfaced. Surfaces: `docs/design.md` operator section (+ README where it enumerates dependency behavior).
  - 出处: spec FR-001 doc duty sentence; contracts/dependency-validation.md §4 final bullet + §6 boundary pin; contracts/error-and-config-contracts.md §4 items 1(enumerated-surface discipline)/5 (doc-duty parallel clause, frozen P-F(ii)); plan coverage-map FR-001 row ("operator-doc assertion").
  - 验收: statements present on enumerated surfaces; grep-style verification rides the T062 gate.

**Checkpoint**: US1 complete — delete protection holds end-to-end; dependency graph is a verified edge at both phases; legacy edges grandfathered + surfaced. Independently testable via spec-US1 Independent Test + quickstart §2 (F1/F2 rows) and §3 walk.

---

## Phase 4: User Story 2 - Audit evidence that survives by default (Priority: P1) [F4]

**Goal**: retention defaults flip to unlimited (0), docs/comments describe real semantics, deviation declaration ships with knob docs, audit-loss window resolved to exactly one shipped state (FR-005–FR-008). Scope fixed by adoption decision: align code to the constitution; do NOT amend constitution text.

**Independent Test** (spec US2): default config + simulated elapsed time beyond former defaults + repeated GC ⇒ zero records pruned, everything retrievable; positive knob values resume established pruning; append-vs-GC concurrency is either provably loss-free or explicitly documented as an accepted window.

### Tests for User Story 2 (RED-first unless noted)

- [x] T021 [US2] [P] Integration tests — retention defaults: SC-003 zero-prune simulation on BOTH backends (audit records aged >30 days + terminal proposals aged >14 days, GC run many times ⇒ exactly 0 pruned, all historical records retrievable; time-simulation via record-timestamp manipulation in tests, NO clock-mocking of the store layer — lifecycle-contracts.md §5 "Zero-prune default proof" row) + US2-s2 (operator sets positive values ⇒ pruning resumes with established semantics; knobs preserved) + SC-001-F4 replay. File: `tests/integration/test_retention_defaults_gc.py`. Dual-backend.
  - 出处: spec FR-005/FR-006/SC-003/US2-s1–s2; plan D-12, coverage-map FR-005/006 rows; contracts/proposal-lifecycle-contracts.md §5 Defaults row + Zero-prune proof row; data-model.md §6 knob rows (defaults-change-only).
  - 验收: RED against pre-flip defaults (30/14 prune aged records today) ⇒ GREEN after T023; positive-value leg asserts unchanged pruning semantics.
  - Implement record (per-task agent, base HEAD 14e00a8): file landed with all three legs dual-backend via conftest `backend`. RED-first confirmed in-container against pre-flip defaults — both default-config legs fail on BOTH backends exactly as acceptance requires (`gc_expired_audit` round counts `[3, 0, 0, 0, 0]`; proposals likewise; F4 replay store-state mutated), positive-knob leg GREEN before the flip (explicit env values ⇒ default-independent). T023's config-only flip was applied **temporarily as a rehearsal only**: all 6 tests in-file pass in-container under it, then `src/mcp_skills/config.py` reverted (`git status --porcelain` empty for src/); the commit contains this test file plus this checkbox line only. C-0 citation rule honored — the module docstring's lifecycle §5 discussion carries the FR-009 marking qualifier verbatim. Follow-up finding routed, NOT fixed here: with defaults flipped, `tests/integration/test_crosscutting_gc.py::test_terminal_proposals_gc_after_keep_days` and `::test_audit_gc_after_keep_days` turn RED on both backends (both call GC with `service.config.*_keep_days`, observed 4 failed / 6 passed under the temp flip) — T023 must pin explicit positive knob values in those two legacy tests; recorded for orchestrator routing.

- [x] T022 [US2] [P] Doc-surface grep-style audit test — `tests/unit/test_retention_doc_surfaces.py`: assert no retention mismatch survives on the enumerated surfaces (service.py "never pruned" comment regions L31–34 + docstring L92–98; README.md env table ~L123/L127 + retention prose; docs/design.md §8 tables ~L543–547, lazy-expiry paragraph ~L168 — aligned to shipped GC-marking semantics per FR-009, review-log B5 row ~L742) and complete the inventory by re-grepping `"never pruned|30 days|14 days"` across product surfaces (enumerated-surface discipline + re-grep obligation). Closes US2-s3 mechanically (plan §Testing-strategy item 6: doc drift turns the gate red).
  - 出处: spec FR-007/SC-003-s3(US2-s3)/US2 acceptance #3; contracts/error-and-config-contracts.md §4 items 1–2; plan D-12 surface list + coverage-map FR-007 row ("grep-style audit test"); frozen v2.0 C coverage duty (enumerated surfaces re-grep).
  - 验收: RED until T024 lands; GREEN thereafter and stays a permanent gate member (drift detection).
  - Implement record (per-task agent, base HEAD 5c2f45e): module landed with 8 test functions covering both contract §4 duty families — N-legs (fixed-day/"never pruned" mismatch patterns absent from every enumerated surface) + P-legs (deviation declaration present in README/design knob docs per §4 item 2; defaults-to-unlimited semantics stated; unqualified audit-permanence claims require a knob qualifier). RED-first confirmed: full-checkout host run = all 8 fail with exact attribution; the codified global re-grep gate enumerates precisely the 9 stale sites (service.py L37/L100; README env table L139; design.md §8 row L544 + lazy-expiry L168 + B5 row L743; project-intro.html L369/L451 fixed-day claims + L725 HTML env-table default cell). In-container scoped evidence per Principle I: `podman build --format docker && podman run … pytest tests/unit/test_retention_doc_surfaces.py -o addopts=""` → **3 failed / 1 passed / 4 skipped-with-reason** (the delivery image ships only the Dockerfile COPY set, so docs/ legs skip with reason T050-style while README+service+global legs stay active and RED; py3.12 container ≡ py3.14 host attribution). Inventory-completion findings JOINED the assertion set beyond the contract enumeration (frozen re-grep duty): design.md L493 + project-intro.html L376/L455 unqualified audit-permanence claims, and the project-intro.html **HTML** env-var-table row (found via full `KEEP_DAYS` name sweep — markdown-only cell patterns miss HTML tables; **T024 worklist must include it**). ARCHIVE_KEEP_DAYS surfaces deliberately excluded from stale assertions (frozen default 180, prose matches shipped behavior). Falsification rehearsal: sandbox copy of the repo (/tmp/opencode/t022-sandbox) with faithful simulated T024-style alignment across all surfaces → module flips **8/8 GREEN** — assertion set proven satisfiable (one over-pinned per-locus locator was caught by this rehearsal and relaxed to a soft proximity check). Full-suite host sanity = 357 passed / 12 failed vs the 357/4 intermediate baseline: delta is exactly these 8 designed REDs, zero regressions elsewhere (host run non-evidential; container scoped run is the evidence). Follow-up ROUTED, not fixed here: the delivery image does not ship `docs/`·Makefile·Dockerfile, so the in-image gate cannot audit design.md/project-intro drift — candidate remedy (extend Dockerfile COPY set) lies outside T022's allowed surfaces → orchestrator routing. C-0 honored: RQ-1 qualifier quoted verbatim wherever knob-vs-marking interaction is surfaced (module docstring + lazy-expiry assertion message).

### Implementation for User Story 2

- [x] T023 [US2] Implement retention default flips in `src/mcp_skills/config.py` L109–110: `MCP_SKILLS_AUDIT_KEEP_DAYS` 30→0, `MCP_SKILLS_PROPOSAL_KEEP_DAYS` 14→0 (data-model.md §6 rows "default change only"; positive values keep existing semantics; GC honors `keep_days==0` early-return already on both backends — no GC logic change for the default path). Citation rule reminder (C-0): wherever this flip's interaction with FR-009 marking is documented/commented, quote the lifecycle §5 qualifier verbatim — "the early return gates retention-based pruning only; the FR-009 expired-marking duty (§2/§6) applies regardless of retention knobs" (this is exactly the FP-R2L1 trap the RQ micro-pass closed).
  - 出处: spec FR-005/FR-006; plan D-12, coverage-map FR-005/006 rows; contracts/proposal-lifecycle-contracts.md §5 Defaults row (post-RQ-1 text); data-model.md §6; frozen v1.0 #—(A9/D-12) + A-table item RQ-1 closure. (RED-first via T021.)
  - 验收: defaults read 0 under plain env; GC logic diff limited to nothing on the default path (marking duty verified in US4, not gated by this knob).
  - Implement record (per-task agent, base HEAD 219c0f6): config-only flip per task text — `src/mcp_skills/config.py` L109–110: `MCP_SKILLS_PROPOSAL_KEEP_DAYS` 14→**0**, `MCP_SKILLS_AUDIT_KEEP_DAYS` 30→**0**; nothing else touched under src/ or tests/. ARCHIVE default 180 deliberately untouched (data-model §6 covers only the two rows; T022 froze its prose as matching shipped behavior). GC default-path logic change = zero: `keep_days==0` early-return verified already present on both backends (`store/local.py::gc_expired_proposals/gc_expired_audit`, `store/sqlite.py` same pair) — no store file touched. C-0 honored at the flip site: comment block above the two knob lines quotes the lifecycle §5 qualifier verbatim — "the early return gates retention-based pruning only; the FR-009 expired-marking duty (§2/§6) applies regardless of retention knobs"; wording vetted against T022's stale-pattern families (no `never prun*` / fixed-day literals introduced; config.py sits outside the global re-grep `scan_files` set — full-run evidence below confirms zero new violation sites). Acceptance both legs evidenced in-container: (1) plain-env defaults read 0 — clean-env container check asserts no ambient KEEP_DAYS vars then reads `load_config()` → audit=0 / proposal=0; (2) GC default-path diff empty (the only changed src file is config.py itself). RED-first flip confirmed: T021 module (`tests/integration/test_retention_defaults_gc.py`) all 6 GREEN in-container post-flip — the 4 seeded reds (both default-config legs × dual backend) failed pre-flip per the T021 record; the positive-knob leg stayed green through the transition as designed. Full-suite container reconciliation at this commit's tree (`podman build` + `pytest tests -o addopts=""` in-image): **7 failed / 358 passed / 4 skipped (≈7.6 s)**. Delta vs the expected intermediate state = exactly {T021's 4 seeds → GREEN} ∪ {the routed follow-up below turning RED}; zero other regressions; T022 audit module remains RED by design with its in-image attribution unchanged (3 failed — service.py claim / README surface / global re-grep, offending sites still only the enumerated stale ones `README.md:139` + `service.py:37/L100`; 1 passed + 4 reason-carrying skips for docs legs absent from the delivery-image COPY set; full GREEN belongs to T024). Routed follow-up (HALT-free, re-confirms T021's routing with container evidence): `tests/integration/test_crosscutting_gc.py::test_terminal_proposals_gc_after_keep_days[local-backend|sqlite-backend]` and `::test_audit_gc_after_keep_days[local-backend|sqlite-backend]` now fail on both backends — both call GC with `service.config.*_keep_days`, so the new 0 defaults trip the early-return (`assert removed == N` sees 0). NOT covered by T023's task text/验收 → not fixed here per scope discipline; follow-up must pin explicit positive knob values on these two legacy tests (and refresh their stale "default 14"/"default 30" docstring claims — same file joins the retention-surface inventory for whoever owns that routing). Standing-rule note: neither test is a `depends_on` seed site, so §SC-002 Legacy-Test Register stays at exactly one entry; whichever task lands the pinning should follow standing rule 1's register/halt-report discipline as routed.

- [x] T024 [US2] FR-007 doc/comment alignment + deviation declaration — correct every enumerated retention surface listed in T022's 出处 (service.py comment regions, README env table + prose, design.md §8 tables / lazy-expiry paragraph L168 / review-log B5 row) to state: retention is knob-controlled and defaults to unlimited; the positive-retention deviation declaration (setting a positive value knowingly deviates from Constitution Principle II's permanent-retention guarantee = explicit operator decision) ships WITH the knob documentation itself. No constitution text change.
  - 出处: spec FR-007 (+adoption scope sentence); plan D-12 surface list; contracts/error-and-config-contracts.md §4 items 1–2 + contracts/proposal-lifecycle-contracts.md §5 Deviation-declaration row; triage r1 M3 verdict. (Depends on T023.)
  - 验收: T022 audit test flips GREEN; deviation declaration present in knob docs.
  - Implement record (per-task agent, base HEAD 967e31c; routed addendum commit `30edca9` landed first per orchestrator recommendation): FR-007 alignment applied across every enumerated surface AND the T022 inventory-completion sites — replica pattern sweep of all 7 re-grep scan files + unqualified-permanence check post-edit → **zero violations**. Sites corrected: (1) `service.py` L35–38 comment block above `META_MAX_BYTES` and the `_enforce_meta` docstring rewritten from "never pruned" claims to knob-controlled / defaults-to-unlimited semantics with the positive-value-is-explicit-operator-decision clause (symbol anchors intact per T022's locator design); (2) README env table — PROPOSAL row default cell `14`→`0` + "( \`0\` = unlimited)" annotation, the missing AUDIT_KEEP_DAYS row added adjacent to it (T022 recorded that under-documentation FOR T024), and a single-line retention paragraph inside the `## Environment variables` section carrying the contract §4 item 2 deviation declaration ("setting a positive retention value knowingly deviates from Constitution Principle II's permanent-retention guarantee and constitutes an explicit operator decision") + defaults-unlimited statement + verbatim C-0 qualifier citation; (3) docs/design.md — lazy-expiry B5 bullet rewritten to knob-controlled / 默認 \`0\` = 不限 with FR-009-aligned wording + verbatim C-0 citation (single-non-table-prose-line-before-§8 uniqueness preserved; zero_unlimited/STALE checks re-verified), §8 table PROPOSAL row `14`→`0` + new AUDIT row, post-table deviation-declaration paragraph (same contract semantics; constitution text untouched per task text; C-0 citation included), review-log B5 row refreshed to knob/default-\`0\` phrasing (aligned_ok tri-satisfied: 不限 / 默認 \`0\` / knob); §5 flow-constraint line's unqualified「審計鏈（proposal 永久保存 …）」claim replaced with retention-knob-qualified wording; (4) docs/project-intro.html — fixed-day bullet (old L369) + retention-card row (old L451) rewritten to knob/default-unlimited phrasing (also serving the proximity P-leg at two more loci), audit-chain card「提案文件永久保留」and escape-hatch callout「审计链永久存在」unqualified permanence claims replaced with qualified statements, HTML env-table PROPOSAL row default cell `14`→`0` + missing AUDIT row added (T022: MUST be in the T024 worklist — markdown-only patterns miss HTML cells; found by the knob-name sweep). ARCHIVE_KEEP_DAYS surfaces untouched everywhere (frozen default 180 per T022/T023 records); config.py flip-site C-0 comment block frozen per T023 record — not touched; docs/speckit-workflow-design.md not touched (user-side edits in progress). Evidence (Principle I): container-scoped acceptance `podman build --format docker -t mcp-skills . && podman run --rm --entrypoint python3 mcp-skills pytest tests/unit/test_retention_doc_surfaces.py … -o addopts=""` → **in-image 0 failed**: the three in-image reds (service.py claims / README surface / global re-grep) flip GREEN together with the unqualified-permanence leg; the 4 reason-carrying skips are exactly the docs legs absent from the delivery-image COPY set (T022 composition-gap analysis — by design); host full-checkout run flips the module **8/8 GREEN** with docs legs active there (non-evidential sanity only). Full-suite in-image reconciliation at this commit's tree: **0 failed / 365 passed / 4 skipped** vs the T023-record baseline (7F/358P/4S) — delta exactly {T022 in-image reds ×3 → GREEN} ∪ {routed crosscutting-GC reds ×4 → GREEN}, zero regressions elsewhere; host full-suite sanity 369 passed / 0 failed (non-evidential). Routed addendum (separate commit `30edca9`, orchestrator routing from the T021/T023 implement records — fix of the flip's own breakage, NOT a Frozen v2.0 boundary crossing): \`tests/integration/test_crosscutting_gc.py::test_terminal_proposals_gc_after_keep_days\` and \`::test_audit_gc_after_keep_days\` now pin EXPLICIT positive knob values via env (make_config with \`MCP_SKILLS_PROPOSAL_KEEP_DAYS="14"\` / \`MCP_SKILLS_AUDIT_KEEP_DAYS="30"\` — the T021 module positive-knob-leg pattern; kind taken from conftest::backend so dual-backend parametrization rides NFR-004), each test asserting its pinned config value verbatim (knob-preservation check mirroring T021) and the stale "(default 14)/(default 30)" docstring/comment claims refreshed in-file. Pinning rationale recorded here per routing: both legs verify that POSITIVE retention resumes established age-cutoff pruning — semantics orthogonal to whatever the shipped default happens to be — so env-pinning positive values (aging thresholds 20d/40d unchanged against the same 14/30 cutoffs) preserves each test's original intent while making it default-independent by construction. Both tests × both backends GREEN in-container (scoped run above; they were RED pre-fix per the T023 record). Neither test is a \`depends_on\` seed site → §SC-002 Legacy-Test Register stays at exactly one entry (standing-rule 1 audit: plan-classified NOT encoding the superseded allowance — register untouched by design). Constitution self-check: no constitution text changed; deviation declaration ships WITH the knob docs on every shipped retention surface (README env section + design.md §8 in-image-active leg proven); append-only/two-phase principles uninvolved — doc/comment alignment only.

- [ ] T025 [US2] FR-008/SC-005 audit-loss-window resolution per A5 decision rule — implement the concurrency leg first: `tests/integration/test_audit_gc_concurrency.py` demonstrates append-vs-GC-rewrite serialization (appends take the scope lock during local GC rewrite) deadlock-free ⇒ ship **State A** (zero loss, test-proven); if the test cannot prove deadlock-free ⇒ fall back to **State B**: declare the accepted-loss window in operator docs + the `gc_expired_audit` module docstring (local.py L551–563 region already documents today's window), plus an assertion test checking the declaration exists. Exactly one shipped state — never neither, undocumented middle ships 0 times; with defaults now 0 any loss window is opt-in-only.
  - 出处: spec FR-008/SC-005/A5 + US2 acceptance #4; plan D-12 A5 rule verbatim; contracts/proposal-lifecycle-contracts.md §5 "Audit-loss window" row (State A/B two-state contract); data-model.md §3 Audit-record row. (Depends on T024 for shared doc surfaces.)
  - 验收: exactly one state demonstrably shipped at the gate run; SC-005 assertion recorded in implement notes. State-A efficacy gate (triage-r6 · boxer-check-tasks r1 F1-③): a deadlock-free/loss-free claim (State A) requires an IN-TEST contention-occurrence assertion — e.g., counter/barrier proof that appends were actually attempted while the GC rewrite window was open; without it, ONLY State B may ship. No skip/skipif markers on this module.

---

## Phase 5: User Story 3 - A failed apply never destroys my other pending proposals (Priority: P1) [F5]

**Goal**: sibling-invalidation ordering fix — invalidation only after a successful apply, atomically with the applied-status transition as one all-or-nothing batch, identical observable behavior on both backends; audit record coupled into that batch (FR-011 + frozen P-A).

**Independent Test** (spec US3): two pending updates u1/u2 for one skill; invalidate u1's base; apply(u1) fails ⇒ u1 still pending, u2 byte-identical on both backends; rebased retry succeeds cleanly.

### Tests for User Story 3 (RED-first against pre-hardening code)

- [ ] T026 [US3] [P] Integration tests — SC-006 core family: failure isolation with sibling pendings present — apply of one fails (`PROPOSAL_STALE` or any other error) ⇒ every OTHER proposal's stored state byte-identical before/after on BOTH backends (u1/u2 stale-base F5 replay per quickstart §2 row); success path ⇒ invalidations + applied-status land as ONE all-or-nothing batch, no torn state where some siblings are invalidated but the applied status is not (Edge "Partial sibling batches" L152); corrected retry succeeds cleanly. File: `tests/integration/test_sibling_invalidation_batch.py`. Dual-backend — 100% of trials.
  - 出处: spec FR-011/SC-006/US3-s1–s2 + Edge L152; plan D-02, coverage-map FR-011 row; contracts/proposal-lifecycle-contracts.md §4 Ordering/Failure-isolation rows (unconditional trigger for all six actions preserved — empty list = triggered no-op); boxer-findings F5.
  - 验收: byte-identity assertions cover status AND content fields of sibling records; RED today on local (invalidation lands pre-outcome) ⇒ GREEN after T028/T029.

- [ ] T027 [US3] C-2 audit-store end-state assertion family — extend `tests/integration/test_sibling_invalidation_batch.py`: fault-injection tests assert the END STATE INCLUDING THE AUDIT STORE on both backends; pinned batch order **status-batch-then-audit**; OQ-006 worst-case assertion: a crash between status-flush and audit-append yields "apply landed without its audit row — recoverable from history/runs records", while "a recorded-but-not-landed commit can never occur". Pre-authoring check: confirm the order phrase is consistent in all three artifacts (contracts/proposal-lifecycle-contracts.md §4 Audit-coupling row / plan D-02 / research R2 fix-design) — all three must read `status-batch-then-audit`; drift ⇒ halt-report, do not self-edit.
  - 出处: frozen v2.0 C-2 + B-table P-A (Patch A义务); contracts/proposal-lifecycle-contracts.md §4 Audit-coupling row (binding sentence verbatim source incl. OQ-006 window extension); triage r4 FP-P1 verdict (status-batch-then-audit pinned for one-sided crash safety); plan D-02 consistency clause; quickstart §8 context.
  - 验收: both backends' fault-injection end-states assert audit-store contents explicitly; phantom-commit record impossible by assertion design.

### Implementation for User Story 3

- [ ] T028 [US3] Implement D-02 ordering fix in `src/mcp_skills/service.py::apply`: move the single `_invalidate_siblings` call site (today L667–668, before `_do_apply`) to AFTER `_do_apply(...)` returns successfully, still inside the same lock+transaction block; hoist per-branch `_write_audit` calls so one audit write happens post-invalidation and receives the real `invalidated` list (audit shape unchanged — action/version derivable from proposal+result); invariant preserved: every successful apply triggers invalidation unconditionally for all six actions, batched with applied-status.
  - 出处: spec FR-011; plan D-02 + coverage-map FR-011 row; research.md R2 (enumeration table + fix design); contracts/proposal-lifecycle-contracts.md §4 Ordering/Audit-coupling rows; triage r3-F5 evidence (call-site enumeration). (RED-first via T026/T027.)
  - 验收: failed applies write zero status changes anywhere; sqlite behavior unchanged (native BEGIN IMMEDIATE); six-action trigger invariant re-verified by the SC-001 replay family at T057.

- [ ] T029 [US3] Implement LocalFSBackend staged-commit `transaction()` override in `src/mcp_skills/store/local.py` (+ `store/base.py` interface touchpoint only if signature requires): buffer proposal-record mutations during the apply block; flush them sequentially UNDER THE ALREADY-HELD LOCKS at clean exit, per-file writes remaining temp+`os.replace` (Constitution III standard); any in-block failure ⇒ nothing flushed. The hoisted audit append is staged alongside proposal-status mutations and flushed in pinned order status-batch-then-audit (Audit-coupling row). Residual flush-phase prefix window remains FS-inherent — documented, OQ-006 (window disclosure extended to cover the audit row per Patch A sentence); it is unobservable to any API-level assertion. SQLite untouched (existing `transaction()` = single BEGIN IMMEDIATE, sqlite.py L102–129).
  - 出处: plan D-02/OQ-006 resolution (open-questions.jsonl OQ-006 chosen option); contracts/proposal-lifecycle-contracts.md §4 Atomic-batch + Audit-coupling rows; research.md R2 fix design ("staging confines new machinery to proposal-status writes"). (Depends on T028.)
  - 验收: local end-state under injected mid-block failure = byte-identical incl. audit store (T027 assertions GREEN); no torn batch observable at API level.

**Checkpoint**: US3 complete — apply failures are containment-safe on both backends; success batches atomic + audit-coupled. Independently testable via spec-US3 Independent Test.

---

## Phase 6: User Story 4 - Proposal storage stays bounded under proposal spam (Priority: P2) [F3]

**Goal**: per-scope pending cap with fail-before-store atomicity (`PENDING_CAP_REACHED`) + GC expired-marking past the pinned grace formula, both backends identical; D-15 scaled-cap verification. Applies to BOTH backends with identical behavior (spec FR block header).

**Independent Test** (spec US4): adversarial propose loop never applying is stopped at the configured limit with a capacity-family error at N+1, nothing beyond cap × max-proposal-size accumulates; a pending far past expiry+grace is reported expired by both backends after GC.

### Tests for User Story 4 (RED-first unless noted)

- [ ] T030 [US4] U-2 footprint-caliber pin (C-8 — MUST complete before the D-15 test in T031 is authored). Pin recorded here and governing all footprint assertions: **"measured store footprint" = total byte size of COMMITTED stored records representing unresolved proposals in the scope under test**, counted as — local backend: proposal-record JSON files under the scope root whose recorded `status` ∈ unresolved class (live-pending ∪ expired-marked-unpruned, per data-model.md §4 counting-class table); sqlite backend: `proposals` rows with status in the same class. **Temp-file/atomic-rename intermediates are explicitly NOT counted** (transient pre-commit artifacts replaced atomically under the lock.py atomic-write helpers; the bound targets committed stored state — analytical anchor spec A3 ≈ 50 MB/scope at defaults). **Assertion formula for the scaled-cap test**: `bytes(stored unresolved proposal records after the rejected N+1th propose) ≤ MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE(=3 in-test) × max_seeded_proposal_payload_bytes`, where payload bytes = largest content+diff seed used in the run; companion count-equality assertion (exactly cap committed records, zero extra) pairs with C-1 fail-before-store. Analytical anchor: quickstart.md §4 (cap×max-size). Adopted interpretation logged as OQ-011 (HYPERDRIVE auto-adoption; temp-exclusion rationale recorded there).
  - 出处: frozen v2.0 C-8 + B-table U-2 (route@tasks, "写 test 前钉死…口徑定義＋assertion 公式"); plan D-15 / coverage-map FR-010 row ("footprint bound (D-15)"); research.md R7; data-model.md §4 counting table.
  - 验收: definition + formula present and reviewed here BEFORE T031 authoring starts (ordering is an acceptance condition, not advisory).

- [ ] T031 [US4] Integration tests — SC-004 scaled-cap enforcement + footprint, both backends under env override `MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE=3` (quickstart §4 gated scenario): drive N+1 unapplied proposes ⇒ first 3 accepted, 4th rejected `PENDING_CAP_REACHED`; response field set EXACTLY `{ok:false, error:"PENDING_CAP_REACHED", message, scope, count, cap}` with optional `next` guidance pointing ONLY at real levers (discard old proposals; retention knobs) and the prohibited wrong-family fields (`eviction_candidates`, skill-merge suggestions) absent — copy fixtures byte-faithfully from contracts/error-and-config-contracts.md §1.1 row 1 (post-RQ-2 bytes; FP-R2L2 lesson); measured-footprint assertion per T030's pinned caliber; SC-001-F3 replay (propose loop stops exactly at limit). File: `tests/integration/test_pending_cap_enforcement.py`. Dual-backend.
  - 出处: spec FR-010/SC-004/A3 + US4-s1; plan D-01/D-15, coverage-map FR-010 row, frozen #7 (UV5 disposition); contracts/error-and-config-contracts.md §1.1 `PENDING_CAP_REACHED` row (Patch H field-set pin) / §3.1 knob row; data-model.md §6 row 1; quickstart §4. (Depends on T030 — caliber precedes authoring.)
  - 验收: N+1th rejection verbatim code + pinned shape; zero extra committed records beyond cap × max payload size (T030 formula); expired-marked-unpruned pendings keep counting toward the cap (data-model.md §4 row 2) asserted in interaction with T033.

- [ ] T032 [US4] [P] C-1 racing-propose cap guard tests — both backends: concurrent propose attempts pushing past cap N ⇒ **exactly N accepted, remainder rejected `PENDING_CAP_REACHED`, zero extra records stored** (the lifecycle §3 Guard-obligation clause verbatim); fail-before-store verification (no partial records from any rejected call); companion-set half-group rule — a forced-delete propose whose delete+companion set would exceed the cap stores NOTHING of the whole set (`existing_unresolved + len(new_set) > cap` ⇒ reject whole call; no-half-created-proposal-set invariant). Pairs with spec Edge Case L147 serialization-boundary enumeration (which explicitly lists pending-cap counting). File: `tests/integration/test_pending_cap_race_guards.py`. Dual-backend — the race harness runs concurrent proposers against the same temp store.
  - 出处: frozen v2.0 C-1; contracts/proposal-lifecycle-contracts.md §3 Atomic-unit rule + Guard-obligation row (frozen #1/#3 acceptance); plan D-01 / coverage-map FR-010 row ("UV-a guard race test (#1 tasks item)"); research.md R1; spec FR-010 fail-before-store sentence + Edge L147.
  - 验收: exactly-N invariant holds under concurrency on BOTH backends (local via scope flock across count+writes; sqlite via single BEGIN IMMEDIATE — the unresolved-count is computed INSIDE the boundary, never pre-computed outside); rejection stores nothing, including half companion sets. Harness efficacy proof required (triage-r6 · boxer-check-tasks r1 F1-①): barrier-synchronized trials — assert IN-TEST that concurrent propose attempts actually overlapped inside the count/insert window before end-state assertions are meaningful; a zero-overlap or serialized run FAILS, never passes. Record iteration/trial counts in implement notes. No skip/skipif markers permitted on this module.

- [ ] T033 [US4] [P] Integration tests — FR-009 expired marking + no-premature-reclaim, both backends: US4-s2 (seed a pending with `expires` older than the grace boundary ⇒ GC marks it `expired` — persisted status literal, identical vocabulary on both backends; formula binding per contracts/proposal-lifecycle-contracts.md §2: mark ⟺ `now > expires + G`, G=7d); US4-s3 (within-validity and in-grace pendings are NEVER marked/invalidated/pruned early by GC run for unrelated reasons); lazy apply-time `PROPOSAL_EXPIRED` refusal unchanged (existing behavior, lifecycle §2 row 3); marking fires under the SHIPPED DEFAULT retention knobs (0/0) — the keep_days==0 early-return gates pruning only (C-0 citation rule: quote the RQ-1 qualifier verbatim wherever this is asserted/documented); expired-marked-unpruned records keep counting toward the pending cap until pruned/discarded. File: `tests/integration/test_expired_proposal_marking.py`. Dual-backend.
  - 出处: spec FR-009/SC-004 tail ("pendings older than TTL + 7 days are reported expired by both backends after GC") / US4-s2–s3; plan D-06/OQ-008 resolution, coverage-map FR-009 row; contracts/proposal-lifecycle-contracts.md §2 rows (formula/never-reclaim/lazy-unchanged/pruning-eligibility) + §6 marking-independence pin; data-model.md §1.1 state machine + §4 counting table; A9 ledger item 4 ("expired" persisted literal — no sixth status string, lifecycle §1); research.md R9 honest-tension record (P-D: arithmetic is binding, do NOT re-litigate from FR-009/US4-s2 wording — see Notes).
  - 验收: marking observable as persisted `status=="expired"` on both backends under default knobs; grace-window boundary cases untouched; cap-accounting interaction asserted together with T031.

### Implementation for User Story 4

- [ ] T034 [US4] Implement FR-010 pending-cap enforcement + knob: register `MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE` in `src/mcp_skills/config.py` (int via `_get_int(..., lo=0)` convention L17–37; default **500**; negatives clamp to 0; `0`=unlimited only as explicit operator choice — data-model.md §6 row 1 / contracts/error-and-config-contracts.md §3.1 row 1); wrap the propose critical section in `src/mcp_skills/service.py` so count + inserts execute inside ONE atomic unit = `scope_write_lock(scope)` + `backend.transaction()` (sqlite: single BEGIN IMMEDIATE — existing primitive sqlite.py L102–129; local: scope flock held across count+writes); unresolved class counted per data-model.md §4 table; `_propose_delete`'s companion loop (service.py L472–499) counts the whole set as one fail-before-store unit; rejection response = pinned field set (catalog §1.1, no wrong-family guidance fields). No new GC triggers anywhere (A4 cadence frozen — Edge "GC trigger cadence" L151).
  - 出处: spec FR-010/A3; plan D-01 (UV-a design mandate), coverage-map FR-010 row, Constitution Check V row; contracts/proposal-lifecycle-contracts.md §3; research.md R1/R4 (knob naming parallelism); A9 ledger items 1–2. (RED-first via T031/T032.)
  - 验收: atomicity holds under concurrent racing on both backends (T032 GREEN); cap accounting counts expired-marked-unpruned; whole-set rejection leaves zero stored records.

- [ ] T035 [US4] Implement FR-009 GC expired-marking on BOTH backends — `src/mcp_skills/store/local.py::gc_expired_proposals` (L494–526) and `store/sqlite.py::gc_expired_proposals` (L487–503), both of which currently skip pendings unconditionally (the F3 root cause): mark `pending → expired` iff `now > expires + G` inside the backend's own write discipline, persisted identically (`proposals.status` column / proposal JSON `"status"` key; vocabulary per lifecycle §1 — no sixth status string); pruning eligibility for marked records arises only under POSITIVE `MCP_SKILLS_PROPOSAL_KEEP_DAYS`; marking runs regardless of retention knobs — commit/comment text cites the RQ-1 qualifier verbatim (C-0 rule): "the early return gates retention-based pruning only; the FR-009 expired-marking duty (§2/§6) applies regardless of retention knobs" (this closes the FP-R2L1 scoping trap); lazy apply-side expiry marking stays outside this change.
  - 出处: spec FR-009/A4/OQ-008; plan D-06, coverage-map FR-009 row ("currently skip pendings — the F3 root"); contracts/proposal-lifecycle-contracts.md §2 + §5 Defaults-row qualifier (post-RQ-1) + §6 first bullet (rides existing `_gc_best_effort` post-apply invocation; do NOT add propose/list-time triggers); data-model.md §1/§3 proposal-retention rows. (RED-first via T033.)
  - 验收: both backends mark past-boundary pendings and never touch within-validity/in-grace records (T033 GREEN dual-backend).

- [ ] T036 [US4] Implement Patch E GC write discipline in `src/mcp_skills/store/local.py`: LocalFSBackend GC expired-marking AND pruning of proposal-record mutations MUST acquire the same `scope_write_lock(scope)` held by the D-01 propose critical section and the apply batch boundary; deadlock-free because `_gc_best_effort` runs only after those locks are released (single call site, service.py L676 — verified at HEAD per triage r3-F5/r4 FP-P5). SQLite marking/pruning remains covered by its existing transaction discipline (`BEGIN IMMEDIATE`). Rationale (contract verbatim): unsynchronized local GC races D-01 count+insert (stale counts / false rejections — NFR-004 parity divergence) and can delete a record between `_invalidate_siblings`'s list-and-set passes ⇒ `KeyError` blows the whole apply batch.
  - 出处: contracts/proposal-lifecycle-contracts.md §6 "GC write discipline" bullet (triage-r4 FP-P5 pin, verbatim source); triage r4 verdict row FP-P5 (lock-discipline本体 fix_now@plan-r2 → implement per pin); spec NFR-004; plan coverage-map FR-010/FR-011 rows adjacency. (Depends on T035.)
  - 验收: local GC critical sections hold the scope lock (code review + T037 fault test); no deadlock under injected races (T037).

- [ ] T037 [US4] U-1 injected-GC-race fault test (C-7) — `tests/integration/test_gc_race_guard.py` (new module; recorded as a member of the SC-006/D-01 guard family per r4 routing): inject a GC delete/marking pass DURING an in-flight apply batch ⇒ end-state is byte-identical-or-clean-refusal; **KeyError 炸批不再現** and deadlock-free — both must hold (UV-R2a acceptance merged: statement-level lock order inside the refactor = implement discretion per triage r5 UV-R2a row, verified through THIS test's outcome). Local-side focus; sqlite leg covered by BEGIN IMMEDIATE but asserted for parity. P-E non-normative defense-in-depth rides along: sibling-invalidation may treat vanished records as no-ops (implementation note only, not a contract — verify it doesn't mask the KeyError class).
  - 出处: frozen v2.0 C-7 + B-table U-1/UV-R2a/P-E rows; triage r4 Unverified-areas routing table row U-1 ("test 入 SC-006/D-01 guard family、container gate 實跑"); contracts/proposal-lifecycle-contracts.md §6 pin + Implementation-note bullet. (Depends on T036 — the lock discipline is what the race tests.)
  - 验收: injected-race scenario green in-container; a regression reintroducing unlocked GC or KeyError-on-vanished-record turns this red. Harness efficacy proof required (triage-r6 · boxer-check-tasks r1 F1-①/②): assert IN-TEST — via an injection counter — that the injected GC delete/marking pass actually fired exactly once mid-pass of the guarded window (e.g., inside the `_invalidate_siblings` list→set span) before end-state assertions are meaningful; a zero-injection run FAILS, never passes. Injection must fire exactly once inside the guarded window via a deterministic hook — statement-level lock order remains implement discretion per triage-r5 UV-R2a; the *occurrence* of interleaving is not discretionary. Record iteration count in implement notes. No skip/skipif markers permitted on this module.

**Checkpoint**: US4 complete — storage bounded by construction (cap) and lifetime-bounded by marking+operator retention. Independently testable via spec-US4 Independent Test + quickstart §4.

---

## Phase 7: User Story 5 - Restore cannot overwrite the wrong skill and keeps history honest (Priority: P3) [F6]

**Goal**: restore identity/digest/history/dependency hardening via the D-05 service-layer `_prepare_restore()` hoist shared by both backends — including the R3-F01 fail-closed parse-extension carried verbatim, and the C-3/P-B(v) variant seeds. Parity is structural: both backends write the single service-prepared canonical payload.

**Independent Test** (spec US5): restore from an archive whose frontmatter name differs from its key slug → refused, zero writes; legitimate restore → restored version appears in both backends' version/rollback indexes consistent with files present; propose(restore) of an archived version declaring a nonexistent same-scope dependency is refused at apply time.

### Tests for User Story 5 (RED-first against pre-hardening code)

- [ ] T038 [US5] [P] Integration tests — restore identity + digest family: US5-s1 tamper refusal (archived frontmatter `name` ≠ archive-key slug ⇒ apply refuses with `RESTORE_REJECTED`, zero writes — no active skill file written/overwritten; the write-target id derives ONLY from the archive storage key per data-model.md §5 Restore-identity rule — local `key.split("__")[0]`, sqlite `archived.skill_id`; in-archive name is validated-for-equality, never trusted; missing/corrupt identity data ⇒ same family); US5-s4 recorded-digest mismatch ⇒ refusal + legacy archive WITHOUT a recorded digest proceeds WITH WARNING (A6 path; fault-precedence step 4: missing digest is never a refusal source — dep-validation.md §5). SC-001-F6 replay lives here. File: `tests/integration/test_restore_identity_and_digest.py`. Dual-backend observable-identical.
  - 出处: spec FR-012/FR-015/A6/US5-s1/s4; plan D-05/D-04 item 8, coverage-map FR-012/FR-015 rows; contracts/error-and-config-contracts.md §1.1 `RESTORE_REJECTED` row (families never merged with dependency codes); data-model.md §5 identity rule + digest-addition table; contracts/dependency-validation.md §5 fault-precedence steps 3–4.
  - 验收: refusal code verbatim `RESTORE_REJECTED`; zero-write assertions (no active file touched, archive intact, no version/history row); A6 warning path still refuses bad deps — cross-checked in T040.

- [ ] T039 [US5] [P] C-3 restore variant seeds ×2 (P-B(v) / frozen FR-013 enumeration completion): (i) US5-sc2 unexpected-state seed — target's presence/state changed under lock at apply time ⇒ `RESTORE_REJECTED` naming the failed check, zero writes (§C5 i-a: "unexpected presence or state"); (ii) validator-rerun corrupted-payload seed — prepared canonical payload fails a create-side stored-content validation gate ⇒ `RESTORE_REJECTED`, zero writes (§C5 i-b: 'a corrupted/degraded skill cannot pass as mere existence'). Both seeds: both backends observable-identical. PLUS seven-step fault-precedence first-failure-wins coverage: coexist multiple faults in one archive (e.g., name-mismatch AND unresolvable dependency; digest-mismatch AND broken depends_on) and assert the ENUMERATED-ORDER winner per contracts/dependency-validation.md §5 normative enumeration (steps 1–7, full text is the canonical locus — consume by pointer, no re-typing). No new SC needed — spec text already anchors US5-sc2/FR-013. File: `tests/integration/test_restore_state_revalidation.py`.
  - 出处: frozen v2.0 C-3 + B-table P-B(v); plan D-05 enumeration (+ HEAD re-home note: today's `PROPOSAL_STALE` apply-time presence refusal is intentionally re-homed as step 2 under family code `RESTORE_REJECTED`; propose-time staleness codes untouched elsewhere per A8; grep-verified no legacy test asserts this path's code — triage r4); spec FR-013 first sentence/US5-sc2; contracts/dependency-validation.md §1-C5 (i-a)/(i-b) + §5 Fault-precedence pin; triage r4 FP-P2 verdict.
  - 验收: each variant refuses with `RESTORE_REJECTED` + zero writes on both backends; precedence table honored for every coexisting-fault combination seeded.

- [ ] T040 [US5] [P] Integration test — SC-014 base variant (restore dangling-dependency refusal): a seeded archive version whose `depends_on` declares a same-scope id that does not exist ⇒ apply refuses INSIDE the serialization boundary with `DEPENDENCY_UNRESOLVED` naming EACH unresolvable id; zero writes (no active file written, archive kept intact, no version/history row); both backends — INCLUDING for legacy archives WITHOUT a recorded digest: A6's proceed-with-warning path for byte verification NEVER exempts this check (triple-pinned spec L94/L188/L258). Archive entries are newly declared by definition (restore requires target absent ⇒ no stored base exists; Key Entities L237). File: `tests/integration/test_restore_dangling_dependencies.py`.
  - 出处: spec FR-013 restore-dependency clause/SC-014 (falsifiability: removing the validation ⇒ red)/US5-s5/A6 interaction; plan D-05 + coverage-map FR-013 row ("A6 interaction test" clause); contracts/dependency-validation.md §1-C5/§7; data-model.md §2 restore-ingestion row.
  - 验收: named-id refusals verbatim code; archive-intact assertion; no-digest seed behaves identically to digest-bearing seed (parity + A6-never-exempts).

- [ ] T041 [US5] [P] C-4 SC-014 unparseable-archive variant seed (frozen #10 / R3-F01): a legacy-style archive whose `depends_on` field is STRUCTURALLY BROKEN — e.g. non-list value, non-str entry, or invalid-slug entry (exactly the `parse_depends_on_value` raise conditions, skill.py L144–167) — WITH NO recorded digest ⇒ apply fails closed with `DEPENDENCY_UNRESOLVED` NAMING THE STRUCTURAL DEFECT, zero writes, BOTH backends observable-identical. Governing text is the DR-R3F01 verbatim blockquote (contracts/dependency-validation.md §5 — quoted there; semantics must not be rewritten, only identifier named per A9): *"If an archived version's `depends_on` field fails to parse at apply time, the apply MUST fail closed with the same dependency-family error rather than dropping or ignoring the declarations — the identical-semantics rule of FR-001/FR-002 applies to restore ingestion as well."* This seed is the regression net eliminating local's silent-drop (local.py L469–474 catch → declarations evaporate) and closing sqlite's raw-copy divergence class (#12 parity falls out structurally); reachability context: NOT reachable via legitimate ingest (frozen #11 conclusion — out-of-band corruption only), landed at full binding strength as defense-in-depth. File: `tests/integration/test_restore_unparseable_archive.py`.
  - 出处: frozen v2.0 C-4 + A-table items 10/11; contracts/dependency-validation.md §5 DR-R3F01 blockquote + Operationalization (names structural defect per raise conditions) + Reachability-context paragraph; plan D-05 strength note; triage r3 verdict row R3-F01 ("tasks 含條款落地項＋variant 測試項"); quickstart §5 walk.
  - 验收: refusal names the structural defect (not an id); zero writes incl. archive preserved; both backends identical behavior; DR-R3F01 text quoted unaltered wherever cited in tests/comments.

- [ ] T042 [US5] [P] Integration test — US5-s3 history/index honesty after successful restore: BOTH backends carry a history/versions row for the restored minted version, and the rollback/version index agrees with the versions files actually present (no `VERSION_NOT_FOUND` vs existing-file contradiction); local's today-missing append (gap at local.py L484–491; parity target sqlite.py L457–462) is asserted. File: `tests/integration/test_restore_history_index.py`.
  - 出处: spec FR-014/US5-s3; plan D-05/coverage-map FR-014 row ("local gains the missing history append today absent"); data-model.md §5 Restore-lifecycle-honesty paragraph.
  - 验收: post-restore index-vs-files consistency asserted on both backends through the public read surfaces.

### Implementation for User Story 5

- [ ] T043 [US5] Implement additive archive-digest field (data-model.md §5 table, consumed per row): `src/mcp_skills/store/local.py` — new key `content_sha256` in `_meta.json` (schema-free file) written at `archive_skill` time from this feature onward; `src/mcp_skills/store/sqlite.py` — additive nullable column `archived.content_sha256` applied via GUARDED CONNECT-TIME MIGRATION (`PRAGMA table_info` check → `ALTER TABLE ADD COLUMN`; `CREATE TABLE IF NOT EXISTS` will not retrofit existing dbs). Digest computed over archived skill.md bytes.
  - 出处: spec FR-015/A6; plan D-05 + coverage-map FR-015 row ("guarded connect-time migration"); data-model.md §5 digest-addition row (both persistence channels enumerated); contracts/dependency-validation.md §5 operationalization (content+digest read together inside the boundary).
  - 验收: new archives carry the field on both backends; legacy dbs migrate cleanly at connect time; pre-feature archives legitimately lack it (A6 path handled in T044, never refused for absence alone).

- [ ] T044 [US5] Implement D-05 `_prepare_restore(scope, key)` hoist in `src/mcp_skills/service.py` — a single shared service-layer prepare step feeding BOTH backends, executed BEFORE any write and INSIDE the apply serialization boundary, with the pinned seven-step fault precedence (first failure wins; canonical enumeration = contracts/dependency-validation.md §5 Fault-precedence paragraph — consume verbatim by pointer): 1 strict archive fetch (absent ⇒ existing `PROPOSAL_NOT_FOUND` path unchanged) → 2 target presence/state re-check (§C5 i-a ⇒ `RESTORE_REJECTED`) → 3 FR-012 in-archive `name` == storage-key slug (`RESTORE_REJECTED` on mismatch/missing/corrupt identity) → 4 recorded-digest verification when present (mismatch ⇒ `RESTORE_REJECTED`; missing ⇒ A6 proceed-with-warning, never a refusal source) → 5 strict structural parse of archived `depends_on` (failure ⇒ `DEPENDENCY_UNRESOLVED` naming the structural defect — DR-R3F01 verbatim clause unchanged) → 6 in-scope existence resolution of every entry (unresolvable id ⇒ `DEPENDENCY_UNRESOLVED` naming it) → 7 create-side validator-family re-run on the prepared canonical payload (§C5 i-b ⇒ `RESTORE_REJECTED`). Additional obligations from §5 operationalization: remove today's silent coercions from the prepare path (`description=str(fm.get("description") or "")`, `tags=list(raw_tags) if isinstance(raw_tags, list) else []` — local.py restore region at HEAD); a degraded value FAILS step 7 instead of being repaired (R3-F01 silent-drop family, adjacent fields — triage r4 FP-P2); read archive content AND its recorded digest together inside the boundary (mechanism — `get_archive` extension vs additive side-read — implement discretion per frozen #12's reserved alternative; observable contract unchanged: HEAD `get_archive` returns `{key, scope, content}` both backends). The current apply-time presence refusal (`PROPOSAL_STALE`, ACTION_RESTORE branch) is re-homed into step 2 under family code `RESTORE_REJECTED`; propose-time staleness codes remain untouched elsewhere (A8).
  - 出处: plan D-05 full text + coverage-map FR-013 row; contracts/dependency-validation.md §1-C5/§5 (all clauses); triage r4 patches B(i)–(iv) production-ready boundaries (consumed as landed in the contract — no re-drafting); OQ-010 resolution; spec FR-012/FR-013 (+R3-F01 extension). (Depends on T038–T042 authored red; digest field from T043.)
  - 验收: every refusal zero-write + both backends identical; coercion-repair code paths gone from prepare; precedence order machine-checked by T039's coexistence seeds.

- [ ] T045 [US5] Implement shared prepared-payload write + FR-014 history append — `src/mcp_skills/store/local.py`: restore path writes the SINGLE service-prepared canonical payload (rebuild branch removed) and gains the missing `append_history` call for the restored minted version (parity with sqlite.py L457–462); `src/mcp_skills/store/sqlite.py`: restore STOPS raw-copying archive bytes and writes the prepared payload. Written content = prepared canonical bytes; digest verified against archive-read bytes BEFORE writing, so unification cannot weaken FR-015 (research R10 rationale).
  - 出处: plan D-05 + coverage-map FR-014 row; contracts/dependency-validation.md §7 zero-write discipline ("Local: parse/validate face precedes writes… sqlite whole-txn atomic"); research.md R10 (#12 parity structural); data-model.md §5 lifecycle-honesty paragraph. (Depends on T044.)
  - 验收: identical written bytes observable from both backends' store inspection; history/index consistency GREEN via T042; #12 parse-parity acceptance falls out structurally (both refuse unparseable archives inside the boundary — verified by T041).

**Checkpoint**: US5 complete — restore identity/digest/history/dependency sealed with structural parity. Independently testable via spec-US5 Independent Test + quickstart §5 walk.

---

## Phase 8: User Story 6 - Secret scanning catches the leak formats people actually paste (Priority: P3) [F7]

**Goal**: additive warning-triggering pattern families (JWT / AWS-secret-context / generic token-credential assignments) with false-positive fixtures, plus raw-frontmatter coverage when YAML parsing degrades (FR-016–FR-018). Warning semantics unchanged — non-blocking; user confirms at apply.

**Independent Test** (spec US6): propose content carrying each new family's sample → warning shown alongside the diff; curated benign corpus → zero warnings from the new patterns; update with unparseable frontmatter whose raw block contains a secret pattern → warning emitted.

### Tests for User Story 6 (RED-first)

- [ ] T046 [US6] [P] Unit+integration fixture suite — SC-007 / FR-016: representative leak fixtures per family (`eyJ…` two-segment JWT shape; AWS secret access key via credential-context pairing with the 40-char value shape; generic `token`/`secret`/`credential` assignments of sufficient length) ALL produce warnings shown with the diff under existing non-blocking semantics (US6-s1); curated benign corpus ships as test deliverables with ZERO false positives from the new patterns (FR-017 — fixtures are mandatory test deliverables, not optional). File: `tests/unit/test_secret_scan_families.py`.
  - 出处: spec FR-016/FR-017/SC-007/US6-s1–s2; plan D-11 + coverage-map FR-016/017/018 row; contracts/dependency-validation.md §8 (behavioral contract — regex TEXT is implement discretion within these family definitions); boxer-findings F7 remediation (pattern sketches are guidance, not binding text).
  - 验收: 100% of leak fixtures flagged + 0 FP across corpus at the gate run; both fixture sets committed as test data.

- [ ] T047 [US6] [P] Integration tests — raw-frontmatter coverage (FR-018 / US6-s3): frontmatter block that fails YAML parsing but whose RAW BLOCK TEXT contains a secret pattern ⇒ warning emitted from the raw text; existing required-frontmatter validation behavior UNCHANGED and order-independent — a proposal failing name-required validation stays rejected regardless of scan outcome (Edge "Unparseable frontmatter + secrets" L155: scanning neither weakens nor replaces it). File: `tests/integration/test_raw_frontmatter_scanning.py`.
  - 出处: spec FR-018/US6-s3/Edge L155; plan D-11 (scan surface includes raw block when YAML parsing degrades), coverage-map row US6-s3 anchor; contracts/dependency-validation.md §8 Raw-frontmatter bullet (`_scan_text` currently reconstructs from parsed dict only — skill.py L199–212).
  - 验收: warning fires on raw-block-only secrets; rejection-order guarantees hold in both orders (validator-fail+secret vs secret+valid-required-fields).

### Implementation for User Story 6

- [ ] T048 [US6] Implement additive SECRET_RE families in `src/mcp_skills/store/skill.py` (SECRET_RE region L29–46): the three behavior-defined families from contracts/dependency-validation.md §8 — regex text is implement discretion WITHIN those family definitions; warning semantics unchanged (additive to existing patterns; nothing blocking); false-positive controls validated by T046's corpus.
  - 出处: spec FR-016; plan D-11 ("patterns additive in SECRET_RE region"), coverage-map row; contracts/dependency-validation.md §8 first bullet. (RED-first via T046.)
  - 验收: existing secret-scan tests stay green (additive, not replacing); new families flagged per fixtures.

- [ ] T049 [US6] Implement raw-frontmatter scan wiring in `src/mcp_skills/store/skill.py` + propose-time call sites: `_scan_text` (L199–212) additionally includes the RAW block text when YAML parsing degrades; wire at propose-time scan call sites where raw content is in hand. Required-frontmatter validation untouched.
  - 出处: spec FR-018/D-11 wiring clause; contracts/dependency-validation.md §8 Raw-frontmatter bullet (wiring point pinned). (Depends on T048 — same file, sequential; RED-first via T047.)
  - 验收: unparseable-block secrets warned (T047 GREEN); validator behavior byte-unchanged.

**Checkpoint**: US6 complete. Independently testable via spec-US6 Independent Test + quickstart §2 F7 row.

---

## Phase 9: User Story 7 - HTTP deployment safe by default, honest about its limits (Priority: P3) [F8]

**Goal**: loopback-default dual-stack bind (`127.0.0.1` + `::1`) with strict explicit-host validation; governance-limitation documentation ships; auth/health semantics frozen. Per-proposal apply tokens remain out of this batch (adoption decision).

**Independent Test** (spec US7): default start → unreachable from non-loopback client while loopback works and `GET /health` responds; explicit host setting → binds as configured; invalid value → startup fails with clear error; operator docs carry both limitation statements.

### Tests for User Story 7 (RED-first against the current 0.0.0.0 default)

- [ ] T050 [US7] [P] e2e bind-behavior tests through D-07's extracted helper over REAL sockets/uvicorn — never mocked: SC-008 family with default settings ⇒ non-loopback client connection attempts fail 100% of trials; loopback clients incl. an IPv6 `::1` connectivity trial wherever the platform provides one, and on platforms without v6 loopback SKIP-WITH-REASON (never silent-pass — plan §Testing-strategy item 7); `GET /health` unauthenticated + auth regression suites stay green (`MCP_SKILLS_HTTP_TOKEN` behavior, fail-closed gate frozen per FR-019/Edge L156); explicit host override binds either IP family (US7-s2 first clause); invalid host value ⇒ startup fails with a CLEAR ERROR, no silent fallback. File: `tests/e2e/test_http_bind_loopback_default.py`, extending `tests/_e2eutil.py` socket-bind patterns. Container-gate real run of the ::1 dual-stack trials is the UV4 implement observation (frozen #8 — recorded as an implement-phase note in §Notes, not a tasks deliverable).
  - 出处: spec FR-019/SC-008/A7/US7-s2 + Edge L156; plan D-07/research R11 (API verified `Server.serve(sockets=[...])` on 0.54.0; dual-stack `::` with V6ONLY=0 excluded as non-loopback), coverage-map FR-019 row; contracts/error-and-config-contracts.md §3.1 row 2 (`MCP_SKILLS_HTTP_HOST` semantics + startup validation); quickstart §6.
  - 验收: every SC-008 clause asserted on real sockets; skip-with-reason path exercised by construction (assertion message names the platform condition).

- [ ] T051 [US7] [P] Doc-audit test — US7-s3 / FR-020 grep-style: README.md + docs/design.md MUST explicitly state BOTH governance limitations instead of implementing server-side enforcement this batch: (a) apply-time user consent is a client-side convention the server cannot verify over shared-token HTTP; (b) a shared bearer token provides no per-client attribution — audit session/reason fields are caller-self-reported. Also assert the FR-019 upgrade note presence (previous network-exposed deployments require explicit `MCP_SKILLS_HTTP_HOST`). File: `tests/unit/test_governance_limitation_docs.py` (distinct from the pre-existing `test_fr020_notifications*` files, which belong to an unrelated earlier feature numbering — no collision).
  - 出处: spec FR-020/US7-s3; plan D-07/D-12 doc surfaces + coverage-map FR-020 row ("grep-style doc audit test over enumerated surfaces"); contracts/error-and-config-contracts.md §4 items 3–4; quickstart §9 checklist bullet.
  - 验收: RED until T053 lands; thereafter a permanent gate member (doc drift turns the delivery red).

### Implementation for User Story 7

- [ ] T052 [US7] Implement D-07 loopback dual-stack bind + strict host validation in `src/mcp_skills/web.py` (`run_http`, current host default `"0.0.0.0"`): extract bind construction from `run_http` into a testable helper producing PRE-BOUND loopback sockets for `127.0.0.1` AND `::1` (IPv6 listener skipped where the platform provides none), served by ONE uvicorn `Server.serve(sockets=[...])` so the single lifespan/session-manager stays intact (pattern already powers tests/_e2eutil.py); explicit `MCP_SKILLS_HTTP_HOST` validated strictly at startup via `ipaddress`-based parsing + bind probe (either family valid) ⇒ invalid value fails startup with a clear error, NO silent fallback (A7/US7-s2). Auth semantics frozen: bearer-token behavior unchanged; `/health` remains unauthenticated for the container HEALTHCHECK.
  - 出处: spec FR-019/A7; plan D-07/research R11 + coverage-map FR-019 row; contracts/error-and-config-contracts.md §3.1 row 2; Constitution Check Security row (hardening, not model change). (RED-first via T050.)
  - 验收: default start binds loopback-only both families; explicit valid host binds there; invalid host startup-fails clearly; e2e suite green under container gate.

- [ ] T053 [US7] FR-019/FR-020 doc duties — `README.md` upgrade note (previous network-exposed deployments incl. container center-mode via port mapping / `make run` require explicit `MCP_SKILLS_HTTP_HOST`); `Makefile` `run` target comment alignment (HEAD text "binds 0.0.0.0:$(PORT)" → new reality — surface verified present at HEAD); `docs/design.md` operator sections carry both governance limitations + the upgrade note; Dockerfile HEALTHCHECK unaffected-ness noted in delivery comments (in-container 127.0.0.1 poll unchanged).
  - 出处: contracts/error-and-config-contracts.md §4 items 3–4 (enumerated surfaces); spec FR-019/FR-020; plan D-07 doc-duty list; frozen v2.0 C coverage duty. (Depends on T052; flips T051 green.)
  - 验收: audit test GREEN; Makefile comment no longer claims unconditional 0.0.0.0 bind for the server default path.

**Checkpoint**: US7 complete. Independently testable via spec-US7 Independent Test + quickstart §6 walk.

---

## Phase 10: User Story 8 - Tool-layer errors that name the problem, not the internals (Priority: P3) [F9]

**Goal**: required-parameter boundary validation at the tool wrapper (sentinels never reach service logic or user-visible messages) + INTERNAL_ERROR containment with logs-only diagnostics (FR-021/FR-022). Cheapest fix in the batch.

**Independent Test** (spec US8): call each write tool omitting one required parameter and again passing explicit null → validation errors naming the parameter; force an internal fault → genericized response + full traceback recoverable from server logs only.

### Tests for User Story 8 (RED-first)

- [ ] T054 [US8] [P] SC-009 test suite — unit matrix in `tests/unit/test_tool_boundary_errors.py` PLUS wire spot-checks in `tests/e2e/test_error_quality_wire.py`: omission + explicit-null cases across EVERY write tool's required parameters (action, scope, reason, proposal_id, …) each return one-round-trip `VALIDATION_ERROR` naming that exact parameter with the two distinct wordings pinned verbatim — `"required parameter '<name>' was not provided"` / `"parameter '<name>' must not be null"` (contracts/error-and-config-contracts.md §2.1; spec Edge L154 delegates wording to plan, behavior class identical); NO sentinel/placeholder token (`...`/Ellipsis) appears in any user-visible message and nothing placeholder-like reaches service-layer logic or downstream error paths; forced internal fault ⇒ response `{"ok": false, "error": "INTERNAL_ERROR", "message": "<ExceptionTypeName> (internal details suppressed; see server logs)"}` shape per §2.2 — at most a short type token + genericized detail, no original message/traceback/internal paths in any caller-visible field — while 100% of forced-fault cases yield the full traceback recoverable from server-side logs. Wire spot-checks run over the real SDK client (`/mcp` + `/sse`, plan §Testing-strategy item 1 "sentinel-free tool errors over the wire"); transport never mocked.
  - 出处: spec FR-021/FR-022/A8/SC-009/US8-s1–s2 + Edge L154; plan D-10/D-09, coverage-map rows (unit wrapper tests + e2e spot-check layering); contracts/error-and-config-contracts.md §2.1/§2.2 (shapes verbatim).
  - 验收: full parameter matrix green; log-recoverability assertion reads the server log capture in-test.

### Implementation for User Story 8

- [ ] T055 [US8] Implement D-10 required-parameter boundary validation in `src/mcp_skills/server.py` (`_register_tool`/`_register_write_tool` dynamic wrappers, L104–109 / L164–173 per plan coverage-map FR-021 row): any declared parameter whose spec default is the `...` sentinel that arrives MISSING **or** explicit-null returns a boundary validation error naming that exact parameter BEFORE service logic runs — sentinels never reach propose/apply; two distinct actionable messages per §2.1 (same code class).
  - 出处: spec FR-021; plan D-10 + coverage-map row; contracts/error-and-config-contracts.md §2.1. (RED-first via T054.)
  - 验收: sentinel-free guarantee holds across the matrix at unit and wire level.

- [ ] T056 [US8] Implement D-09 INTERNAL_ERROR containment in `src/mcp_skills/server.py` (`_wrap` blanket handler L86–87): switch to server-side full-traceback logging (`logging.exception`) + genericized response carrying at most the exception-type token; code string `INTERNAL_ERROR` unchanged (A8 — clients that parsed detailed text lose that, accepted contract change); diagnostics confined to logs.
  - 出处: spec FR-022/A8; plan D-09 + coverage-map row; contracts/error-and-config-contracts.md §2.2. (Depends on T055 — same file, sequential.)
  - 验收: forced-fault response matches §2.2 shape exactly; traceback recoverable from logs only (T054 assertion).

**Checkpoint**: US8 complete. Independently testable via spec-US8 Independent Test + quickstart §2 F9 row.

---

## Phase 11: Polish & Cross-Cutting Concerns

**Purpose**: cross-story verification duties owned by the frozen list — replay coverage audit, removal-probe round, review-level invariant assertions, parity sweep, environment verification, and the sole delivery gate.

- [ ] T057 SC-001 attack-trigger replay coverage audit: verify ALL 9/9 documented triggers in boxer-findings.md (Trigger lines L12/L18/L24/L35/L41 + F4/F7/F8/F9 sections per plan §Testing-strategy item 2) each have a shipped regression test asserting the specified refusal/error and zero unintended state change, on both backends where the trigger touches storage; complete/verify the trigger→test mapping in §Coverage Ledger below (pre-populated at drafting); manual spot-check equivalents per quickstart §2 available for validators.
  - 出处: spec SC-001/boxer-findings triggers; plan §Testing-strategy item 2 + coverage-map NFR rows; frozen v2.0 C coverage duty (SC-001 row of the orchestrator injection).
  - 验收: mapping table complete with task/test ids; every trigger mapped to a shipped test target (no orphan triggers, no phantom claims — MO1-history lesson: do not claim coverage that does not exist).

- [ ] T058 C-6 removal-probe round (frozen #15) — after the suite is green, run ONE mutation-probe round under container-gate conditions (`make test`-equivalent env): for each falsifiability clause, temporarily mutate source to remove the guarded behavior → mapped seeded tests MUST turn RED → restore; mutations NEVER committed; evidence recorded in §Removal-Probe Evidence below. Mutation→red table (plan §Testing-strategy item 4 / quickstart §8 — consumed as landed text): (a) remove FR-023 apply-time base exemption ⇒ SC-012 preservation test red; (b) remove propose warning obligation for legacy ids ⇒ SC-012 warning assertion red; (c) remove `unresolved_legacy_dependencies` surface population ⇒ SC-012 surface assertion red; (d) remove FR-004 apply-time revalidation call ⇒ SC-013 disappearance tests red; (e) remove FR-013 restore dependency validation incl. parse-fail branch ⇒ BOTH SC-014 variant tests red (base T040 + unparseable T041); (f) reintroduce silent-skip of unparseable candidates in EITHER recomputation path ⇒ BOTH SC-011 paths red. A gate that stays green under any removal is not this feature's acceptance.
  - 出处: frozen v2.0 C-6 + A-table item 15 (tasks-owned); spec SC-011/SC-012/SC-013/SC-014 falsifiability clauses; plan §Testing-strategy item 4; quickstart §8; triage r3 register #15 ("probe 項入 tasks 並在 container gate 實跑一輪").
  - 验收: six probes each evidenced with all three falsifiable artifacts per §Removal-Probe Evidence — exact re-appliable mutation diff, mapped-test pytest failure excerpt (test id + assertion line), post-restore empty `git status --porcelain`; zero probe mutations in any commit. Reviewer contract applies: a non-reproducible or fabricated row fails the T062 delivery review.

- [ ] T059 NFR-003 review-level assertion — walk every new write path introduced by this feature and record the checklist verdicts in §NFR-003 Review below: no write to the skills store outside propose → full-diff shown → explicit user consent → apply; no server-side auto-archive or auto-update behavior introduced (Constitution II/IV); D-02/D-05/D-13 checks all live INSIDE those two phases; the restore prepare-and-validate hoist runs at APPLY time after consent and never creates or applies anything on its own.
  - 出处: spec NFR-003; plan coverage-map NFR-003 row ("review-level assertion in tasks checklist") + Constitution Check II/IV rows; constitution Principles II/IV.
  - 验收: all checklist lines pass with named code loci; any violation ⇒ halt-report (constitution text is not amendable this feature).

- [ ] T060 NFR-004 parity sweep + quickstart validation run — confirm every hardened guarantee is observably identical on local and sqlite through `tests/conftest.py::backend` parametrization (divergence introduced or left by this feature = defect, spec NFR-004 verbatim); execute the full quickstart.md §1–§9 validation walk including the optional NON-GATED full-scale sanity script note (UV5 record-keeping; explicitly NOT a delivery requirement — plan frozen #7 disposition).
  - 出处: spec NFR-004 + SC-010 prerequisites; plan coverage-map NFR-004 row ("all integration tests dual-backend by fixture") + §Testing-strategy item 1; quickstart.md §9 completion checklist.
  - 验收: parity walkthrough recorded; no host-only evidence counted anywhere.

- [ ] T061 [P] U-4 uvicorn floor verification item (C-9) — the container gate resolves the installed uvicorn version; ACCEPTANCE FORMULA: gate-green ⇒ accepted (`Server.serve(sockets=[...])` as used by tests/_e2eutil.py today and by D-07's helper works on the resolved version); if AND ONLY IF measurement proves `uvicorn>=0.29` floor < actual need, bump the pyproject.toml floor and record the evidence (resolved-version output + failing/passing proof) in §U-4 Floor Evidence below. Host installs NEVER count as evidence (Principle I — container resolution is authoritative). Plan Technical Context's "verified 0.54.0" sentence stays unchanged (honest scoping already recorded; do not edit it).
  - 出处: frozen v2.0 C-9 + B-table U-4 row (route@tasks verification item); plan §Technical Context dependency line; triage r4 routing table U-4 ("container-gate 實解析為準…bump-only-with-evidence"); pyproject.toml L15 (`uvicorn>=0.29`, verified present at HEAD).
  - 验收: evidence block filled with container-resolved version + gate outcome; zero unproven bumps.

- [ ] T062 SC-010 delivery gate — `make test` (podman build + in-container pytest incl. real uvicorn `/mcp` + `/sse` e2e) all-green on the delivered branch = THE sole delivery/CI verdict (NFR-001; Constitution Principle I; Makefile verified at HEAD: `test:` target builds image and runs `-m pytest -q tests` inside). Includes: existing suites green except the ONE named SC-002 exception (rewritten with rationale — T014 + §SC-002 register), NFR-002 guard matrix gaps closed (T002–T006) and all guards green, removal-probe round evidenced (T058).
  - 出处: spec SC-010/NFR-001/SC-002; constitution Principle I + Development Workflow gates; quickstart §1 ("A host-side pytest run is NOT evidence"); plan Constitution Check rows.
  - 验收: full-suite all-green output recorded in implement notes; this closes the feature's delivery loop.

**Checkpoint**: Feature complete — SC-001…SC-014 carried by named tasks, probe round evidenced, sole verdict green.

---

## Dependencies & Execution Order

### Phase dependencies

- **Phase 1 (Setup)**: T001 baseline gate — blocks EVERYTHING; nothing starts until the C-0 self-check passes (non-zero grep ⇒ halt-report).
- **Phase 2 (Foundational)**: depends on Setup; guard suite (T002–T006) should exist before story implementations land so every change is regression-guarded. T005/T006 are `[P]`; T003/T004 append to the module T002 creates (sequential).
- **Phases 3–10 (User stories)**: all depend on Foundational completion; stories are otherwise INDEPENDENT of each other and may proceed in parallel (if staffed) or sequentially in priority order P1 → P2 → P3. Cross-story touchpoints exist but are ordered by phase sequence, not hard deps: T027 (US3 audit-coupling tests) extends the T006 family conceptually; T035/T031 share cap-accounting assertions across US4 tasks only; doc-surface tasks (T020/T024/T053) touch README/design.md at different phases — never concurrent.
- **Phase 11 (Polish)**: depends on all story phases; T058 requires the full suite green first; T062 is last.

### Within each user-story phase

- RED-first test tasks authored and observed failing BEFORE their matching implementation task lands (template rule); guard/replay-of-shipped-behavior tests are GREEN-first and say so.
- Propose-side wiring before apply-side revalidation where shared helpers are involved (US1: T015 → T016/T017; US5: T043 → T044 → T045).
- Tests → implementation → documentation within each story, except doc-duty tasks whose green-flip is asserted by an audit test already authored earlier in the same phase (T022→T024, T051→T053).

### Story completion order recommendation

US1 (P1, MVP — largest surface, unblocks trust in delete protection) → US3 (P1 — tiny, pairs with US4's GC lock work via the SC-006/D-01 family) → US2 (P1 — independent; defaults flip is one config edit + docs) → US4 (P2) → US5–US8 (P3). Note: T037 (U-1 race guard) lives in US4 because its lock target (T036, lifecycle §6 GC write discipline) lands there — placement decision recorded for the gate; acceptance is folded into the SC-006/D-01 guard family per triage r4 routing.

### Parallel opportunities

- Setup: none needed (single task).
- Foundational: T005, T006 `[P]` alongside each other and alongside the T002→T003→T004 chain.
- Within stories: all RED-first test tasks in one phase target distinct new files ⇒ launch together (US1: T007–T014; US5: T038–T042; others per `[P]` marks). Implementation tasks touching `src/mcp_skills/service.py` are sequential within a story (same-file rule).
- Cross-story parallelism is allowed once Foundational completes.

## Parallel Example: User Story 5

```bash
# Launch all US5 test seeds together (distinct files, no shared deps):
Task: "Integration tests — restore identity + digest family in tests/integration/test_restore_identity_and_digest.py"
Task: "C-3 variant seeds ×2 + seven-step precedence coverage in tests/integration/test_restore_state_revalidation.py"
Task: "SC-014 base variant (dangling dependency, A6 interaction) in tests/integration/test_restore_dangling_dependencies.py"
Task: "C-4 SC-014 unparseable-archive variant seed in tests/integration/test_restore_unparseable_archive.py"
Task: "US5-s3 history/index honesty test in tests/integration/test_restore_history_index.py"

# Then sequential implementation (same module seams):
T043 digest field (local.py + sqlite.py) → T044 _prepare_restore hoist (service.py) → T045 shared prepared write + history append.
```

## Implementation Strategy

### MVP first (User Story 1 only)

1. Phase 1: baseline gate (T001).
2. Phase 2: guard net (T002–T006).
3. Phase 3: US1 end-to-end — delete protection + dependency validation + FR-023 machinery.
4. **STOP and VALIDATE**: spec-US1 Independent Test + quickstart §2/§3 in both backends; `make test` green with US1 additions.

US1 alone already restores Principle VI's unconditional wording through the front door — a legitimate shippable increment despite US2/US3 sharing P1 (spec priority ordering puts US1 first within P1).

### Incremental delivery

Setup+Foundational → US1 (MVP) → US3 → US2 → US4 → US5 → US6 → US7 → US8; each story independently testable at its checkpoint; Polish phase closes probes/parity/gate. No story may regress a previous one's guards (NFR-002 gate membership is permanent).

### Parallel team strategy

With multiple developers: pair the same-file implementation chains per story; assign whole stories to individuals after Foundational; keep doc-surface tasks (T020/T024/T053) with their story owner to avoid README/design.md write conflicts.

---

## Notes

### Standing rules (global, frozen-list-derived)

1. **SC-002 legacy-test rule (C-10a / frozen #6)**: ANY modified legacy test MUST list its reversal rationale in §SC-002 Legacy-Test Register below — this tasks.md is the register of record. Exactly one legacy test is currently in scope (`test_dependencies_are_scope_local`, handled by T014); if implement discovers another, it joins the register with rationale or the change halts-report for triage (the plan §SC-002 audit classified all 13 `depends_on=[...]` sites; a new hit invalidates that audit).
2. **A9 names are binding** (frozen #4): reference `MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE`, `PENDING_CAP_REACHED`, `DEPENDENCY_UNRESOLVED`, `RESTORE_REJECTED`, persisted `"expired"`, `forced`, `companion_proposal_ids`, `unresolved_legacy_dependencies` VERBATIM; no re-derivation, no renaming. Test fixtures copy machine-matchable strings byte-faithfully from the contract files (post-RQ-2 bytes are clean — verified by T001's grep).
3. **C-0 citation rule**: every reference to lifecycle-contracts §5 default-path behavior carries the FR-009 marking qualification sentence verbatim (T001).
4. **Zero-write discipline** (contracts/dependency-validation.md §7): every refusal introduced by this feature performs all reads/validations before the first mutation and writes nothing on failure — test tasks assert store byte-identity after refusals.
5. **Container gate is the only verdict** (Constitution I): host-side pytest runs, host-installed dependency versions, and manual checks are NEVER delivery evidence; probes/guards run under `make test` conditions only.
6. **Defects outside F1–F9 discovered during implement**: record for follow-up batch per spec L270 rule — do NOT fix in-batch (this includes the MOVE seam below and UV-c display half: restore propose placeholder-diff → full-diff-at-propose, already honestly scoped at spec L271 out-of-scope note).
7. **Concurrency-test efficacy rule (triage-r6 · boxer-check-tasks r1 F1-③)**: every test whose evidentiary value depends on real contention occurring inside a guarded window must prove contention-occurrence in-test (injection counter / barrier-synchronized trials) before its end-state assertions count; zero-injection/zero-overlap runs FAIL, never pass; no skip/skipif markers. Instantiated at T037/T032/T025 per their acceptance text; any future concurrency-proving task inherits this rule.

### Implement-phase notes with named clause origins (C-10b / C-10c)

- **#12 sqlite restore parse-parity — implement-phase, interface reserved**: after the D-05 landing both backends must be observable-identical on unparseable-depends_on archives (refusal inside the serialization boundary with `DEPENDENCY_UNRESOLVED` naming the structural defect, zero writes — no active file, archive kept, no version row); the sqlite-side parse-check attachment detail is implement discretion. Origins: contracts/dependency-validation.md §5 Operationalization + Fault-precedence step 5; frozen v1.0 item #12 (A-table route@implement row); plan D-05 (#12 acceptance falls out structurally).
- **UV4 ::1 dual-stack e2e — implement-phase observation**: SC-008's IPv6 loopback trials run for real inside the container gate through T050/D-07; if flaky, route separately (do not silent-pass, do not drop the trial). Origins: spec SC-008/A7 L283; frozen v1.0 item #8 (A-table row 8 — "tasks 只録 note"); triage r4 register delta UV4 row.
- **P-D re-litigation prohibition**: the FR-009 expired-marking formula `mark ⟺ now > expires + G` (G=7d) is BINDING for implement/tests; do NOT reopen it from FR-009-first-sentence / US4-s2 wording — the double-counted-TTL reading tension is honestly recorded and tie-broken in research.md R9 (triage-r4 note) + contracts/proposal-lifecycle-contracts.md §2 authority cell; both artifacts forbid re-litigation. Origins: frozen v2.0 B-table P-D row ("禁 Litigation 義務写進 tasks notes"); triage r4 FP-P4 verdict.
- **P-C OQ-009 knowledge point — MOVE is out of batch**: `_propose_move` carries `depends_on` unchanged (pre-existing 002-era semantics, outside F1–F9); moved-carried edges are surfaced via the §6 derived-on-read surface and exempt under §2 entry-level comparison with the same warning obligation. When describing shipped state, quote the dep-validation §3 MOVE-carryover qualification text — NEVER an unqualified absolutism sentence. Origins: frozen v2.0 B-table P-C row + Follow-up register delta OQ-009 consistency note; contracts/dependency-validation.md §3 MOVE paragraph; plan §Observations #2; open-questions.jsonl OQ-009 resolution ("不動程式碼、不动 spec").
- **UV-R2a**: statement-level lock order inside the GC refactor = implement discretion (contract pins the observable obligation only); verification rides T037. Origin: triage r5 UV-R2a row; contracts/proposal-lifecycle-contracts.md §6 pin + non-normative Implementation-note bullet (P-E no-op-treatment note likewise rides T037).
- **Per-action invalidation confirmation — depend-on-unseen (triage-r6 · boxer-check-tasks r1 Observations #2)**: T028 moves the single `_invalidate_siblings` call site to AFTER a successful `_do_apply`; during implement, code-walk-confirm that all six actions trigger invalidation unconditionally post-success at that one call site (lifecycle §4 Ordering-row invariant; UV-b per-path verification CLOSED@plan — triage-log r3 register #2). Today's named anchor covers the UPDATE action only (tests/integration/test_us2_propose_apply.py::test_applying_one_invalidates_siblings L165–182); the remaining five actions have no per-action guard in the SC-001 Trigger Map. If implement finds a named per-action guard necessary, halt-report and route via register amendment — do NOT silently add binding deliverables (frozen v2.0 boundary).
- **Optional full-scale sanity script** (default cap 500, ~100 KB payloads): documented in quickstart §4 as NON-gated record-keeping only — not a delivery requirement; do not wire it into `make test`. Origins: plan frozen #7 row / D-15; research R7.

### Implement-run notes (round 1 — implement subagent, branch 003-boxer-hardening @ a551979)

- **T001 self-check output recorded (C-0)**: the gate pattern is the literal two-character sequence `\"` (backslash + double-quote), matching what RQ-2 removed in eb237f0 (escaped-quote artifacts inside inline Python/JSON code spans). At implement kickoff HEAD a551979: `grep -rnF '\"' specs/003-boxer-hardening/contracts/*.md` → **exit 1, zero hits** across all three contract files ⇒ RQ-1/RQ-2 micro-pass confirmed landed; no halt. (Bare ASCII `"` characters remain in prose/JSON sample text — present both pre- and post-RQ, not the artifact class this gate targets; recorded here for reviewer traceability.) C-0 citation rule acknowledged: every downstream reference to proposal-lifecycle-contracts.md §5 default-path behavior (notably T023/T033/T035) carries verbatim — "the early return gates retention-based pruning only; the FR-009 expired-marking duty (§2/§6) applies regardless of retention knobs".
- **Baseline container gate green-at-baseline**: HEAD a551979 `make test` → image builds (`podman build --format docker`) and in-container pytest = **249 passed** (host runs never counted). Container-resolved uvicorn: **0.58.0** (feeds T061 §U-4 evidence; floor `uvicorn>=0.29` already satisfied — no bump needed absent contrary measurement).
- **Environment accommodation at kickoff (disclosed, non-evasive)**: streaming downloads from PyPI inside build containers failed reproducibly with BrokenPipeError on this host (~15 kB/s egress); the Dockerfile's explicit offline path (`if ls /opt/vendor/*.whl → pip install --no-index --find-links=/opt/vendor`, Dockerfile L33–41; documented as the reproducible network-restricted mode in docs/design.md §10 and the project-intro) was used: 37 dependency wheels (full `.[test]` closure incl. setuptools/wheel for PEP-517 isolation) vendored into `vendor/`, excluded locally via `.git/info/exclude` (never committed; tracked-file porcelain semantics unchanged). Delivery verdict remains exclusively in-container (`make test`) per Principle I — no host-only evidence introduced by this accommodation.

## Implementation for User Story 1 — implement-phase completion notes (round 1)

- **RED-first evidence recorded**: US1 seeds authored and observed failing pre-hardening at HEAD a95c96b..89e6d47 — T007–T012 modules: 54 failed / 22 passed (failures = missing existence validation, missing apply-time revalidation, silent-skip dependent scan, absent force markers, absent surface field, uncaught structural raises escaping as non-VALIDATION_ERROR on the rollback path); every failing test id verified against pre-hardening `src/` before T015–T019 landed. Post-implementation: all 76 US1 tests green in-container (both backends), full suite green except the T038–T042 restore-family seeds which stay RED by design until Phase 7 (US5) implementation lands — recorded here so the intermediate commit's gate state is not misread as a regression.
- **Comparison helper location**: `SkillsService._strict_deps` / `_parsed_base_deps` / `_propose_dep_gate` / `_apply_dep_revalidation` in service.py implement contracts/dependency-validation.md §2 entry-level口径 exactly (per-entry exact string equality against the parsed base list; whole-document and serialized-list comparisons explicitly absent); fail-closed edge honored — unparseable base ⇒ empty exemption set.
- **D-14 detection note**: `_dependents_blocking` treats (a) strict-probe ValueError, and (b) degraded-empty parse of content whose text visibly declares `depends_on`, alike as potentially-dependent candidates named in BOTH ordinary and forced refusals with identical wording family (`DEPENDENCY_REQUIRED`). The historical tolerant `_dependents_of` stays for read-side callers only.
- **C4 coverage semantics**: companion coverage checks recorded status ∈ {applied, pending} per dependent id against `companion_proposal_ids` linkage (data-model §1 rows; lifecycle §1 "precisely this test" = recorded status exactly `pending` for liveness); unparseable candidates are never coverable and block both paths.
- **Surface split documented** (T020 duty discharged in docs/design.md + README.md): operator-facing statement that delete-protection recomputation FAILS CLOSED naming unparseable stored skills, plus the §6 boundary pin — `unresolved_legacy_dependencies` lists extractable declared ids only; parse-failed skills are named by delete-side refusals and never surfaced.

## Environment/verification evidence blocks (filled at implement time)

**§Removal-Probe Evidence (T058)** — one line per probe, each row carrying THREE falsifiable artifacts filled at run time (triage-r6 · boxer-check-tasks r1 F2): **(1)** the exact unified diff of the mutation, re-appliable verbatim; **(2)** the mapped test's pytest failure excerpt under make-test conditions (test id + failing assertion line); **(3)** post-restore confirmation that `git status --porcelain` is empty. Reviewer contract: any row may be re-executed verbatim by re-applying its recorded diff — a non-reproducible or fabricated row fails the T062 delivery review:
| # | Mutation (record exact unified diff — re-appliable verbatim) | Mapped seeded tests | pytest failure excerpt (test id + assertion line) | Result | Restore confirmed (+ empty `git status --porcelain`) |
|---|----------|--------------------|------------------------|--------|-------------------|
| a | remove FR-023 apply-time base exemption | SC-012 preservation (T011) | _pending_ | _pending_ | _pending_ |
| b | remove propose warning obligation for legacy ids | SC-012 warning assertion (T011) | _pending_ | _pending_ | _pending_ |
| c | remove `unresolved_legacy_dependencies` surface population | SC-012 surface assertion (T011/T013) | _pending_ | _pending_ | _pending_ |
| d | remove FR-004 apply-time revalidation call | SC-013 disappearance (T008) | _pending_ | _pending_ | _pending_ |
| e | remove FR-013 restore dependency validation incl. parse-fail branch | SC-014 base + unparseable variants (T040/T041) | _pending_ | _pending_ | _pending_ |
| f | reintroduce silent-skip of unparseable candidates in either recomputation path | SC-011 both paths (T009) | _pending_ | _pending_ | _pending_ |

**§NFR-003 Review checklist (T059)**:
- [ ] No new write path outside propose → full-diff → consent → apply (loci reviewed: _)
- [ ] No server-side auto-archive / auto-update introduced (expired-marking = terminal-state transition on operator-consented lifecycle records by existing best-effort GC — archives nothing, updates no skill content)
- [ ] D-02/D-05/D-13 checks all execute inside the two-phase flow; restore prepare hoist runs at apply time after consent only

**§U-4 Floor Evidence (T061)**: container-resolved uvicorn version: _pending_; sockets-kwarg support proven by green e2e run: _pending_; floor bump (only if evidence demands): none/_version_ + proof link.

---

## Coverage Ledger (C-12 reconciliation of record)

> Bidirectional check per frozen v2.0 C-12: plan coverage map ↔ frozen v2.0 list ↔ spec FR/NFR/SC. Every row below was reconciled at drafting time; the summary verdict lives in the orchestrator report, not here (this table is the consumable mapping).

### A. Spec requirements → tasks

| Spec item | Landing task(s) | Notes |
|---|---|---|
| FR-001 [F1] apply-time dependent recompute + fail-closed | T009, T017 (+doc duty T020) | SC-011 path A; operator-doc assertion per coverage-map row |
| FR-002 [F1] persisted force consent + coverage | T010, T017 | data-model §1 `forced`/`companion_proposal_ids`; SC-011 path B identical semantics |
| FR-003 [F2] propose-time existence validation | T007, T015 (+T014 rewrite negative half) | C1; nothing stored on violation |
| FR-004 [F2] apply-time revalidation + base exemption | T008, T016 (+T012 rollback leg) | C2; `DEPENDENCY_UNRESOLVED`; SC-013 anchor |
| FR-005/FR-006 [F4] retention defaults → 0 | T021, T023 | config-only flip; GC honors 0 already (both backends) |
| FR-007 [F4] doc/comment alignment + deviation duty | T022, T024 (+T025 State-B docs if applicable) | enumerated surfaces + re-grep obligation per catalog §4.1 |
| FR-008 [F4] audit-loss window resolution | T025 | A5 rule; SC-005 exactly-one-shipped-state |
| FR-009 [F3] expired marking + grace | T033, T035 (+T036 lock discipline) | D-06 formula binding (P-D note); marking independent of retention knobs (C-0 rule) |
| FR-010 [F3] pending cap + atomic counting | T030–T034 | D-01; C-1 race guards = T032; footprint caliber = T030 |
| FR-011 [F5] sibling ordering + atomic batch | T026–T029 (+T006 sqlite anchor) | D-02 staged commit; audit coupling per P-A/T027 |
| FR-012 [F6] restore name==key-slug | T038, T044 (step 3), T045 | `RESTORE_REJECTED`; key-only identity derivation |
| FR-013 [F6] presence/validator re-run + dependency refusal (+R3-F01) | T039, T040, T041, T044 (steps 2/5/6/7), T045 | C-3 ×2 seeds; C-4 variant; seven-step precedence; A6 never exempts deps |
| FR-014 [F6] history row + index honesty after restore | T042, T045 | local parity gap L484–491 closed |
| FR-015 [F6] archive digest + verify/warn legacy | T038 (digest legs), T043, T044 (step 4) | guarded connect-time migration; A6 proceed-with-warning |
| FR-016/FR-017/FR-018 [F7] scan families + fixtures + raw frontmatter | T046, T047, T048, T049 | SC-007 100% leak-fixtures + 0-FP corpus; order-independent guarantees |
| FR-019 [F8] loopback dual-stack default | T050, T052 (+T053 docs/Makefile) | D-07 sockets helper; strict startup validation; UV4 note (implement) |
| FR-020 [F8] governance-limitation docs | T051, T053 | both limitations + upgrade note; grep-style audit test |
| FR-021 [F9] required-param boundary errors | T054, T055 | catalog §2.1 wordings verbatim; sentinel-free at unit+wire level |
| FR-022 [F9] INTERNAL_ERROR containment | T054 (recoverability legs), T056 | catalog §2.2 shape; logs-only diagnostics |
| FR-023 [F2] grandfathering closure | T011, T015/T018 (exemption+warning+surface), T012 (rollback absolutism leg), T020 (docs) | MOVE qualification = out-of-batch note (P-C); no migration script (lazy reconciliation) |
| NFR-001 delivery gate | Phase 11 layering + T062 | `make test` sole verdict; layered unit/integration/e2e per plan §Testing-strategy item 1 |
| NFR-002 no defense regressions | T002–T006 (five named gaps) + T058(f) guard value + existing-suite green at T062 | matrix rows consumed 1:1; SC-002 exception path via T014/register |
| NFR-003 two-phase invariant | T059 (+per-task boundary loci in T016/T017/T028/T044) | review-level assertion per coverage-map row |
| NFR-004 backend parity | every dual-backend test task (tagged inline); sweep at T060; structural parity via D-05 (T044/T045) | divergence = defect rule restated in plan coverage map |
| NFR-005 threat model carried | — (note-level: no scope change; #11 reachability conclusion respected by T041's defense-in-depth framing) | spec A10 verbatim carryover |

### B. Success criteria → tasks

| SC | Landing task(s) | Falsifiability/probe mapping |
|---|---|---|
| SC-001 (9/9 trigger replays) | T057 audit + per-finding: T010(F1), T007(F2), T031/T032(F3), T021(F4), T026(F5), T038(F6), T046/T047(F7), T050(F8), T054(F9) | trigger→test map below in §SC-001 Trigger Map |
| SC-002 (zero false rejections; named exception + rationale) | T014 (+§SC-002 register); green-suite obligation enforced at T062 | rewrite preserving scope-locality intent per Edge L149 |
| SC-003 (default zero-prune) | T021, T022/T024 (doc-truth leg US2-s3) | both backends; timestamp manipulation only |
| SC-004 (cap stop at N+1 + expiry reported) | T031 (cap/footprint), T032 (race), T033 (marking tail clause) | `PENDING_CAP_REACHED` distinguishable from active-skill cap; TTL+7d expired reporting |
| SC-005 (exactly one shipped audit-loss state) | T025 | State A test-proven OR State B declared — never neither |
| SC-006 (byte-identical after failed apply; retry clean) | T026, T027 (audit-store family), T006 (sqlite atomicity anchor) | fault injection incl. audit store both backends |
| SC-007 (scan families 100%/0-FP) | T046 | fixture sets ship with tests |
| SC-008 (non-loopback unreachable; dual-family loopback; health open) | T050 (+T052 impl) | skip-with-reason never silent-pass; UV4 container real-run note |
| SC-009 (named-param errors; traceback recoverable from logs 100%) | T054 (+impls T055/T056) | one round trip; no placeholder tokens visible |
| SC-010 (make test all-green = sole verdict) | T062 | container build + in-container pytest incl. real e2e |
| SC-011 (fail-closed unparseable closure, both paths) | T009 (+impls T017/D-14; docs T020) | probe (f): silent-skip reintroduction ⇒ red |
| SC-012 (FR-023 preservation sequence + surface) | T011, T013 (+impls T015/T018) | probes (a)/(b)/(c) each mapped |
| SC-013 (disappearance refusal anchor) | T008 (+impl T016) | probe (d) mapped |
| SC-014 (restore dangling + unparseable variants) | T040, T041 (+impls T044/T045) | probe (e) covers BOTH variants; DR-R3F01 verbatim governing |

### C. Frozen v2.0 deliverables → tasks (C-0…C-12 completeness insurance)

| Frozen item | Consumed by | Verification hook |
|---|---|---|
| C-0 baseline declaration + lifecycle §5 citation rule | T001; cited inside T023/T033/T035 acceptance text | grep zero-hit recorded; qualifier sentence verbatim wherever §5 defaults discussed |
| C-1 racing-propose cap guard tests ×both backends | T032 (+impl T034; companion whole-set rule in both T032 and T034) | exactly-N / PENDING_CAP_REACHED / zero-extra-stored / half-companion-set-whole-reject |
| C-2 SC-006 audit-store end-state assertion family | T027 (+T026 core; T006 anchor) | status-batch-then-audit + OQ-006 worst-case assertions both backends |
| C-3 FR-013 restore variant seeds ×2 | T039 (+impl T044) | RESTORE_REJECTED ×2, zero writes, dual-backend identical, seven-step precedence coverage |
| C-4 SC-014 unparseable-depends_on archive seed | T041 (+impls T044 step 5 / T045) | DEPENDENCY_UNRESOLVED naming structural defect; DR-R3F01 verbatim; zero writes; both backends |
| C-5 MO3 matrix 5 gap/partial guards, each named | T002 (auth spy), T003 (uuid4 shape/uniqueness), T004 (difflib shim branch), T005 (`_cell`/`_md_cell` payloads), T006 (sqlite pragma + rollback atomicity) | one task per plan-matrix row, anchors cited per row |
| C-6 removal-probe deliverables | T058 (+evidence block §Removal-Probe Evidence) | six mutations → mapped reds; container-gate round; never committed |
| C-7 U-1 injected-GC-race fault test (+UV-R2a merged) | T037 (+deps T036/T029 family) | KeyError 炸批不再現 + deadlock-free; SC-006/D-01 guard-family citation recorded in module |
| C-8 U-2 footprint caliber pin before D-15 test | T030 (definition + assertion formula embedded; ordering is acceptance condition for T031/T060) | caliber text present and reviewed BEFORE scaled-cap authoring |
| C-9 U-4 uvicorn floor verification item | T061 (+evidence block §U-4 Floor Evidence) | gate-green acceptance formula; bump-only-with-evidence rule stated verbatim in task |
| C-10(a) legacy-test reversal-rationale standing rule | T014 + §SC-002 register + Notes standing-rule 1 | register of record in this file; sole in-scope test named per plan SC-002 list |
| C-10(b) implement-phase notes (#12 parity; UV4 ::1 e2e) with named clause origins | §Notes "Implement-phase notes" bullets 1–2 | origins: dep-validation §5 / frozen #12; spec SC-008/A7 / frozen #8 |
| C-10(c) P-D prohibition + P-C OQ-009 knowledge into tasks notes | §Notes bullets 3–4 (+T033 acceptance pointer to R9 binding formula) | re-litigation banned from FR-009/US4-s2 wording; MOVE shipped-state description must use §3 qualification text |
| C-11 boxer-handoff consumption via pointers (no silent self-fill) | All A9/coverage/guard/matrix/list consumptions route through plan/research/contract citations on each task; T057/T060 audits catch orphan handoffs | no handoff item found without a landing point at drafting — see orchestrator report item 4 |
| C-12 coverage reconciliation duty (bidirectional) | This §Coverage Ledger sections A/B/C + orchestrator-report summary | plan-coverage-map rows all consumed; frozen items all traced to tasks; spec FR/NFR/SC all mapped ≥1 task or note |

### D. Plan coverage-map cross-check (row → task consumption)

Every row of plan.md "Requirement coverage map" is consumed by section A above (FR-001…FR-023, NFR-001…NFR-005 rows map 1:1); the FR-013 row's r2-patched test anchors ("US5-sc2 unexpected-state variant ＋ validator-rerun corrupted-payload case") are carried by T039 per C-3; the FR-023 row's MOVE qualification is carried as a Notes knowledge point per P-C (not as code work — out-of-batch); plan §Observations items 1–3 route to follow-up/no-action and appear in Notes standing-rule 6. No plan coverage-map row lacked a task landing point; no frozen-list item lacked a ledger origin. **Reconciliation verdict: bidirectionally complete — zero gaps in either direction** (details + method in the orchestrator report).

### SC-001 Trigger Map (T057 audit baseline)

| Finding (boxer-findings.md Trigger) | Replay test target |
|---|---|
| F1 (L12): propose delete → mid-window dependent created → apply delete | T010 (US1-s1 window replay), dual-backend |
| F2 (L18): create with typo-ed-nonexistent-id depends_on | T007, dual-backend |
| F3 (L24): never-applied propose loop past cap | T031/T032, dual-backend (scaled cap) |
| F4 (F4 section): default config + aged records + repeated GC | T021, dual-backend |
| F5 (L35): stale u1 apply fails → u2 collateral damage | T026 (+T027 audit legs), both backends (the defect was local-side) |
| F6 (L41): tampered archive name restore overwrite | T038, dual-backend |
| F7 (F7 section): JWT/AWS-secret/token= samples through propose | T046/T047 |
| F8 (F8 section): default-bind reachability trials | T050 (real sockets e2e) |
| F9 (F9 section): omitted/explicit-null required params + forced internal fault | T054 (unit matrix + wire spot-checks) |

### SC-002 Legacy-Test Register (deliverable of record — C-10a)

**In-scope modified legacy tests: exactly one.**

| Test | Locus | Reversal rationale (consumed verbatim from plan §SC-002 pre-drafted text; 出处: spec SC-002 + Edge L149 first option; triage r1 H1 verdict) |
|---|---|---|
| `test_dependencies_are_scope_local` | tests/integration/test_dependency_guard.py **L133–148** (dangling seed L139; comment "dangling but allowed" L137–138) | The 002-era create-time dangling allowance (specs/002-delete-dependency/spec.md L67/L115 "allowed at create time") is intentionally reversed by FR-003; this seed therefore violates the new contract and is rewritten to preserve scope-locality coverage — not relaxed. Legacy dangling **base** edges themselves stay functional per FR-023. |

All other `depends_on=[...]` sites (plan §SC-002 audit: 13 sites / 2 files; remaining integration seeds + all of tests/unit/test_skill_dependencies.py) are classified NOT encoding the superseded allowance — untouched, must stay green unchanged at T062. Any new hit during implement ⇒ halt-report per Notes standing-rule 1 (invalidates the plan-side exhaustive audit).

---

## Completion criteria for this document's own consumers

- Every task above carries: checkbox + sequential ID + `[P]`/story labels where applicable + exact file path(s) + 出处 citations + acceptance criteria.
- RED-first / GREEN-first classification stated per test task; mutation→red assertion targets named for every probe-mapped test (T058 table).
- Dual-backend (local/sqlite observable-identical, NFR-004) stated in every behavior-test task's 出处/验收 or via the global dual-backend rule.
- No deliverable outside frozen v2.0 C-list was added; plan-coverage-map-only items were consumed as consumption rows with ledger provenance (section D), per the C-12 duty clause ("按消費項补入并標 ledger 出處——非 silent").