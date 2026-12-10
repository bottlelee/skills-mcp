# Feature Specification: Skill Dependency-Aware Delete

**Feature Branch**: `[002-delete-dependency]`

**Created**: 2026-12-05

**Status**: Draft

**Input**: User description: "If a user asks to delete a skill on the skills MCP, the skill MUST NOT be depended on by other skills. Example: skill `a` needs skill `b` to work; when the user asks for delete skill `b`, the MCP must remind the user not to. If the user insists, the MCP must update all the related skills by skill proposal."

## User Scenarios & Testing *(mandatory)*

<!--
  User stories are PRIORITIZED as user journeys. Each is INDEPENDENTLY TESTABLE:
  implementing just one still yields a viable slice of value.
-->

### User Story 1 - Block deleting a skill that other skills depend on (Priority: P1)

A skill (`a`) declares that it needs another skill (`b`) to work (frontmatter `depends_on: [b]`). The user asks to delete skill `b`. The MCP must remind the user not to delete `b`, because `a` depends on it; the delete propose must be refused and no delete proposal may be created.

**Why this priority**: This is the core value — the library must never lose a skill that other skills require; deleting a depended-on skill would break the dependent skills.

**Independent Test**: Given skill `b` exists and skill `a` declares `depends_on: [b]`, proposing a delete of `b` fails with `DEPENDENCY_REQUIRED` and a reminder; no proposal is stored.

**Acceptance Scenarios**:

1. **Given** skill `b` exists and skill `a` declares `depends_on: [b]`, **When** the user proposes a delete of skill `b`, **Then** the propose fails with error code `DEPENDENCY_REQUIRED`, the message reminds the user not to delete `b` (listing the dependent skill `a`), and no delete proposal is created.
2. **Given** no active skill declares a dependency on skill `b`, **When** the user proposes a delete of skill `b`, **Then** the delete proposal is created normally (existing behavior preserved).

---

### User Story 2 - On insistence, update all related skills via skill proposals (Priority: P1)

The user insists on deleting skill `b` even though skill `a` depends on it. The MCP must not silently delete or rewrite anything; it must produce skill proposals: the delete proposal for `b`, plus one update proposal for every skill that depends on `b`, each removing `b` from that skill's `depends_on`.

**Why this priority**: The user explicitly overrides the guard; the MCP must still route every change (including the dependency removals in the related skills) through the mandatory two-phase propose → show diff → consent → apply flow.

**Independent Test**: Given skill `a` with `depends_on: [b]`, proposing a delete of `b` with `force: true` returns the delete proposal and one update proposal for `a` whose diff removes `b` from `a`'s frontmatter.

**Acceptance Scenarios**:

1. **Given** skill `a` declares `depends_on: [b]`, **When** the user insists (force) and proposes a delete of skill `b`, **Then** the response contains the delete proposal for `b` and an update proposal for skill `a` whose diff removes `b` from `a`'s `depends_on`.
2. **Given** skills `a` and `c` both declare `depends_on: [b]`, **When** the user insists and proposes a delete of skill `b`, **Then** update proposals are created for both `a` and `c`.
3. **Given** skill `a` declares `depends_on: [b, c]`, **When** the user insists and deletes skill `b` (force), **Then** the update proposal for `a` removes only `b`; `c` remains a dependency of `a`.
4. **Given** the user has not insisted (force not set), **When** the user proposes a delete of skill `b`, **Then** the propose fails with `DEPENDENCY_REQUIRED` (story 1).

---

### User Story 3 - Declare skill dependencies via frontmatter (Priority: P2)

A skill may declare dependencies on other skills via the frontmatter key `depends_on` (a list of skill ids). Invalid declarations are rejected by create/update validation.

**Why this priority**: Without a declaration syntax, dependencies would be ambiguous (body text, naming conventions, …). An explicit frontmatter key makes dependencies machine-readable and diffable.

**Independent Test**: Given a create proposal whose frontmatter has `depends_on: [b]`, the created skill's canonical frontmatter preserves `depends_on: [b]`; invalid `depends_on` values fail validation.

**Acceptance Scenarios**:

1. **Given** a create proposal whose frontmatter has `depends_on: [b]`, **When** it is validated and canonicalised, **Then** the stored skill's frontmatter contains `depends_on: [b]`.
2. **Given** `depends_on: "b"` (a bare string), `depends_on: [123]` (non-string entry), or `depends_on: ["B"]` (invalid slug), **When** a create or update proposal uses it, **Then** validation fails with a clear error.
3. **Given** a skill's frontmatter lists the skill's own id in `depends_on`, **When** a create or update proposal uses it, **Then** validation fails.

### Edge Cases

- **Scope-local dependencies**: Only skills in the same scope are considered; a dependency declared in one scope does not block deleting the target in another scope.
- **Dangling dependency id**: A `depends_on` entry naming a skill that does not (yet) exist is allowed at create time; the delete guard only triggers for existing targets.
- **Transitive dependencies**: Only direct dependents are updated; a skill that depends on a dependent (but not on the target) is not modified.
- **Multiple dependents**: Each dependent gets its own update proposal, preserving its other dependencies.
- **`force` scope**: `force` is only honored for `delete`; for other actions it is ignored.

## Requirements *(mandatory)*

<!--
  ACTION REQUIRED: The content in this section represents placeholders.
  Fill them out with the right content.
-->

### Functional Requirements

- **FR-001**: System MUST allow a skill to declare dependencies on other skills via the frontmatter key `depends_on` (a list of skill ids).
- **FR-002**: System MUST validate `depends_on`: when present it MUST be a list of strings, each matching the slug pattern; a skill MUST NOT list itself.
- **FR-003**: System MUST, when proposing a `delete`, compute the set of active skills in the same scope whose `depends_on` contains the target skill id. If that set is non-empty, the propose MUST fail with error code `DEPENDENCY_REQUIRED` and a message reminding the user not to delete the target skill; no delete proposal is created.
- **FR-004**: If the user insists (the propose is called with `force: true`), the delete proposal is created as usual, and for every dependent skill an update proposal is created whose content removes the target from that skill's `depends_on` (other dependencies preserved).
- **FR-005**: Each dependent update proposal is a standard two-phase proposal (action `update`, scope, skill id = the dependent, reason, base/content sha256, unified diff); applying it bumps the dependent's version by one.
- **FR-006**: Dependencies are scope-local: only skills in the same scope are considered when computing dependents.
- **FR-007**: `force` is only honored for `delete`; for other actions it is ignored.

### Key Entities *(include if feature involves data)*

- **Skill**: A reusable piece of procedural knowledge (SOP). Attributes: name (matches its slug), one-line description (primary matching signal), tags, version, scope (global or project), created / updated timestamps, and body (scenarios, prerequisites, steps, pitfalls, prohibitions). Execution statistics are derived, not stored inline. The agent-owned frontmatter may additionally carry `depends_on` (list of skill ids this skill requires).
- **Dependent**: An active skill in the same scope whose `depends_on` contains another skill's id.

## Success Criteria *(mandatory)*

<!--
  ACTION REQUIRED: Define measurable success criteria.
  These must be technology-agnostic and measurable.
-->

### Measurable Outcomes

- **SC-001**: Proposing a delete of a skill that another skill depends on fails with `DEPENDENCY_REQUIRED` and no proposal is stored.
- **SC-002**: With `force: true`, the delete proposal plus one update proposal per dependent (removing only the target from each dependent's `depends_on`) is returned; each update proposal is a normal two-phase proposal.
- **SC-003**: 100% of skills that declare `depends_on` have it preserved in canonical frontmatter; invalid `depends_on` values are rejected at create/update validation.

## Assumptions

<!--
  ACTION REQUIRED: Content about assumptions.
-->

- Dependencies are declared in the skill frontmatter via `depends_on` (a list of skill ids); body text is not scanned for dependency references.
- Dependencies are scope-local: only skills in the same scope are considered.
- A `depends_on` entry naming a skill that does not (yet) exist is allowed at create time; the delete guard only triggers for existing targets.
- Only direct dependents are updated; transitive chains are not rewritten.
