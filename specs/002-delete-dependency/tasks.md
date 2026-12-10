# Tasks: Skill Dependency-Aware Delete

**Input**: Design documents from `specs/002-delete-dependency/`
(`plan.md`, `spec.md`).

**Prerequisites**: `plan.md` (required), `spec.md` (required for user stories).

**Tests**: **REQUIRED** — the feature is enforced by service-layer behavior and is
covered by dual-backend (local / sqlite) parametrized tests.

**Organization**: Tasks are grouped by user story (US1–US3, priority order from
`spec.md`) so each story's coverage can be added and validated independently.

## Format: `- [ ] [ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies).
- **[Story]**: Which user story this task belongs to (US1–US3). Setup / Foundational /
  Polish phases carry no story label.
- Include exact file paths in descriptions.

## Path Conventions

Single project at repository root: `src/mcp_skills/`, `tests/{unit,integration}/`.

## Phase 1: Setup (Shared Infrastructure)

- [x] T001 [P] Update `README.md`: document the `depends_on` frontmatter key and the
  `force` parameter of `propose_skill_change` (delete guard + forced delete).

## Phase 2: Foundational (Blocking Prerequisites)

**⚠️ CRITICAL**: No user-story task can run until the `depends_on` parsing, canonical
preservation, and validation exist.

- [x] T002 [P] Unit tests in `tests/unit/test_skill_dependencies.py`: `extract_depends_on`
  / `parse_depends_on` helpers, `build_canonical` preserving `depends_on`, and
  `validate_create` / `validate_update` rejecting invalid `depends_on` (non-list,
  non-string entries, invalid slugs, self-reference).
- [x] T003 [P] Unit tests in `tests/unit/test_skill_dependencies.py`: canonical round-trip
  keeps `depends_on: [b]` for a skill that declares it, and drops the key when the last
  dependency is removed by an update.

## Phase 3: User Story 1 - Block deleting a skill that other skills depend on (Priority: P1)

**Goal**: Proposing a delete of a depended-on skill fails with `DEPENDENCY_REQUIRED`,
a reminder listing the dependents, and no proposal is stored.

**Independent Test**: Given skill `b` exists and skill `a` has `depends_on: [b]`,
`service.propose(action="delete", scope, skill_id="b", reason=…)` raises
`ServiceError` with code `DEPENDENCY_REQUIRED`; `list_proposals` shows nothing new.

### Implementation for User Story 1

- [x] T010 [P] Integration (dual-backend) in `tests/integration/test_dependency_guard.py`:
  seed `b` and `a` (`depends_on: [b]`); propose delete of `b` → `ServiceError` code
  `DEPENDENCY_REQUIRED`, message mentions `a`; no proposal stored.
- [x] T011 [P] Integration (dual-backend) in `tests/integration/test_dependency_guard.py`:
  seed `b` alone; propose delete of `b` → ok (existing delete flow unchanged).
- [x] T012 [P] Integration (dual-backend) in `tests/integration/test_dependency_guard.py`:
  dependencies are scope-local: a project skill with `depends_on: [b]` does not block
  deleting `b` in the global scope (and vice versa).

## Phase 4: User Story 2 - On insistence, update all related skills via skill proposals (Priority: P1)

**Goal**: With `force: true`, the delete proposal is created as usual, and for every
dependent an update proposal is created whose content removes only the target from
that dependent's `depends_on`.

**Independent Test**: Given `a` with `depends_on: [b]` and `c` with `depends_on: [b]`,
propose delete of `b` with `force=True` returns the delete proposal plus one update
proposal per dependent; applying the update proposals removes only `b`.

### Implementation for User Story 2

- [x] T020 [P] Integration (dual-backend) in `tests/integration/test_dependency_guard.py`:
  `a` has `depends_on: [b, c]`; force delete of `b` → the update proposal for `a`
  removes only `b`; `c` stays.
- [x] T021 [P] Integration (dual-backend) in `tests/integration/test_dependency_guard.py`:
  force delete with no dependents → response contains only the delete proposal.
- [x] T022 [P] Integration (dual-backend) in `tests/integration/test_dependency_guard.py`:
  the dependent update proposals are standard two-phase proposals (action `update`,
  base/content sha256, diff; applying one bumps the dependent's version by one and
  records history/audit).
- [x] T023 [P] Unit in `tests/unit/test_dependency_guard.py`: `force` is ignored for
  non-delete actions.

## Phase 5: User Story 3 - Declare skill dependencies via frontmatter (Priority: P2)

**Goal**: `depends_on` is a first-class agent-owned frontmatter key; invalid values are
rejected.

### Implementation for User Story 3

- [x] T030 [P] Integration (dual-backend) in `tests/integration/test_dependency_guard.py`:
  create a skill with `depends_on: [b]` → stored canonical frontmatter preserves it;
  update removing the last dependency drops the key.
- [x] T031 [P] Unit in `tests/unit/test_skill_dependencies.py`: invalid `depends_on`
  (`"b"`, `[123]`, `["B"]`, self-reference) fails `validate_create` / `validate_update`.

## Phase 6: Polish & Cross-Cutting Concerns

- [x] T040 Update `README.md` tool table for the new `force` parameter (already T001) and
  the server instructions text.
- [x] T041 Run the full test suite (dual-backend) and confirm no regressions in existing
  proposal/delete/restore/move tests.
