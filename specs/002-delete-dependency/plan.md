# Implementation Plan: Skill Dependency-Aware Delete

**Branch**: `002-delete-dependency` | **Date**: 2026-12-05 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/002-delete-dependency/spec.md`

## Summary

The skills MCP learns that skills can declare dependencies on other skills via the
agent-owned frontmatter key `depends_on` (a list of skill ids). A skill id that is
required by another active skill in the same scope must not be deleted: proposing a
`delete` for such an id fails with error code `DEPENDENCY_REQUIRED` and a reminder
listing the dependents (the MCP reminds the user not to delete it). If the user
insists, the propose is called with `force: true`: the delete proposal is created as
usual, and for every dependent skill an update proposal is created whose content
removes only the target from that skill's `depends_on` (other dependencies are
preserved). All changes still go through the mandatory two-phase flow
(`propose` → show full diff → explicit user consent → `apply`); nothing is written
or applied by the server on its own.

## Technical Context

**Language/Version**: Python 3.10+ (runtime is 3.14.10 in `.venv`; `requires-python = ">=3.10"`).

**Primary Dependencies**: `mcp==1.30.0` (official SDK, FastMCP), `pyyaml>=6.0`; test deps
`pytest>=8.0`, `httpx>=0.27`.

**Storage**: Pure text (canonical Markdown + JSONL) behind the `StoreBackend`
abstraction (`local` LocalFS / `sqlite` WAL). Frontmatter is canonical; hashes and
diffs are computed over canonical bytes.

**Testing**: `pytest` with the dual-backend `backend` fixture (local + sqlite).
New coverage lands in `tests/unit/test_skill_dependencies.py` and
`tests/integration/test_dependency_guard.py`.

**Target Platform**: Linux server (podman container); stdio + HTTP transports.

**Project Type**: MCP server / library.

**Performance Goals**: Dependency computation is a single pass over the active skills
of one scope (list + parse frontmatter); no extra storage.

**Constraints**:

- Every write still requires explicit user consent after the full diff has been shown
  (Constitution Principle II); the forced path only *creates* proposals.
- Frontmatter is canonical; the server owns `scope` / `version` / `created` /
  `updated`; the agent owns `name` / `description` / `tags` / `depends_on`.
- Dependencies are scope-local; only direct dependents are considered.

**Scale/Scope**: Two scopes (`global`, `project`); default cap 50 active skills per
scope.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-checked after Phase 1 design.*

| Principle | Gate | Post-Design Verdict |
|---|---|---|
| **I. Container-First Test Gate** | `make test` must be all-green before delivery. | **SATISFIED** (existing gate; new tests must pass in it). |
| **II. Two-Phase Write Approval** | Every mutation goes `propose` → show diff → consent → `apply`; server never auto-applies. | **SATISFIED** — the forced path creates standard update proposals for the dependents; the delete proposal is also standard. |
| **III. Append-Only, Atomic, Pure-Text** | Storage stays pure text; frontmatter canonical; hashes/diffs over canonical bytes. | **SATISFIED** — `depends_on` is preserved through `build_canonical`; updates are normal versioned skills. |
| **IV. Responsibility Boundary** | Server owns hard constraints; never auto-archives or auto-updates. | **SATISFIED** — the delete guard is a server-owned hard constraint surfaced as an error; the insist path only proposes. |
| **V. Capacity Governance** | Per-scope cap enforced at propose/apply with `eviction_candidates` evidence. | **SATISFIED** (unchanged). |

**Complexity justifications**: none required.

## Project Structure

### Documentation (this feature)

```text
specs/002-delete-dependency/
├── plan.md              # This file
├── spec.md
├── tasks.md
└── checklists/requirements.md
```

### Source Code (repository root)

```text
src/mcp_skills/
├── service.py           # propose/apply orchestration: delete guard + force path
├── server.py           # tool registration: `force` param on propose_skill_change
└── store/
    └── skill.py        # depends_on parse/validate + canonical preservation
tests/
├── unit/test_skill_dependencies.py
└── integration/test_dependency_guard.py
```

**Structure Decision**: all changes stay inside the existing service/store layers;
no new backend or storage primitive is needed because dependencies are read from the
already-stored canonical skill text.

## Complexity Tracking

No unjustified complexity violations.
