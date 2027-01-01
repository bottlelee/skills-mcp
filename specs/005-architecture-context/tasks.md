# Tasks: Living Architecture Context — Architecture Map, Dispatch Injection & Drift Dual Defense

**Input**: [Design documents](./) — plan.md (D1–D9, r010 rework absorption), spec.md (US1–US3; FR-001..013 / SC-001..006), data-model.md (§1.1–§1.6), contracts/ (architecture-map / layout-consistency / dispatch-injection / commit-discipline), quickstart.md (Q1–Q9), research.md (E1–E12, R1–R7), triage-log.md (r009 verdicts), hyperdrive-state.md (r011 N1–N3 + user ruling)

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/, quickstart.md — all present; plan gate PASS (r011, blocking=0) + user-approved; N1–N3 disposition = user ruling "記錄＋implement 順修".

**Tests**: INCLUDED — FR-006..FR-008 mandate an automated check (`tests/unit/test_layout_consistency.py`, layout-consistency-contract §7). Hyperdrive rule 21 two-phase dispatch applies to EVERY task: 段 A blind test author (materials = spec/plan/tasks + design contracts; rule 18 barrier excludes process history) + 段 B implementer (段 A tests are the acceptance baseline — no weakening, rule 10). Tasks without a testable surface are marked **phase-fallback expected** (段 A records the rationale in the run anchor; 段 B follows the normal flow).

**Organization**: tasks grouped by user story (US1 map P1 / US2 drift dual-defense P2 / US3 dispatch injection P3). NOTE: US2's second defense line (FR-009/SC-005, the commit-discipline clause) physically lands in Phase 5's single joint skill proposal per plan D8/D9 + the r010 one-proposal ruling — the FR/SC coverage matrix maps it there.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: US1 / US2 / US3 (Setup, Foundational, Polish carry no story label)
- **🔴 RED-first**: test task — the test MUST be observed failing for the intended reason BEFORE its implementation lands; red evidence recorded in the implement run (hyperdrive rule 12a)
- **Depends**: explicit prerequisite task ids — the implement dependency gate must NOT dispatch a task whose `Depends` are not verified
- Per-task sub-bullets carry 測面 (the testable surface 段 A can write from spec/plan/contracts), phase-fallback expectation, and cautions

## Global rules (bind every task)

1. **Delivery verdict** = `make test` all-green in the container (Constitution Principle I; FR-007/SC-003). Host-side pytest (quickstart Q2) is iteration only.
2. **Scope guardrails** (spec Scope Boundaries; plan Constraints): ZERO edits to `src/**` (no runtime change); NO edits to `.opencode/commands/**` or `.specify/**` (FR-012 — Spec Kit official assets read-only); no external platform, no C4-style layering (FR-013); the `Dockerfile` COPY edit is a build-manifest enabler only (Principle I; plan D4).
3. **Skill governance** (Constitution Principle II; FR-011): live `speckit-hyperdrive` changes ONLY via `propose_skill_change` → full diff shown to user → explicit user consent → `apply_skill_change`; direct live-store edits forbidden; EXACTLY ONE proposal carries both the rule-1 and rule-7 texts (plan D8/D9; r010 ruling — two parallel proposals against the same skill invalidate each other); the repo-root `skills/speckit-hyperdrive.md` mirror syncs by ordinary git commit (mirror = repo content; AGENTS.md gotcha).
4. **Frozen files** (this feature): `spec.md`, `plan.md`, `research.md`, `data-model.md`, `events.jsonl`, `open-questions.jsonl`, `hyperdrive-state.md`, `triage-log.md` — read-only at implement. **Authorized bounded edits** (user ruling at the r011 gate + plan D7): `contracts/commit-discipline-contract.md` (N1 note), `contracts/dispatch-injection-contract.md` (N2 note, N3 clarification, N_land value), `quickstart.md` (Q6 N_land) — line-level additive only, no structural rewrite; no other contract/artifact changes.
5. **Two-phase dispatch** (hyperdrive rule 21): every task = 段 A blind test author + 段 B implementer; RED evidence for 🔴 tasks recorded per rule 12a; verifier dispatches remain read-only (rule 12c).
6. **Workdir discipline** (hyperdrive rule 11): scratch/probe artifacts under `<workdir>/.tmp/` (T008 runner, T011 scratch-branch work) — never system temp dirs; workdir locked to the repo root.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: verify the delivery-gate baseline BEFORE the feature adds to it — FR-007's ship-green claim is honest only against a working, green baseline (and surfaces host/image version skew early: host venv 3.14 vs image python:3.12-slim, AGENTS.md gotcha).

- [x] T001 Baseline delivery-gate run: `make test` (Makefile:17-19) all-green before any feature change; record the result in the run anchor. **FR-007, SC-003** (precondition) — Depends: none (start immediately)
  - 測面: none — mechanical. **phase-fallback expected** (段 A records rationale; 段 B = run + record).
  - Baseline RED ⇒ halt + open-questions: pre-existing breakage is out of scope — do NOT silently fix; route via triage.

**Checkpoint**: gate baseline green; story work may begin.

---

## Phase 2: Foundational (Blocking Prerequisites)

**⚠️ Note — no foundational tasks by design**: this feature builds no shared infrastructure beyond the user stories. The blocking shared artifact (the `ARCHITECTURE.md` map) is delivered in Phase 3 (US1, P1) per the spec's own prioritization ("the first-class artifact everything else builds on"), and the shared canonical-key spec is implemented exactly once inside T004's check module (layout-consistency-contract §2 — the single normalization spec for every consumer). Dependency order is therefore carried by the story phases + the Dependencies section below: US2/US3 consume US1's artifact.

---

## Phase 3: User Story 1 — Living architecture map (Priority: P1) 🎯 MVP

**Goal**: a single container-level `ARCHITECTURE.md` at the repo root — per-component responsibilities, boundary rules (owns / does-NOT-own / allowed dependency directions), reusable-infrastructure inventory — versioned with the code and discoverable from `AGENTS.md`.

**Independent Test**: the artifact exists as plain text in the repo; a reviewer verifies every source-tree component has a responsibility + boundary entry and the reusable-infrastructure inventory is present; Q9 caps hold (single file, ≤300 lines, ≤3000 words, exactly the four `##` sections in order); "which component owns X?" / "does reusable infrastructure for Y already exist?" are answerable from the artifact alone (US1-AS1..AS4). Value delivered on its own, before any check or injection lands.

### Implementation for User Story 1

- [x] T002 [P] [US1] Author `ARCHITECTURE.md` (repo root) per contracts/architecture-map-contract.md: exactly four `##` sections in fixed order — `Overview` / `Components` / `Reusable infrastructure` / `Boundary rules` (map contract §2); `Components` = one Markdown table row per coverage-set member (21 at ship — research E4), backticked canonical path as first cell + Responsibility + Owns/Does-NOT-own + Depends-on columns (map contract §3); `Reusable infrastructure` = `capability — owning path(s)` inventory covering AT MINIMUM the spec-named capabilities: storage backends, locking/atomic writes, diff, index generation, merge candidates, frontmatter/validation/secret-scan, two-phase propose/apply orchestration, workflow ledger, HTTP dispatch/auth, config (map contract §2 row 3; US1-AS3); `Boundary rules` = allowed dependency edges stated as rules, including `workflow/` never imports `store/` (existing FR-024 boundary; research E9). Data-model citations (canonical field refs): `ArchitectureMap.path` (data-model.md §1.1 — `ARCHITECTURE.md`, repo root), `ArchitectureMap.sections` (§1.1 — exactly four, fixed order), `ArchitectureMap.component_entries` (§1.1 — one per coverage-set member, 21 at ship), `ArchitectureMap.infrastructure_inventory` (§1.1 — `{capability, pointer}`), `ArchitectureMap.size` (§1.1 — pinned caps: ≤300 lines, ≤3000 words, one `ARCHITECTURE*.md` at root, exactly the four `##` sections in order), `Component.path` (§1.2 — canonical key form: module = path as spelled, NO trailing slash; package = directory containing `__init__.py` + exactly ONE trailing slash; byte-identical to coverage-set keys), `Component.kind` (§1.2 — decided by the tree, never by the path token's spelling), `Component.responsibility` / `Component.owns` / `Component.not_owns` (§1.2 — all non-empty; owns AND explicit does-not-own), `Component.depends_on` (§1.2 — allowed directions only, consistent with the verified import graph E9; `workflow/` must never list `store/`). Anti-contract (map contract §5): no C4/layering, no external-platform references, no hand-maintained derived state; `tests/`/root files/`templates/`/`skills/`/`specs/` may appear in prose only, never as component entries (research R2). FR-001 note: same-git-history provenance is intrinsic (root artifact committed with the code — map contract §1; US1-AS2 traceable via `git log ARCHITECTURE.md`). **FR-001, FR-002, FR-003, FR-004, FR-013, SC-001, SC-006** — Depends: T001
  - 測面 (段 A): (a) Q9 executable caps (quickstart Q9 — `ls ARCHITECTURE*.md | wc -l` = 1; `wc -l` ≤ 300; `wc -w` ≤ 3000; `grep -n '^## '` = exactly the four sections in order); (b) structural checks — four sections present + ordered; Components table parseable (header + separator + ≥1 data row); every coverage-set member (layout contract §2 enumeration) has a row; every row's Responsibility + Owns/Does-NOT-own cells non-empty; no out-of-set rows; no `workflow/` → `store/` dependency listed. RED-first natural: pre-authoring, assertion (a) fails (file count 0 ≠ 1).
  - Prose quality is reviewer-owned (layout contract §8 anti-contract — mechanical checks verify the structural floor only); plan "Open items for the gate" item 1 delegates per-component sentences to this task, bounded by the map contract.
- [x] T003 [P] [US1] Add a discoverability pointer to `AGENTS.md` (repo-root agent-guidance entry point): a one-hop reference to `ARCHITECTURE.md` as the system-level context reference (component responsibilities, boundary rules, reusable infrastructure), so a task executor finds it without prior knowledge (FR-005; plan D1 — root placement makes the pointer one-hop; research E11 — AGENTS.md is repo-owned guidance, NOT a Spec Kit official asset, so the edit is inside guardrails). Wording/placement is task-level discretion (plan delegates prose; suggested placement: beside the README pointer in "What this repo is"). **FR-005** — Depends: T001
  - 測面 (段 A): `grep -n ARCHITECTURE AGENTS.md` non-empty post-edit (RED pre-edit: absent). Mechanical presence check; wording quality reviewer-owned.

**Checkpoint (MVP)**: US1 independently testable — map exists, Q9 caps hold, reviewer answers US1-AS1..AS4 from the artifact alone.

---

## Phase 4: User Story 2 — Drift dual defense, automated line (Priority: P2)

**Goal**: README↔tree and map↔tree consistency enforced mechanically inside the container delivery gate; ship-green against the current tree (the pre-existing `workflow/` drift resolved, not grandfathered).

**Independent Test**: seed an intentional README↔tree mismatch → the delivery gate goes red naming the mismatched entries; revert → green (US2-AS1..AS3; quickstart Q3/Q4/Q5). The commit-discipline clause (US2's second line, FR-009/SC-005) lands in Phase 5's joint proposal per plan D8/D9 + the r010 ruling — see T009/T011 and the coverage matrix.

### Tests for User Story 2 (🔴 RED-first; test-as-deliverable)

- [x] T004 [P] [US2] 🔴 Author `tests/unit/test_layout_consistency.py` — the consistency check (Check A + Check B + fail-closed failure classes), implemented exactly once. Normative references: layout-consistency-contract §2 (coverage set + canonical key — the SINGLE normalization spec for every consumer: module = path as spelled, no trailing slash; package = directory containing `__init__.py` → key `dir/` with exactly one trailing slash; kind decided by the tree, never by token spelling; `__init__.py` markers skipped; `__pycache__`/`*.pyc`/fixtures excluded; root `src/mcp_skills/` is the enumeration anchor, not an entry), §3 (README normalization: `## Project layout` heading + first fenced ```text block; indentation-stack walk; strip tree glyphs `├ └ │ ─` + trailing `#` comments; tokens outside `src/` ignored — not errors), §4 (Check A: `src_lines` ≡ `tree_set` set equality; failure names EVERY mismatched entry in both directions — `in tree but not documented` / `documented but not in tree`), §5 (Check B: `ARCHITECTURE.md` Components-table backticked first cells normalized to canonical keys; `map_set` ≡ `tree_set`; plus non-empty Responsibility + boundary cells — structural floor), §6 (failure classes F-0..F-5, ALL fail-closed, each red message naming its reason: F-0 missing artifact / F-1 section missing / F-2 block missing-unparseable / F-3 unnormalizable line (names line no. + content) / F-4 set mismatch (names every entry) / F-5 empty cell (names row path); no class may downgrade to pass/skip/partial — deliberate divergence from the 004 skip-with-reason precedent, research E10, because the spec requires "never passes silently"), §7 (pure repo-file test — no storage, no network, no server; NOT dual-backend parametrized; joins `pytest -q tests` automatically — NO Makefile change). Data-model citations: `LayoutContract.source` (data-model.md §1.3 — heading + first fenced block), `LayoutContract.src_lines` (§1.3 — canonical keys of resolved src entries, the only compared subset), `LayoutContract.tree_set` (§1.3 — pinned coverage set computed from the filesystem), `LayoutContract.relation` (§1.3 — set equality, any asymmetry fails), `CoverageSet` (§1.4 — enumeration algorithm; ship-time cardinality 21 — assert it). **FR-006, FR-007, SC-001, SC-002** — Depends: T001, T002 (map present — clean red attribution)
  - 測面: the module IS the test (test-as-deliverable). 段 A writes it blind from spec/plan/tasks + layout contract + data-model (rule 18 barrier: design contracts are reference material; process history excluded). **RED evidence (rule 12a)**: at authoring time Check A is RED — F-4 naming `src/mcp_skills/workflow/` + its 6 modules (the pre-existing drift — FR-008's known instance); Check B green iff T002's map is complete (hard dep T002 — clean red attribution). Record the red run output in the implement run.
  - 段 B scope: confirm the module's red matches contract §6 classes exactly (no spurious reds), integrate host-side (Q2); driving to green is T005's (README) + T006's (Dockerfile) job — assertions NOT weakened (rule 10).
  - Host-side iteration (Q2): `.venv/bin/python -m pytest -q tests/unit/test_layout_consistency.py`; delivery verdict stays `make test` (global rule 1).
- [x] T005 [US2] Resolve the pre-existing README drift: in `README.md` `## Project layout` fenced block (README.md:273-299 region), add the `workflow/` package line + its 6 module lines (`contract.py`, `fold.py`, `gate.py`, `ledger.py`, `paths.py`, `service.py` — tree per research E3/E4; no `__init__.py` lines, matching the block's existing style for `store/`), comments in the block's established voice. No other layout-block edits (`store/` children already match the tree exactly — E3). FR-008: pre-existing drift resolved at ship, not grandfathered; SC-003: zero drift at delivery. Green-flips T004's Check A. **FR-008, SC-003** — Depends: T004
  - 測面 (段 B acceptance): T004 Check A green post-edit; quickstart Q3 — seed `touch src/mcp_skills/_drift_probe.py` → RED naming it under "in tree but not documented" → revert → green (named-red-and-recover = SC-002 catch-rate proof).
  - Not [P]-eligible: strictly sequential after T004 (green-flip consumes T004's red evidence) — r016 F6 resolution.
  - Caution: the Q3 `_drift_probe.py` probe must NOT be committed; probe lifecycle lives inside one verification run.
- [x] T006 [P] [US2] Add `ARCHITECTURE.md` to the delivery image: `Dockerfile` line 25 → `COPY pyproject.toml README.md ARCHITECTURE.md ./` (plan D4 — build-manifest enabler for the in-container check, Principle I; precedent: README already ships for the 004 doc-surface tests, research E2/E10). Build-manifest only — no runtime/server behavior change (global rule 2). Without it, Check B reds fail-closed INSIDE the container (F-0: map absent from image) even when green host-side. **FR-007, FR-001** — Depends: T002 (COPY of an absent file breaks the build)
  - 測面: none — mechanical. **phase-fallback expected** (段 A records rationale; verification = Q1 image build succeeds + Check B finds the map in the image — exercised at T013).

**Checkpoint**: US2 automated line complete — `make test` green with Check A+B (Q1); seeded drift reds-and-recovers (Q3/Q4/Q5); ship condition FR-008/SC-003 proven.

---

## Phase 5: User Story 3 — Dispatch injection & audit; carries US2's clause (Priority: P3)

**Goal**: every hyperdrive dispatch carries the constitution + the FULL architecture map (rule-1 extension, fail-closed on unreadable OR content-invalid map), the archmap hash token rides the `run_dispatched` anchor free text (zero server change), and the commit-discipline clause (rule-7 extension) lands in the SAME single proposal.

**Independent Test**: after landing, dispatch materials contain constitution + map (US3-AS1/AS2 — inspect one dispatch's material); map unreadable/empty/garbage ⇒ dispatch aborts, control returns to user, failed precondition named (US3-AS3; Q7); ledger audit queries (Q6) show coverage ≡ 100% of the landing-boundary population (or "population empty" — no pass claim); the token grammar matrix passes (contract §2); the synthetic deletion verification flags an un-updated delete commit (Q8/SC-005).

### Implementation for User Story 3

- [x] T007 [P] [US3] Contract notes — user ruling (r011 gate): "記錄＋implement 順修". Bounded additive edits to the two feature contracts (authorized per global rule 4), each traceable to its boxer r011 finding. **FR-010, SC-004, SC-005** (note-level; user-ruling traceability) — Depends: none (artifact-independent; may proceed in parallel with US1/US2; gates T009):
  - **N1** (finding N1, LOW — SC-005) → `specs/005-architecture-context/contracts/commit-discipline-contract.md` §2.1 note: deletions introduced by merge-commit conflict resolution are invisible to the default `git log -M --diff-filter=ADR` query (merge commits are not diffed per-parent without `-m`); the backstop defense = Check B (map↔tree) reds at the next container gate run (dual-defense interaction, contract §3); record the widened variant `git log -m --diff-filter=ADR --name-status …` as an OPTIONAL supplement — default query stays as pinned.
  - **N2** (finding N2, LOW — SC-004) → `specs/005-architecture-context/contracts/dispatch-injection-contract.md` §3 note: events whose `skill_version` does not parse as `speckit-hyperdrive@<digits>` silently drop out of the pinned audit population — the intrinsic residual of the self-recorded landing boundary (the §3 filter defines this explicitly; accepted as residual, not a defect); record an optional sentinel query (population-external events with post-landing `at`/run timestamps) as an OPTIONAL residual detector.
  - **N3** (finding N3, LOW — FR-010/SC-004) → `specs/005-architecture-context/contracts/dispatch-injection-contract.md` §1.1 one-line clarification: the §1.1 preconditions are a **presence floor** (non-empty; four required sections present in fixed order; Components table parseable) — the **exactly-four** enforcement (any additional `##` heading fails) is the SC-006 caps' job (quickstart Q9 / map contract §3 rule 5), NOT the injection precondition; the two specs differ, direction-safe (Q9 is the stricter superset).
  - 測面 (段 A): presence of the three notes (grep for the N1/N2/N3 markers in the two contract files). Otherwise mechanical — **phase-fallback expected** beyond the presence check.
  - Line-level additive only (global rule 4); no structural rewrite. T009's proposal text absorbs these clarifications.
- [x] T008 [P] [US3] Token grammar conformance matrix (mandatory conformance probe — NO 🔴 marker: plan.md D7 baseline is conformance, "must pass against the shipped jq expressions"; the jq expressions are the approved frozen baseline, not an artifact this task implements, so no pre-implementation RED state exists — r016 F5 resolution) — run the shipped jq expressions (dispatch-injection-contract §2: detection `\\barchmap=[0-9a-f]{12}\\b`; extraction capture + `length == 12` assertion; all-tokens freshness variant `match(re; "g")`) against the MANDATORY 9-row matrix (contract §2 rows 1–9: canonical zh summary / bare token / 11-hex / 13-hex / uppercase hex / glued prefix `xarchmap=` / double token / trailing punctuation / underscore prefix `_archmap=`). Runner script under `.tmp/` (global rule 6; jq required). ANY row deviation BLOCKS T009 — **do NOT modify the canonical expressions**: dispatch-injection-contract §2 is the approved baseline and a unilateral edit breaks traceability (global rule 4's bounded-edit authorization does NOT extend to the expressions — r016 F2); stop, record the deviating row(s), route via triage / plan rework. **FR-010, SC-004** — Depends: none (parallel-eligible; gates T009)
  - r032 verified：9/9 ALL GREEN 復跑吻合（r041 conformance.sh 獨立重跑再確認）；三條 jq 表達式零改動——T009 blocking evidence 備妥
  - 測面: the matrix itself (段 A writes the runner + expected outcomes from contract §2 — blind authorship works; expressions + rows are the entire spec). **phase-fallback expected** (conformance probe — no implementation surface in this feature; 段 A records the rationale in the run anchor; the all-green 9-row output IS the blocking evidence).
  - Row 7 (double token): detection matches presence; the all-tokens variant MUST emit BOTH captures (writer-defect visibility) — assert 2 captures, not 1.
  - Record the 9-row pass output in the implement run anchor (blocking evidence for T009).
- [x] T009 [US3] Two-phase skill landing — ONE `speckit-hyperdrive` update proposal carrying BOTH rule texts (Constitution Principle II; FR-011; plan D8/D9; r010 one-proposal ruling — global rule 3). **Human-gated**: the dispatch prepares + proposes + shows the FULL diff; `apply_skill_change` waits for explicit user consent relayed via the orchestrator — no self-apply, ever. **FR-009, FR-010, FR-011, SC-004, SC-005** — Depends: T002 (map exists — injection target), T004, T005, T006 (US2 batch green — the scheduler-readable form of the P2 → P3 phase precondition; batch green is the precondition for the post-apply regression expectation, rule 13 — r016 F3: explicit, so a Depends-only scheduler can never dispatch T009 early), T007 (clarifications folded in), T008 (matrix passes — blocking):
  - r041 verified：單一提案經用戶裁決 apply——speckit-hyperdrive v24→v25、N_land=25（apply 实回；commit f137daf）
  - Rule-1 extension text (FR-010) derived from dispatch-injection-contract §1–§4: constitution injection UNCHANGED + **full `ARCHITECTURE.md` text on every dispatch, every task type, no gradation** (§1); **content preconditions on ONE bytes snapshot** — non-empty, four required sections present in fixed order, Components table parseable; any failure ⇒ the SAME fail-closed branch as unreadable: abort, return control to user, message NAMES the failed precondition (§1.1, incl. T007's N3 presence-floor clarification); snapshot = single read consumed by validation + hashing + injection — no re-read (TOCTOU guard); **hash** `sha256(snapshot)[:12]` lowercase hex (same derivation as the `constitution_hash` convention, research E6/E8); **token** `archmap=<12-hex>` appended to `run_dispatched.payload.anchor.summary` free text — writer placement: last element, one-space separator when summary non-empty, nothing after, exactly one token (replace, never double-append); closed schemas untouched (no new payload key, no `anchor` subkey, `contract.py` NOT edited — §2/§4); audit mechanism quoted (boundary-pinned population, both counts same filter, denominator 0 ⇒ "population empty", no backfill — §3, with T007's N2 residual note).
  - Rule-7 extension text (FR-009 — US2's second defense line) derived from commit-discipline-contract §1–§2: any commit changing `src/` structure (add/remove module/package at coverage granularity, or dependency-direction reversal) ⇒ `ARCHITECTURE.md` update in the SAME commit (content precondition on step ④; five-step timing + `commit_landed` semantics unchanged); two-class audit — add/remove class mechanically via `git log -M --diff-filter=ADR --name-status` over `src/mcp_skills` + coverage-set filter + `git show --stat <sha> | grep ARCHITECTURE.md` (incl. T007's N1 merge-commit note); dependency-direction class = reviewer judgment against the clause at retrospective (violations route via gate/triage); no mechanical git hook.
  - Flow: `propose_skill_change` → show FULL diff to user → explicit consent → `apply_skill_change` → **record the apply-returned version suffix as N_land** (expected 25 per contract §3 — verify the ACTUAL value; consumed by T010/T012).
  - 測面: proposal existence + diff content checkable against contracts §1–§4 (dispatch) / §1–§2 (commit) — reviewer-owned text conformance; apply response carries N_land (mechanical). **phase-fallback expected** for the apply mechanics; rule-text conformance is the human/reviewer gate (user consent + boxer).
  - Post-apply regression per rule 13 (`make test` green) is folded into T013 (map + check ship before apply, so green is expected; red ⇒ rollback per rule 13 + open-questions).
- [x] T010 [US3] Post-apply write-in: (a) sync the repo-root mirror `skills/speckit-hyperdrive.md` to the applied live version (frontmatter `version`/`updated` per the apply response; body = rule 1/7 text as applied) by ordinary git commit — mirror is repo content; live store NEVER edited directly (global rule 3; AGENTS.md gotcha); (b) write the verified N_land into `contracts/dispatch-injection-contract.md` §3 (every jq occurrence replacing placeholder `25`) and `quickstart.md` Q6 (plan D7 — "the implement stage verifies the actual returned value and writes it into the shipped commands"; both coverage and freshness queries). **FR-011, SC-004** — Depends: T009
  - r041 verified（commit f137daf）：mirror 同步 v25（frontmatter 依 apply 回傳）；N_land=25（apply 实回）與 contract §3／Q6 jq 本體數值相符
  - 測面: mirror body matches the applied text (diff review) + `grep -c` for the placeholder-25 in contract §3 / Q6 = 0 post-write (mechanical). **phase-fallback expected** (no pytest surface; verification = diff inspection + T012's Q6 run against the pinned N_land).
- [x] T011 [US3] 🔴 SC-005 synthetic deletion verification — MANDATORY AT LANDING (commit-discipline-contract §2.1; quickstart Q8): prove the §2.1 audit query catches DELETIONS (the hole `--diff-filter=AR` left). On a scratch branch: C1 = add probe module `src/mcp_skills/_audit_probe.py` + its `ARCHITECTURE.md` map row (compliant pair, one commit); C2 = delete the probe module WITHOUT touching the map (one commit); run the contract §2.1 query ⇒ C2 MUST appear (a `D` line) AND `git show --stat C2 | grep ARCHITECTURE.md` MUST FAIL ⇒ flagged as violation; positive control ⇒ the same deletion WITH the map row removed in the same commit is listed and the grep passes; delete the scratch branch — ZERO residue on the feature branch (global rule 6; scratch commits are transient). **If C2 is not flagged ⇒ the audit is broken — stop the SC-005 declaration, record open-questions, route via triage** (contract §2.1 step 4). **FR-009, SC-005** — Depends: T009 (SC-005 landing milestone), T010 (git-state hygiene — clean tree; not concurrent with other branch-switching tasks)
  - r043 verified：SC-005 審計抓删除——C2 列 D 行＋grep ARCHITECTURE.md FAIL→違規標記；positive control 通過；主倉零殘留
  - 測面: the scenario itself (段 A authors the probe script from contract §2.1 steps 1–4 + expected outcomes — blind authorship works).
  - Probe file + map row exist ONLY on the scratch branch; the feature branch's `src/**` stays untouched (global rule 2).

**Checkpoint**: injection landed (live skill at the new version), audit boundary pinned (N_land), mirror synced, SC-005 audit proven; every subsequent dispatch in this feature's remaining runs is a live SC-004 population member.

---

## Phase 6: Polish & Cross-Cutting Concerns

- [x] T012 Post-landing workflow validation (quickstart Q6 + Q7). **FR-010, SC-004** — Depends: T009, T010, T011 (serialized after T011 — r016 F4: T011's scratch branch / working-tree mutation / transient map-row must NOT race T012's `ARCHITECTURE.md` hash computation and dispatch validation; hard gate, no parallelism):
  - r043 verified：Q6 coverage 100%（分母1/分子1，N_land=25）＋Q7 五樁 abort 实烧實錄（硬完成條件滿足）
  - **Q6 (SC-004 audit)**: run the pinned coverage queries (denominator + numerator, SAME landing-boundary filter, verified N_land from T010) + freshness (every token ≡ `sha256sum ARCHITECTURE.md | cut -c1-12`) against `specs/005-architecture-context/events.jsonl` — counts equal ⇒ 100% post-landing coverage; denominator 0 ⇒ report "population empty", NO pass claim (contract §3 vacuous case). Also inspect one dispatch's material: constitution + full architecture map present (US3-AS1/AS2).
  - **Q7 (fail-closed, US3-AS3)**: three cases per quickstart — (1) map moved away ⇒ abort; (2) `touch ARCHITECTURE.md` (empty) ⇒ abort; (3) garbage/incomplete content (e.g. `# ARCHITECTURE` only, or broken Components table) ⇒ abort, message names the failed precondition (contract §1.1); restore the map after each case. Workflow-layer verification: rule text in the applied skill (T010 mirror) + **observed** fail-closed dispatch recorded in events.jsonl — NOT a unit test (Q7 note). **Hard completion condition (r016 F1 / OQ-002 resolution)**: all three abort observations MUST actually be executed and recorded (map missing / empty / corrupt content → fail-closed dispatch abort each naming the failed precondition). Rule-text verification alone is NOT a substitute for observation; do NOT fabricate observations.
  - 測面: Q6 query outputs (counts, hash match) + Q7 abort observations — recorded in the run anchor. Mechanical execution; no new test code.
  - Q7 observation may ride the orchestrator's subsequent dispatches (batch verifier / final validation) with a deliberately broken map state in a controlled window. If no controlled observation is feasible within the implement window, T012 stays INCOMPLETE: it blocks T013/ship and routes via triage — no plan-substitute, no rule-text-substitute (r016 F1).
- [x] T013 Final ship validation sweep. **FR-007, FR-012, FR-013, SC-002, SC-003, SC-006** — Depends: T001–T012 (all):
  - r044 verified：Q1 容器門 1283 passed/8 skipped/0 failed EXIT=0（兩次獨立運行）；FR-012 四敏感路徑 0 改動；Q9 五斷言全 PASS；Q3/Q4/Q5 紅綠重跑
  - **Q1**: `make test` all-green (container gate; FR-007/SC-003 ship condition; also satisfies rule 13's post-apply regression).
  - **FR-012 compliance**: `git diff <feature-base>..HEAD --stat` shows `.opencode/` and `.specify/` untouched; ZERO `src/**` edits; `Makefile` untouched; `skills/speckit-hyperdrive-ledger.md` untouched (anchor shape untouched — research E7).
  - **FR-013/SC-006**: Q9 assertions (one `ARCHITECTURE*.md` at root; ≤300 lines; ≤3000 words; exactly the four `##` headings in order) + no external-platform references in the map (map contract §1/§5).
  - **Done-when re-run (Q3/Q4/Q5)**: named-red-and-recover cycles re-executed for the record (already exercised by T004/T005 — this is the closing sweep per the quickstart Done-when checklist).
  - 測面: gate output + diff-scope check + Q9 outputs — all mechanical; recorded in the final run anchor. **phase-fallback expected** (no new test code).

---

## Dependencies & Execution Order

### Phase dependencies

- **Setup (T001)**: no dependencies — start immediately.
- **Foundational (Phase 2)**: empty by design (see note) — US1 starts after Setup.
- **US1 (T002, T003)**: after T001; T002 ∥ T003 (different files).
- **US2 (T004 → T005; T006 ∥)**: T004 after T001 + T002 (map present — clean red attribution), [P]-eligible with other batches once T001+T002 verified (different files — r016 F6); T005 after T004 (green-flip — strictly sequential, NOT parallel-eligible); T006 after T002 (COPY needs the file) — [P], parallel-eligible with T004 (different files).
- **US3 (T007, T008 → T009 → T010 → T011 → T012)**: T007/T008 are artifact-independent (no US1/US2 dependency) — may proceed in parallel with US1/US2 at any time before T009; T009 after T002 + T004 + T005 + T006 + T007 + T008 (US2 batch green + matrix blocking — r016 F3: all scheduler-enforced via Depends) — human-gated apply; T010 after T009; T011 after T009 + T010 (git-state hygiene).
- **Polish (T012 after T009 + T010 + T011; T013 after all)**: T011 → T012 serialized (r016 F4 — T011's scratch-branch / transient map-row state must not race T012's hash computation + dispatch validation); final sweep.

### Critical path

```text
T001 → T002 → T004 → T005 → (container green: + T006) → T009 → T010 → T011 → T012 → T013
T007/T008 overlap US1/US2 entirely; T011 → T012 serialized (r016 F4 — scratch-branch/map-row
transient state vs hash-computation race).
```

### Shared-file serialization

- `contracts/dispatch-injection-contract.md`: T007 (N2/N3 notes) → T010 (N_land write-in) — serialized by dependency.
- `contracts/commit-discipline-contract.md`: T007 only. `quickstart.md`: T010 only.
- `ARCHITECTURE.md`: T002 (authoring) then T011 (scratch-branch map row — transient, discarded; feature branch never modified by T011); T012 reads the map only after T011 completes (serialized — r016 F4).
- `AGENTS.md`: T003 only. `README.md`: T005 only. `Dockerfile`: T006 only. `tests/unit/test_layout_consistency.py`: T004 only. `skills/speckit-hyperdrive.md`: T010 only.

### Parallel execution example (post-T001; batches respect the rule-2 parallel cap N=3)

```text
batch 1: T002 ∥ T003 ∥ T007            (ARCHITECTURE.md ∥ AGENTS.md ∥ contract notes)
batch 2: T008 ∥ T004                   (jq matrix ∥ check module — needs T002)
batch 3: T005 ∥ T006                   (README fix ∥ Dockerfile COPY — T005 sequential after T004)
batch 4: T009 (human-gated; needs T002+T004+T005+T006+T007+T008 — all green)
batch 5: T010 → T011 → T012 → T013    (serialized — T011 before T012, r016 F4)
```

---

## FR/SC → task coverage matrix (self-check)

| Requirement | Carrying task(s) |
|---|---|
| FR-001 same-repo versioning | T002 (root artifact, git-history provenance), T006 (ships in image) |
| FR-002 per-component responsibility | T002 (entries), T004 (Check B enforcement) |
| FR-003 boundary rules | T002 (owns/does-NOT-own/depends cells + Boundary rules section) |
| FR-004 infrastructure inventory | T002 (Reusable infrastructure section, spec-named capabilities) |
| FR-005 discoverability | T003 (AGENTS.md pointer) |
| FR-006 README↔tree check | T004 (Check A), T005 (ship-green) |
| FR-007 container gate | T001 (baseline), T004 (module joins gate), T006 (map in image), T013 (Q1 green) |
| FR-008 ship-green, drift resolved | T004 (red evidence: drift caught), T005 (workflow/ fix) |
| FR-009 same-commit clause | T009 (rule-7 text in joint proposal), T011 (synthetic verification) |
| FR-010 injection + fail-closed | T007 (N3 clarification), T008 (matrix), T009 (rule-1 text), T012 (Q6/Q7 validation) |
| FR-011 two-phase skill writes | T009 (propose→consent→apply), T010 (mirror sync) |
| FR-012 no official assets | T013 (scope-compliance diff check) + global rule 2 (binding) |
| FR-013 no platform / no C4 | T002 (single-doc anti-contract), T013 (Q9 headings + no platform refs) |
| SC-001 coverage 100% | T002 (21-entry set equality), T004 (Check B mechanical) |
| SC-002 drift caught + named | T004 (failure classes name entries), T005/T013 (Q3 red-and-recover) |
| SC-003 zero drift at delivery | T001/T013 (gate green), T005 (ship-green) |
| SC-004 context delivery auditable | T007 (N2 note), T008 (matrix), T009 (token mechanism), T010 (N_land pin), T012 (Q6) |
| SC-005 same-commit discipline | T007 (N1 note), T009 (two-class audit), T011 (mandatory synthetic check) |
| SC-006 lightweight | T002 (caps at authoring), T013 (Q9 validation closure) |

Every FR-001..013 and SC-001..006 maps to at least one task. ✓

---

## Implementation Strategy

### MVP First (User Story 1 only)

1. Complete T001 (baseline) → 2. Complete T002 (+ T003): map authored, Q9 caps hold → 3. **STOP and VALIDATE**: reviewer answers US1-AS1..AS4 from the artifact alone; the map is independently valuable even before checks/injection land.

### Incremental Delivery

1. Setup + US1 → map delivered (MVP) → 2. US2 → `make test` ships the check, ship-green proven (Q1) → 3. US3 → injection + clause landed via the two-phase flow, audit boundary pinned (Q6/Q7/Q8), mirror synced → 4. Polish → final sweep (T013) = ship verdict. Each phase adds value without breaking the previous one.

### Two-phase dispatch notes (hyperdrive rule 21)

- 🔴 RED-first tasks (T004, T011): 段 A blind test author produces the test artifact; red evidence recorded pre-implementation (rule 12a). T008 is NOT 🔴 — it is a mandatory conformance probe against the approved baseline expressions (no implementation surface; r016 F5).
- **phase-fallback expected** (T001, T006, T008, T010, T013 + T007's non-presence aspects): 段 A records the no-testable-surface rationale in the run anchor; 段 B follows the normal flow.
- Human-gated (T009 apply): the subagent prepares + proposes + shows the diff; consent is relayed via the orchestrator; no self-apply (Principle II).

## Notes

- [P] tasks = different files, no dependencies on incomplete tasks; batch per hyperdrive rule 2 (N=3 default).
- [Story] labels map to spec.md user stories; Setup/Foundational/Polish carry none.
- Verify tests red before implementing (🔴 tasks); commit after each task or logical group (rule 7 — implement batch = one commit per task batch).
- Stop at any checkpoint to validate the story independently.
- Avoid: vague tasks, same-file conflicts (see Shared-file serialization), cross-story dependencies that break independence.
- Branch: `006-architecture-context` (research E12 — authoritative for commits; the feature-dir numbering 005 is independent).
- Forbidden: edits to spec.md/plan.md/data-model.md/research.md/ledgers (global rule 4); direct live-store skill edits (Principle II); `src/**` edits (global rule 2); scratch residue on the feature branch (T011 commits are transient only).