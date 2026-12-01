---

description: "Task list template for feature implementation"
---

# Tasks: Skills MCP Server

**Input**: Design documents from `specs/001-skills-mcp-server/`
(`plan.md`, `spec.md`, `data-model.md`, `contracts/`, `research.md`, `quickstart.md`).

**Prerequisites**: `plan.md` (required), `spec.md` (required for user stories),
`data-model.md`, `contracts/`, `research.md`.

**Tests**: **REQUIRED, not optional.** Constitution Principle I (Container-First Test
Gate) and Success Criteria SC-008 mandate a complete passing suite delivered inside a
container. The implementation (`src/mcp_skills/`) is substantially built; the open gaps
in `plan.md`/`research.md` (`GAP G1`, `GAP G2`) are the **missing test suite, `Dockerfile`,
`Makefile`, and `README.md`**. Every phase below authors tests against the already-implemented
service layer, both storage backends, and the transport surface.

**Organization**: Tasks are grouped by user story (US1–US6, priority order from `spec.md`)
so each story's coverage can be added and validated independently, then gated by the
container delivery pipeline. All tests are **dual-backend parametrized** over the `local`
(LocalFS) and `sqlite` (WAL) backends behind `StoreBackend` (`data-model.md` §1–§7: the
domain model is identical across backends; only the storage primitive differs).

## Format: `- [ ] [ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies).
- **[Story]**: Which user story this task belongs to (US1–US6). Setup / Foundational /
  Polish phases carry no story label.
- Include exact file paths in descriptions.

## Path Conventions

Single project at repository root: `src/mcp_skills/`, `tests/{unit,integration,e2e}/`,
`templates/`, `skills/`, `Dockerfile`, `Makefile`, `README.md`.

<!--
  ============================================================================
  These are REAL tasks derived from the design documents, replacing the template
  samples. The feature code exists; this plan closes the GAP G1/G2 deliverables
  (test suite + container gate) and the missing README.md (referenced by
  pyproject.toml `readme = "README.md"`, so the package build fails without it).
  ============================================================================
-->

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Fix the broken package metadata and lay down the repo-level docs / gate
scaffolding that every later phase depends on.

- [X] T001 Create `README.md` at repo root: feature overview, the discover→load→execute→review→evolve loop, two scopes (`global`/`project`), the mandatory two-phase write flow, env-var table (from `contracts/transport.md`), and the container gate (`make test`). **Required because `pyproject.toml` sets `readme = "README.md"` — the build/install fails without it.**
- [X] T002 Create `.dockerignore` (exclude `.venv/`, `__pycache__/`, `.git/`, `specs/`, `docs/`, `vendor/` wheels are re-fetched or vendored in-image) so the image build is reproducible and lean.
- [X] T003 [P] Confirm `[tool.pytest.ini_options]` in `pyproject.toml` (`testpaths = ["tests"]`, `addopts = "-q"`) and the `[test]` optional-dependencies (`pytest>=8.0`, `httpx>=0.27`) are present and sufficient; add a `conftest`-friendly root-dir note in `tests/conftest.py` if needed.

**Checkpoint**: Package metadata is valid (`pip install -e .` resolves); repo docs and gate scaffold in place.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The test harness that ALL user-story test phases depend on. No test phase can
proceed until dual-backend fixtures and helpers exist, and until the container delivery
pipeline (`Makefile` + `Dockerfile`) is scaffolded so `make test` is the verdict.

**⚠️ CRITICAL**: No user-story test can run or be trusted until the `backend` fixture
proves both backends behave identically (this is what `data-model.md` §1–§7 asserts) and
until `make test` exists as the container gate (Constitution Principle I).

- [X] T004 Create `tests/conftest.py` with a **dual-backend parametrized `backend` fixture**: for each of `("local", "sqlite")`, build a `Config` pointed at a `tmp_path_factory` home (local) / temp db file (`MCP_SKILLS_DATA`), enable the project scope, and return a `(config, SkillsService, kind)` triple via `store.make_backend`. Yield, then tear down temp dirs. This is the single most important test-infra task.
- [X] T005 Create `tests/helpers.py` with factories: `valid_skill_body()` (all `REQUIRED_SECTIONS` from `src/mcp_skills/store/skill.py`), `build_skill_content(slug, description, tags, body, **fm_overrides)` producing canonical-ready markdown, and `make_config(**overrides)` wrapping `load_config` with monkeypatched env. Shared by every test.
- [X] T006 [P] Scaffold `Dockerfile` (podman): `ARG BASE_IMAGE=python:3.12-slim`, install offline vendor wheels, `COPY src templates`, `pip install -e .[test]`, non-root user, `VOLUME ["/data"]`, default `http` entrypoint, and a **`HEALTHCHECK` in exec form** (`curl`/`python` against `/health`) — see `research.md` §3 (OCI drops HEALTHCHECK on podman 6.2.0, so build with `--format docker`).
- [X] T007 [P] Scaffold `Makefile`: `make test` builds the image and runs `pytest tests` inside it (the delivery/CI verdict, Constitution Principle I); also `make run`, `make shell`, `make build`. Document the equivalence to `podman build --format docker -t mcp-skills . && podman run --rm ... python3 -m pytest -q tests`.

**Checkpoint**: `backend` fixture works for both backends under host `pytest` (used for fast
iteration during development); `make test` pipeline is scaffolded and the image builds.

---

## Phase 3: User Story 1 — Discover & follow a matching skill (Priority: P1 · MVP) 🎯

**Goal**: The agent reads a lightweight `skills://index` (metadata only, no full text),
matches a skill to a task, loads its full text plus version history / a specific version,
and sees merge/dedup evidence on create. Covers FR-001, FR-002, FR-008, FR-009.

**Independent Test**: Given a scope seeded with skills, `index_markdown()` returns only
metadata (no body); `service._read_skill` returns full canonical text; `get_history` and
`get_version` return the timeline; `search_skills` filters by keyword/scope/tags; a create
proposal returns `merge_candidates`.

### Implementation for User Story 1

- [X] T010 [P] [US1] Unit: `split_markdown` round-trips through `build_canonical` and preserves `FM_ORDER` (`scope, version, created, updated, name, description, tags`) in `src/mcp_skills/store/skill.py`.
- [X] T011 [P] [US1] Unit: `compute_sha256` is deterministic over canonical bytes and server-owned frontmatter (`scope/version/created/updated`) is rewritten so agent-supplied values do not change the hash (`src/mcp_skills/store/skill.py`).
- [X] T012 [P] [US1] Unit: `validate_slug` enforces `^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$` and `name == slug` per `data-model.md` `Skill.skill_id` and `Skill.name` (`src/mcp_skills/store/skill.py`).
- [X] T013 [US1] Integration (dual-backend) in `tests/integration/test_us1_discovery.py`: `index_markdown()` lists name/description/ver/tags/runs/updated and contains **no** skill body text (FR-001 / SC-001); alphabetical within scope.
- [X] T014 [US1] Integration (dual-backend) in `tests/integration/test_us1_discovery.py`: reading `skills://skill/<scope>/<name>` returns full canonical Markdown (FR-002); `get_history` returns the version table and `get_version` returns a specific `v<N>` (and `VERSION_NOT_FOUND` when pruned).
- [X] T015 [US1] Integration (dual-backend) in `tests/integration/test_us1_discovery.py`: `search_skills` does case-insensitive substring over name+description+tags (FR-009), honours `scope` filter and exact multi-value `tags` filter, and the all-empty call returns the full scope set.
- [X] T016 [US1] Integration (dual-backend) in `tests/integration/test_us1_discovery.py`: `propose(action=create)` returns `merge_candidates` (`[{scope,name,relation,evidence,suggestion}]`, required on create) — FR-008.
- [X] T017 [P] [US1] Unit: `compute_merge_candidates` classifies `duplicate` / `subcase` / `related` at the threshold constants in `src/mcp_skills/store/merge.py` (pinned fixtures for each relation).

**Checkpoint**: US1 discovery path is fully covered and independently runnable across both backends.

---

## Phase 4: User Story 2 — Evolve a skill through a reviewed, user-approved change (Priority: P1)

**Goal**: Propose produces a diff but writes nothing; only after explicit consent does apply
bump the version and record an audit entry; a concurrent change invalidates the proposal.
Covers FR-004, FR-005, FR-007, FR-018.

**Independent Test**: `propose(action=update)` leaves the skill file byte-identical; the
user reviews the diff; `apply` bumps the version, appends `history.jsonl`, and writes an
`audit.jsonl` entry; changing the skill between propose and apply yields `PROPOSAL_STALE`.

### Implementation for User Story 2

- [X] T018 [US2] Integration (dual-backend) in `tests/integration/test_us2_propose_apply.py`: after `propose`, the stored skill content is **unchanged** — nothing is written before consent (FR-005 / SC-002).
- [X] T019 [US2] Integration (dual-backend): `propose` produces a unified `diff` and stable `base_sha256`/`content_sha256` hashes (`src/mcp_skills/store/diff.py`).
- [X] T020 [US2] Integration (dual-backend) in `tests/integration/test_us2_propose_apply.py`: `apply` after consent bumps `version` by +1, appends a `history` record (`action="update"`), and writes an `audit` entry with `op="apply"` and the proposal reference (FR-004 / FR-018), per `data-model.md` `Audit.op`.
- [X] T021 [US2] Integration (dual-backend) in `tests/integration/test_us2_propose_apply.py`: proposing content identical to current yields `NO_CHANGE` (no proposal); proposing a valid change and never calling apply keeps the skill at its prior version.
- [X] T022 [US2] Integration (dual-backend) in `tests/integration/test_us2_propose_apply.py`: modifying the skill between `propose` and `apply` fails with `PROPOSAL_STALE` (hash mismatch) — concurrent-edit staleness.
- [X] T023 [US2] Integration (dual-backend) in `tests/integration/test_us2_propose_apply.py`: applying one pending proposal for a skill invalidates sibling pending proposals for the same skill (returned as `invalidated`).
- [X] T024 [US2] Integration (dual-backend) in `tests/integration/test_us2_propose_apply.py`: proposal TTL expiry is lazy — `apply`/`list` after `expires` yields `PROPOSAL_EXPIRED`; `discard` sets `discarded` and writes an audit entry, per `data-model.md` `Proposal.expires`.
- [X] T025 [P] [US2] Unit in `tests/unit/test_us2_validation.py`: an update proposal whose content contains a secret produces a `warnings` entry and a pre-apply `validation` assessment object on the proposal (FR-007 / FR-016); the gate surfaces it as unvalidated (no silent apply).

**Checkpoint**: US2 two-phase review loop is covered end-to-end across both backends.

---

## Phase 5: User Story 3 — Create a new skill with dedup / merge guidance (Priority: P2)

**Goal**: Creating a new skill surfaces merge/dedup evidence; a duplicate/subcase guides the
user to update-the-instead of create; only with no overlap does creation proceed. Covers
FR-008, and the create-path capacity guidance of FR-010.

**Independent Test**: With no matching skill, `propose(create)` → `apply` creates it and it
appears in the index; with a duplicate, the proposal warns to update the existing skill.

### Implementation for User Story 3

- [X] T026 [US3] Integration (dual-backend) in `tests/integration/test_us3_create_dedup.py`: creating a skill with no overlap succeeds via `propose` → `apply`; the skill appears in `index_markdown()` and `search_skills`.
- [X] T027 [US3] Integration (dual-backend) in `tests/integration/test_us3_create_dedup.py`: creating when a `duplicate` or `subcase` already exists surfaces merge guidance in `warnings`/`merge_candidates` advising update-the-existing instead of create (FR-008).
- [X] T028 [US3] Integration (dual-backend): creating a slug that already exists in scope fails `PROPOSAL_STALE`; an invalid slug fails `INVALID_SLUG` per `data-model.md` `Skill.skill_id` (`src/mcp_skills/store/skill.py`).

**Checkpoint**: US3 create-with-dedup path is covered.

---

## Phase 6: User Story 4 — Record execution outcomes and use statistics to inform updates (Priority: P2)

**Goal**: Record runs, read back aggregate statistics + recent records, and use them as
*evidence* (not a verdict) for whether to propose an update. Covers FR-006, FR-007.

**Independent Test**: `record_skill_run` returns `{stats, recent[≤3]}`; a single failure is
not itself an update trigger; repeated same-direction deviations are evidence.

### Implementation for User Story 4

- [X] T029 [US4] Integration (dual-backend) in `tests/integration/test_us4_runs_stats.py`: `record_skill_run` returns `{ok, stats:{total,success,failure,partial,last_run}, recent:[≤3]}` (FR-006); invalid `outcome` fails `VALIDATION_ERROR` per `data-model.md` `Run.outcome` (`success|failure|partial`).
- [X] T030 [US4] Integration (dual-backend) in `tests/integration/test_us4_runs_stats.py`: `runs.jsonl` ring-buffer retention is identical across backends — local keeps the last N lines, sqlite deletes keeping the last N, both honoring `MCP_SKILLS_RUNS_LIMIT` (default 200) per `data-model.md` `Run` retention.
- [X] T031 [US4] Integration (dual-backend) in `tests/integration/test_us4_runs_stats.py`: FR-007 evidence semantics — a single one-off `failure` is not an update reason; repeated same-direction deviations are flagged as evidence by the pre-apply validation gate on an update proposal.

**Checkpoint**: US4 record/stats/evidence path is covered.

---

## Phase 7: User Story 5 — Govern library capacity with evidence, not auto-removal (Priority: P3)

**Goal**: Enforce a configurable per-scope cap; at/around the cap, surface eviction
candidates as evidence; never remove anything on its own. Covers FR-010, FR-011, FR-012.

**Independent Test**: With a scope at its cap, `propose(create)` returns `CAP_REACHED` +
`eviction_candidates`; the index shows `## cap pressure` at ≥90%; removal is a reversible
archive, never a hard delete.

### Implementation for User Story 5

- [X] T032 [US5] Integration (dual-backend) in `tests/integration/test_us5_capacity.py`: a scope at its active-skill cap refuses `propose(create)` with `CAP_REACHED` and a body containing `scope, count, cap, eviction_candidates, next` (FR-010).
- [X] T033 [US5] Integration (dual-backend) in `tests/integration/test_us5_capacity.py`: `CAP_REACHED` is also enforced at `apply`; the offending proposal stays `pending` so it can apply after an eviction.
- [X] T034 [US5] Integration (dual-backend): `eviction_candidates` are classified and ordered `never_run > stale > failing`, capped at 10, per `data-model.md` `Index` / `index.eviction_candidates`.
- [X] T035 [US5] Integration (dual-backend) in `tests/integration/test_us5_capacity.py`: the index renders `## cap pressure` with candidates when a scope is at ≥90% of its cap (FR-011).
- [X] T036 [US5] Integration (dual-backend) in `tests/integration/test_us5_capacity.py`: cap `= 0` means unlimited; the same skill name coexists independently in `global` and `project` scopes.

**Checkpoint**: US5 capacity governance is covered.

---

## Phase 8: User Story 6 — Maintain skills across their lifecycle (rollback / archive / move) (Priority: P3)

**Goal**: Roll back to a prior version (minting a new one, preserving history), archive as a
soft delete that is restorable, and move between scopes with consent. Covers FR-012,
FR-013, FR-014, FR-015.

**Independent Test**: Rollback mints a new version from prior content; archive removes the
active skill but keeps it restorable within retention; move rewrites the scope frontmatter.

### Implementation for User Story 6

- [X] T037 [US6] Integration (dual-backend) in `tests/integration/test_us6_lifecycle.py`: `propose(rollback)` → `apply` mints a new version from the target version's content and preserves existing history (`data-model.md` `Version.action` = `rollback`).
- [X] T038 [US6] Integration (dual-backend): `propose(delete)` → `apply` soft-deletes the skill (archive); `propose(restore)` → `apply` re-creates it as a new version within the retention window (`data-model.md` `Proposal.action` = `delete`/`restore`).
- [X] T039 [US6] Integration (dual-backend) in `tests/integration/test_us6_lifecycle.py`: `propose(move)` → `apply` changes the skill's `scope` frontmatter (URI changes) without minting a new version; a target slug already present fails `PROPOSAL_STALE` (`data-model.md` `Skill.scope`).
- [X] T040 [US6] Integration (dual-backend) in `tests/integration/test_us6_lifecycle.py`: restoring an archived skill past its retention window fails (cannot restore); a project-scope-only operation when project scope is disabled fails `SCOPE_DISABLED`.

**Checkpoint**: US6 lifecycle actions are covered.

---

## Phase 9: Cross-Cutting Concerns & Transport / E2E

**Purpose**: Concerns that span stories (secret scan, size gates, GC/prune, error-code
shapes) plus the transport surface (stdio, `/sse`, `/mcp`, HTTP auth) and the container
e2e that proves real transports end-to-end (SC-008).

### Cross-cutting unit / integration

- [X] T041 [P] Unit: `scan_secrets` warns (does not block) on `sk-…`, `AKIA…`, `api_key=…`, `password=…`, and PEM private keys (`src/mcp_skills/store/skill.py`) — FR-016. (`tests/unit/test_us2_validation.py`)
- [X] T042 [P] Unit: body size gates warn > 20 KB and **reject > 50 KB** (`BODY_WARN_BYTES`/`BODY_REJECT_BYTES`), a fixed constraint in `data-model.md` `Skill` validation rules (`src/mcp_skills/store/skill.py`). (`tests/unit/test_crosscutting_unit.py`)
- [X] T043 [P] Integration (dual-backend): GC/prune — `history` FIFO prunes beyond `MCP_SKILLS_HISTORY_LIMIT` (default 10) writing audit; terminal proposals GC after `MCP_SKILLS_PROPOSAL_KEEP_DAYS`; archives GC after `MCP_SKILLS_ARCHIVE_KEEP_DAYS` (`data-model.md` `Version` retention / `Proposal` GC). (`tests/integration/test_crosscutting_gc.py`)
- [X] T044 [P] Integration (dual-backend) in `tests/integration/test_crosscutting_shapes.py`: result-shape contract — every wrapped tool path returns the `{ok, ...}` / `{ok:false, error, message}` JSON shape (`server._wrap`; `isError` mirrors a raised `ServiceError`); the error codes (`SCOPE_DISABLED`, `SKILL_NOT_FOUND`, `INVALID_SLUG`, `NO_CHANGE`, `PROPOSAL_EXPIRED`, `PROPOSAL_NOT_PENDING`, `PROPOSAL_STALE`, `VERSION_NOT_FOUND`, `CAP_REACHED`) map to their contract `error` value.

### Transport & e2e (container gate)

- [X] T045 e2e in `tests/e2e/test_streamable_http.py`: Start a real `uvicorn` instance of `web.build_app(server)` on a real port and drive it with the **real MCP SDK client** over `/mcp` (Streamable HTTP): read `skills://index` → `propose_skill_change` → `apply_skill_change` → version +1 → index updated. Transport is never mocked (SC-008). (`tests/e2e/_e2eutil.http_server` serves a real uvicorn on an ephemeral port; full create→v1/update→v2 loop + tool listing asserted. 2 tests.)
- [X] T046 e2e in `tests/e2e/test_sse.py`: Repeat the full loop over `/sse` (legacy transport) and assert `/health` returns `{"status":"ok"}`; with `MCP_SKILLS_HTTP_TOKEN` set, `/sse`, `/messages/`, `/mcp` require `Authorization: Bearer` while `/health` stays open (`contracts/transport.md`). (Full SSE loop + bearer-authorized loop + 401 gate; 3 tests.)
- [X] T047 e2e in `tests/e2e/test_stdio.py`: stdio mode — launch `python -m mcp_skills stdio` as a subprocess and run the quickstart (Scenario B) discovery→load→record→propose→apply loop with the SDK stdio client. (Full create→v1/update→v2 loop over real pipes; 1 test.)

**Checkpoint**: All transports exercised by a real client; cross-cutting behaviors pinned.

---

## Phase 10: Polish & Delivery Gate

**Purpose**: Finalize the container delivery gate, run it to green, and validate docs. This
is the constitution delivery verdict (Principle I / SC-008).

- [X] T048 Finalize `Dockerfile` at repo root: confirm non-root user, `VOLUME ["/data"]`, default `http` entrypoint serving `/sse` + `/mcp` + `/health`, and that it builds with `podman build --format docker` (HEALTHCHECK preserved).
- [X] T049 Run `make test` (build image, run `pytest tests` inside) and drive it to **all-green** in `Makefile` at repo root. This is the delivery/CI verdict — no delivery is accepted until it passes (SC-008 / Principle I).
- [X] T050 Validate `README.md` at repo root against `specs/001-skills-mcp-server/quickstart.md` scenarios (env vars, stdio/http commands, two-phase flow) and confirm the package installs (`pip install -e .`) with the `README.md` metadata resolved.
- [X] T051 [P] Final checklist-format audit in `specs/001-skills-mcp-server/tasks.md`: every task is `- [ ] [ID] [P?] [Story?] Description with file path`; no leftover sample tasks; dependencies and parallel notes consistent.

**Checkpoint**: `make test` is all-green; docs valid; tasks.md self-consistent.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately. Fixes the broken `README.md`
  reference and lays down repo docs.
- **Foundational (Phase 2)**: Depends on Setup. **BLOCKS all user-story test phases** — the
  dual-backend `backend` fixture and `make test` gate must exist first.
- **User Stories (Phase 3–8)**: All depend on Foundational completion. Can proceed in
  parallel if staffed, or sequentially in priority order (P1 → P2 → P3).
- **Cross-cutting / e2e (Phase 9)**: Depends on Foundational; e2e can run alongside story
  phases once the `backend` fixture exists.
- **Polish / gate (Phase 10)**: Depends on all desired stories + e2e being complete.

### User Story Dependencies

- **US1 (P1)**: After Foundational — no dependency on other stories. **MVP.**
- **US2 (P1)**: After Foundational — independently testable; shares the propose/apply
  machinery with US3/US5/US6 but each story's coverage stands alone.
- **US3 (P2)**: After Foundational — reuses merge evidence from US1.
- **US4 (P2)**: After Foundational — independent record/stats coverage.
- **US5 (P3)**: After Foundational — independent capacity coverage.
- **US6 (P3)**: After Foundational — independent lifecycle coverage.

### Within Each User Story

- Unit tests (pure functions in `store/`) before integration tests (against `backend`).
- Dual-backend parametrization: every integration test runs for `local` **and** `sqlite`.
- Story complete before moving to the next priority.

### Parallel Opportunities

- All Setup `[P]` tasks run in parallel.
- Foundational `[P]` (`Dockerfile`, `Makefile`) run in parallel with each other (but both
  depend on the `backend` fixture, T004).
- Within a story, unit tests (different `store/` modules) run in parallel; integration tests
  are sequential per backend but the two backends run in parallel.
- Different user stories can be worked on in parallel by different team members once
  Foundational is done.

### Parallel Example: User Story 1

```bash
# Unit (different store modules) — parallel:
Task: "Unit split_markdown/build_canonical round-trip + FM_ORDER (store/skill.py)"
Task: "Unit compute_sha256 determinism (store/skill.py)"
Task: "Unit validate_slug regex (store/skill.py)"
Task: "Unit compute_merge_candidates thresholds (store/merge.py)"

# Integration (dual-backend) — run local then sqlite:
Task: "Integration index_markdown lightweight (FR-001)"
Task: "Integration read full text + history + version (FR-002)"
Task: "Integration search_skills filters (FR-009)"
Task: "Integration propose(create) merge_candidates (FR-008)"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (fixes the broken `README.md` build).
2. Complete Phase 2: Foundational — dual-backend `backend` fixture + helpers (`make test`
   scaffold). **CRITICAL — blocks all stories.**
3. Complete Phase 3: User Story 1 (discovery/read/search/merge).
4. **STOP and VALIDATE**: run the US1 tests under host `pytest` for fast iteration, then
   under `make test` to confirm the container gate runs them.

### Incremental Delivery

1. Setup + Foundational → foundation ready.
2. Add US1 → validate independently → green.
3. Add US2 → validate → green.
4. Add US3 → US4 → US5 → US6, each validated independently (dual-backend).
5. Add cross-cutting + e2e (Phase 9).
6. Each story's coverage adds confidence without breaking previous stories.

### Parallel Team Strategy

With multiple developers:
1. Team completes Setup + Foundational together.
2. Once Foundational is done:
   - Developer A: User Story 1
   - Developer B: User Story 2
   - Developer C: User Story 3 / 4
   - Developer D: User Story 5 / 6 + cross-cutting
3. e2e + `make test` gate run last (Phase 10) as the delivery verdict.

---

## Notes

- **[P]** tasks = different files, no dependencies.
- **[Story]** label maps the task to a specific user story for traceability.
- Every integration test is **dual-backend parametrized** (`local` + `sqlite`) to prove the
  `StoreBackend` abstraction (`data-model.md` §1–§7).
- `data-model.md` is the canonical source for field constraints; constrained fields are
  cited explicitly in the implementing task (e.g. `Skill.skill_id`, `Run.outcome`,
  `Version.action`, `Proposal.action`, `Index` ordering).
- Tests are the deliverable here (constitution Principle I / SC-008); the feature code is
  already implemented.
- Verify tests fail before implementing each unit case (red-green) where feasible.
- Commit after each task or logical group.
- Stop at any checkpoint to validate a story's coverage independently.
- Avoid: vague tasks, same-file conflicts, cross-story dependencies that break independence.

---

## Phase 11: Convergence

**Purpose**: Close gaps between the spec/plan intent and the current code that the
existing task breakdown (T001–T051) did **not** already cover. Note: the bulk of the
remaining deliverable — the `tests/` suite, the container gate (`Dockerfile`/`Makefile`),
`README.md`, and `.dockerignore` — is **already captured** by T001–T051 and has **not yet
been implemented** (`/speckit.implement` has not run on this `tasks.md`); those tasks are
the primary remaining work and are **not** duplicated here. The items below are the
*uncovered* gaps between intent and code. Ordered CRITICAL→HIGH→MEDIUM→LOW.

- [X] T052 Implement FR-020 client change notifications — after a successful write
  (create/update/rollback/delete/move/restore) and index regeneration, emit
  `notifications/resources/updated` for the affected skill / index / proposal URIs via
  the FastMCP notification context (per `docs/design.md` §4.3 and
  `contracts/mcp-tools.md:87`), then add dual-backend integration coverage. **Not
  implemented anywhere in `src/mcp_skills/` and not covered by any task T001–T051.**
  per FR-020 (missing)
- [X] T053 Restore the backend-agnostic service layer — remove the
  `isinstance(LocalFSBackend)` branches in `service.py` (`_move_skill`,
  `_delete_active_skill`) and the `backend._conn()` / direct-file read in
  `_recent_runs`, and implement the missing `remove_skill` (plus a backend-agnostic
  recent-runs accessor) on **both** `LocalFSBackend` and `SQLiteBackend` so the service
  never reaches into a concrete backend. Currently leaves the sqlite `_recent_runs`
  path untested (`# pragma: no cover`) and risks FR-006 / SC-004 parity across backends.
  per plan (backend-agnostic service layer) / FR-006 (contradicts)
- [X] T054 Remove dead code — the unused `SCOopes` alias in `service.py:24` (defined,
  never referenced; the code uses the literal `("global", "project")` throughout) and the
  unused `placeholders` expression in `sqlite.py:set_proposal_status`. per code hygiene
  (unrequested)
