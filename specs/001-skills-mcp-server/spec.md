# Feature Specification: Skills MCP Server

**Feature Branch**: `[001-skills-mcp-server]`

**Created**: 2026-11-29

**Status**: Draft

**Input**: User description: "Skills MCP 服務設計 — 為 agent 提供一個可復用的程序性記憶 / SOP 庫，形成閉環：發現（index）→ 按需載入（skill 全文）→ 執行 → 覆盤（記錄執行）→ 演進（更新既有 / 沉澱新建）"

## User Scenarios & Testing *(mandatory)*

<!--
  User stories are PRIORITIZED as user journeys. Each is INDEPENDENTLY TESTABLE:
  implementing just one still yields a viable slice of value.
-->

### User Story 1 - Discover and follow a matching skill for a task (Priority: P1)

An agent starts a task and needs to know whether a reusable best-practice (a "skill") already exists for this kind of work. It should NOT have to wade through every skill's full text.

**Journey**: The agent first reads a lightweight **index** (name, one-line description, tags, and execution statistics — not full text). When a skill's description or tags match the task, the agent loads that skill's full text and follows its steps; it may additionally read the skill's history or a specific prior version if useful.

**Why this priority**: This is the core value — turning one-off work into reusable, consultable knowledge. Without discovery, the library has no value.

**Independent Test**: Given an empty library seeded with one skill, the agent can read the index, match the skill to a task, load its full text, and follow it — delivering discover → load → execute with no other feature.

**Acceptance Scenarios**:

1. **Given** an index listing several skills, **When** the agent reads it, **Then** it sees only lightweight metadata (name, one-line description, tags, execution stats) — no full text.
2. **Given** a task that matches a skill's description or tags, **When** the agent reads that skill, **Then** it receives the full step-by-step guidance.
3. **Given** the agent needs background, **When** it reads a skill's history, **Then** it sees the version timeline with the reason for each change.

---

### User Story 2 - Evolve a skill through a reviewed, user-approved change (Priority: P1)

After executing a task via a skill, the agent reviews what happened. Sometimes the skill is missing a step, has an incorrect step, or doesn't cover a recurring exception. The agent wants to improve it — but only with the user's consent and full transparency.

**Journey**: The agent **proposes** a change, which validates the content and produces a diff but does **not** write anything. It shows the **full diff** to the user. Only after explicit user consent does it **apply** the change. The change is versioned and recorded in an audit trail.

**Why this priority**: This closes the loop (discover → load → execute → review → evolve) and is what makes the library grow in quality over time. The user-approval gate is the core trust mechanism.

**Independent Test**: Given a skill, the agent can propose an update, the user sees the diff and consents, and the skill is updated to a new version — all without any other feature.

**Acceptance Scenarios**:

1. **Given** the agent wants to update a skill, **When** it proposes, **Then** it receives a diff and the skill is NOT modified.
2. **Given** a diff has been generated, **When** the user has not explicitly consented, **Then** the skill remains unchanged.
3. **Given** the user explicitly consents, **When** the change is applied, **Then** the skill gains a new version and the change is recorded in the audit trail.

---

### User Story 3 - Create a new skill with dedup / merge guidance (Priority: P2)

The agent encounters a genuinely new reusable process and wants to沉淀 it as a new skill. Before creating, it should check whether an existing skill already covers the same ground, to avoid duplicates.

**Journey**: The agent proposes a new skill and receives **merge / dedup evidence** classifying any similar existing skills (duplicate / subcase / related). When a duplicate or subcase is found, the agent advises the user to update the existing skill instead of creating a new one. Only when there is no overlap does it create.

**Why this priority**: Prevents library sprawl and keeps the index high-signal.

**Independent Test**: Given no matching skill, the agent can create a new one via propose → apply; given a duplicate, it is guided to merge instead.

**Acceptance Scenarios**:

1. **Given** a new skill proposal, **When** similar skills already exist, **Then** the agent receives merge/dedup evidence (duplicate / subcase / related) with rationale.
2. **Given** a duplicate or subcase is detected, **When** the agent advises the user, **Then** the user is offered the choice of merge-into-existing vs. create-new.
3. **Given** no overlap exists, **When** the user consents, **Then** the new skill is created and appears in the index.

---

### User Story 4 - Record execution outcomes and use statistics to inform updates (Priority: P2)

After each task executed via a skill, the agent records the outcome (success / failure / partial) and notes any deviation from the skill's steps. Over time these statistics give the agent **evidence** about whether a skill is reliable or may need updating — but a reading is never, by itself, a decision; it *informs* one (the decision to update is confirmed at apply time by the validation gate, FR-007).

**Journey**: The agent records runs and reads back **aggregate statistics** (counts by outcome, last run) plus **recent records**. It uses these to **assess** whether a deviation looks like a one-off environment fluke or a recurring pattern — input to decide whether to propose an update, not a trigger that decides it on its own.

**Why this priority**: Records are the evidence base that **informs** the "should I update?" decision, improving library quality over time. The decision itself is confirmed by the reviewed process and the pre-apply validation gate (FR-007).

**Independent Test**: Given a skill, the agent can record runs and read back statistics and recent history.

**Acceptance Scenarios**:

1. **Given** the agent records a run, **When** it reads back statistics, **Then** it sees outcome counts and the most recent run.
2. **Given** repeated same-direction deviations, **When** the agent reviews statistics, **Then** it has grounds to propose an update.
3. **Given** a single one-off failure, **When** the agent reviews statistics, **Then** it does NOT treat it as an update reason.

---

### User Story 5 - Govern library capacity with evidence, not auto-removal (Priority: P3)

The library has a per-scope limit on active skills. When the limit is approached or reached, the system should surface which low-value skills are candidates for removal — as **evidence** for the user, never removing anything on its own.

**Journey**: The index and any "limit reached" response list **eviction candidates** (never-used / stale / frequently-failing). The agent advises the user; removal always goes through the same reviewed two-step process (and is restorable).

**Why this priority**: Keeps the library curated and the index lean without ever silently losing knowledge.

**Independent Test**: Given a full scope, the agent sees eviction candidates and can archive a skill via the reviewed process.

**Acceptance Scenarios**:

1. **Given** a scope near its limit, **When** the agent reads the index, **Then** it sees capacity pressure and candidate skills.
2. **Given** the limit is reached, **When** the agent tries to create a new skill, **Then** it is told the limit is reached and given eviction candidates.
3. **Given** the user wants to remove a skill, **When** it goes through propose → apply, **Then** the removal is a reversible archive, not a permanent delete.

---

### User Story 6 - Maintain skills across their lifecycle (rollback / archive / move) (Priority: P3)

Skills need lifecycle management: undo a bad change (rollback), temporarily remove with the option to bring it back (archive + restore), or promote between scopes (project → global).

**Journey**: The agent proposes these actions through the reviewed process where applicable. Rollback creates a new version from prior content without losing history; archive is a soft delete that is restorable; move changes a skill's scope with consent.

**Why this priority**: Completes the skill lifecycle without data loss.

**Independent Test**: The agent can roll back to a prior version, archive and restore, and move scope.

**Acceptance Scenarios**:

1. **Given** a skill with history, **When** the agent proposes a rollback to version N, **Then** a new version is created from that content and history is preserved.
2. **Given** an archived skill within its retention period, **When** the user restores it, **Then** it reappears as a new version.
3. **Given** a project skill, **When** the user promotes it to global, **Then** its scope changes (with consent) and its location updates accordingly.

---

### Edge Cases

- **Capacity reached**: When a scope hits its active-skill limit, the system refuses new skill creation with a clear "limit reached" message and returns eviction candidates as evidence; it never deletes anything on its own.
- **Stale proposal**: When a skill is changed after a proposal is created, the proposal no longer matches and must be re-proposed.
- **Expired proposal**: When a proposal passes its time-to-live, it is treated as expired and must be re-proposed.
- **Validation gate fails**: When a proposed skill-update does not pass the pre-apply validation gate (it would regress recorded runs, or there is insufficient evidence it helps), the system reports the failure and does not offer to apply without explicit user override.
- **Insufficient / conflicting evidence**: When deviations are too few or point in different directions, the system does not propose an update.
- **Secret in content**: When proposed content contains an apparent secret (API key, password, certificate), the system warns and requires explicit confirmation before applying.
- **Oversized content**: Content above a warning threshold warns; content above a hard limit is rejected.
- **Concurrent edits**: Writes are serialized and validated; a conflicting change invalidates the stale proposal rather than corrupting state.
- **Archived beyond retention**: An archived skill past its retention window can no longer be restored.
- **Project scope unavailable**: When a project scope is not configured, project-scoped operations are declined with a clear message.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST expose a lightweight index listing each skill (name, one-line description, tags, and execution statistics) WITHOUT loading full skill text.
- **FR-002**: System MUST expose each skill's full text on demand, plus its version history and any specific prior version.
- **FR-003**: System MUST support two independent scopes — a **global** scope shared across projects and a **project** scope for the current project only — with the same skill name allowed to exist in both.
- **FR-004**: System MUST allow creating, updating, and removing skills ONLY through a two-step review process: **propose** (with validation and a diff) → show the full diff to the user → explicit user consent → **apply**.
- **FR-005**: System MUST NOT write any skill, index, or history change without explicit user consent after the full diff has been shown.
- **FR-006**: System MUST record each execution of a skill with an outcome (success / failure / partial) and free-text notes, and return aggregate statistics plus recent records.
- **FR-007**: System MUST use execution statistics to **inform** — not unilaterally decide — whether a deviation warrants an update: a single one-off failure is not an update reason, while repeated same-direction deviations are evidence the agent may act on. Before an **update** proposal is applied, the system MUST run a pre-apply **validation gate**: it compares the proposed skill against recorded runs and reports whether the change would have altered past outcomes and whether it avoids regressing the runs it is meant to fix. A proposal that fails this gate is surfaced as unvalidated and is not applied without explicit user override.
- **FR-008**: System MUST provide merge / dedup suggestions (duplicate / subcase / related) when creating a new skill, so the agent can advise the user to update an existing skill instead of duplicating.
- **FR-009**: System MUST allow searching and filtering skills by keyword, scope, and tags.
- **FR-010**: System MUST enforce a configurable per-scope limit on active skills; when the limit is reached it refuses new skill creation and returns eviction candidates as evidence.
- **FR-011**: System MUST surface "capacity pressure" in the index when a scope approaches its limit, listing low-value candidate skills (never-used, stale, frequently-failing) as evidence.
- **FR-012**: System MUST never remove or archive a skill on its own; removal is always a reversible archive performed through the same reviewed two-step process.
- **FR-013**: System MUST support rolling back a skill to a prior version (creating a new version from that content) without losing history.
- **FR-014**: System MUST support archiving a skill (soft delete) and restoring it later as a new version.
- **FR-015**: System MUST support moving a skill between scopes (e.g., project → global) with user consent.
- **FR-016**: System MUST detect and warn about secrets (API keys, passwords, certificates) in proposed content and require explicit confirmation before applying.
- **FR-017**: System MUST reject content that exceeds a hard size limit and warn above a lower threshold.
- **FR-018**: System MUST keep an append-only audit trail of every write (with reason, proposal reference, and session).
- **FR-019**: System MUST auto-generate the index from stored skills (single source of truth) and never require manual index maintenance.
- **FR-020**: System MUST notify connected clients when a skill, the index, or a proposal changes.

### Key Entities *(feature involves data)*

- **Skill**: A reusable piece of procedural knowledge (SOP). Attributes: name (matches its slug), one-line description (primary matching signal), tags, version, scope (global or project), created / updated timestamps, and body (scenarios, prerequisites, steps, pitfalls, prohibitions). Execution statistics are derived, not stored inline.
- **Version**: A point-in-time snapshot of a skill's content plus metadata (action, reason, source, session). History is append-only; retention count is configurable.
- **Run**: An execution record: outcome (success / failure / partial), notes describing deviations, timestamp, and session. Only the most recent records are retained.
- **Proposal**: A pending, un-applied change: action (create / update / rollback / delete / move), scope, skill, reason, target content, generated diff, warnings, **validation result (the pre-apply validation gate's assessment for update proposals, per FR-007)**, expiration, and change-detection anchors for detecting concurrent edits. Multiple proposals may be pending; applying one invalidates the others for the same skill.
- **Index**: An auto-generated, lightweight listing of all skills across scopes (metadata + statistics + capacity + pending proposals). Single source of truth; never hand-maintained.
- **Audit**: An append-only log of every write operation (with reason, proposal reference, session).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An agent can discover a matching skill from the index in a single lightweight read, without loading any full skill text.
- **SC-002**: 100% of skill writes require explicit user consent after the full diff has been shown; no write occurs without it.
- **SC-003**: A user can review a skill-change diff and approve or reject it within 2 minutes.
- **SC-004**: After recording an execution, the agent can read outcome statistics and recent records in a single call to **inform** whether an update may be warranted (statistics inform the decision; they are not, by themselves, sufficient to trigger one).
- **SC-005**: When a scope approaches its active-skill limit, capacity pressure and eviction candidates are visible in the index before the limit is reached.
- **SC-006**: 100% of removals are reversible archives performed through the reviewed two-step process; nothing is deleted without user consent.
- **SC-007**: Proposed content containing an apparent secret is blocked from silent application and requires explicit confirmation.
- **SC-008**: The feature is delivered and accepted only after its complete test suite passes in the sanctioned runtime environment (containerized test gate), before any delivery is accepted.

## Assumptions

- The primary "users" are AI agents that consume skills, with a human in the loop who approves every write and every removal.
- Skill content is authored primarily by the agent (drafted from context) and ratified by the user; there is no direct human editing of skill files.
- Two scopes (global, project) are the only scopes needed; no nested scopes.
- Skill content is stored as plain, human-readable text and execution/metadata as structured text records, so everything is diffable and version-controllable.
- The per-scope active-skill limit defaults to a sensible number (e.g., 50) and is configurable; a value of 0 means unlimited.
- History and retention limits default to sensible numbers (e.g., 10 retained versions, 200 retained runs) and are configurable.
- Cross-machine / multi-user sharing (center mode) is supported via a shared store, while local single-machine use is the baseline.
- The feature is delivered and accepted only after passing its full test suite in the sanctioned runtime environment.
