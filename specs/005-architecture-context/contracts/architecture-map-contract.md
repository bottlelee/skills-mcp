# Contract — Architecture Map Artifact (`ARCHITECTURE.md`)

Feature 005-architecture-context. Normative for FR-001..FR-005, SC-001, SC-006.
Consumers: human maintainers, dispatched agents (via [dispatch-injection-contract.md](./dispatch-injection-contract.md)), and the automated map-coverage check ([layout-consistency-contract.md](./layout-consistency-contract.md) §4).

## 1. Location & medium

- Path: **`ARCHITECTURE.md`**, repo root (research R1).
- Plain Markdown, UTF-8, LF. No embedded binaries, no external-platform references, no images required to understand the document (SC-006, FR-013).
- Versioned in the same git repository and history as the code (FR-001); no separate tooling.

## 2. Required sections (fixed order)

| # | Section | Content | Requirement |
|---|---|---|---|
| 1 | `## Overview` | Container-level description of the service (what it is, what it owns as a system). Form: one lead-in paragraph + at most a short list; optionally, one **flat** Mermaid request-flow diagram of this single service (subgraph grouping aids readability only — a view of one service, not a layer model) and/or a small fixed-column table. **No C4-style layering** — this repo is one Python service. | FR-002 (service level), FR-013 |
| 2 | `## Components` | The component table (§3 below) — one row per coverage-set member. | FR-002, FR-003, SC-001 |
| 3 | `## Reusable infrastructure` | Inventory of capabilities that already exist and new work should reuse instead of rebuilding (FR-004). Each entry: `capability — owning path(s)` (pointer into the component table or an in-repo asset, e.g. `templates/skill.md`). At minimum it must cover the capabilities named in the spec: storage backends, locking/atomic writes, diff, index generation, merge candidates, frontmatter/validation/secret-scan, two-phase propose/apply orchestration, workflow ledger, HTTP dispatch/auth, config. | FR-004, US1-AS3 |
| 4 | `## Boundary rules` | Cross-component dependency directions: the allowed edges, stated as rules (e.g. "workflow/ never imports store/ — existing FR-024 boundary"), plus the standing prohibition against inverting any edge listed without a same-commit map update (commit-discipline clause, see commit-discipline-contract.md). | FR-003 |

**Amendment note (2027-01-02; owner-approved plan-one, D1 option a)**: the `## Overview` format clause
(row 1 above) and the §5 anti-contract diagram clause were reworded so the shipped Overview — a
lead-in paragraph plus **one flat Mermaid request-flow diagram** plus a small fixed-column table —
matches the contract. Scope of the relaxation is deliberate and narrow: the diagram stays a
**single-service, flat** view (FR-013); it is **not** a licence for multi-layer/C4 modeling, external
platforms, or component hierarchies beyond the flat Components table. Provenance: research report
`arch-doc-simplify-research.md` (§3.1, plan one) and adversarial-review ruling
`arch-doc-simplify-review.md` (D1, option a). No machine gate changes (the layout/map checks never
inspected Overview format).

## 3. Component table format (machine-checkable)

A single Markdown table; one row per component. Columns:

```markdown
| Component | Responsibility | Owns / Does NOT own | Depends on (allowed) |
|---|---|---|---|
| `src/mcp_skills/store/local.py` | LocalFS storage backend | Owns: on-disk skill/history/audit layout. Does NOT own: sqlite storage, index semantics. | `store/base.py`, `store/skill.py`, `store/lock.py` |
```

Normative rules:

1. **Key = canonical path** (single source of truth: [layout-consistency-contract.md](./layout-consistency-contract.md) §2 — r010 F4 unification): the Component cell's first element is the
   backticked relative path — module `src/mcp_skills/...` (no trailing slash) or package
   `src/mcp_skills/<pkg>/` (directory **containing `__init__.py`**, exactly one trailing slash).
   These strings are the SC-001 diff key and must be byte-identical to the coverage-set
   enumeration's canonical keys; kind is decided by the tree, never by the cell's spelling.
2. **Completeness**: the set of table paths equals the pinned coverage set exactly (21 entries at
   ship time — research E4/R2). No `tests/`/root-file/`templates/`/`skills/` rows (R2); they may
   be mentioned in prose elsewhere in the document.
3. **Both statements mandatory**: Responsibility cell non-empty; Owns/Does-NOT-own cell must
   contain both an ownership statement and an explicit does-NOT-own statement (FR-003 — the
   boundary half is what prevents duplicated parallel work).
4. **Dependency cell**: lists allowed dependency targets (paths or package names) or `—` (leaf).
   Must be consistent with the verified import graph at authoring time (research E9); a listed
   edge that the code does not have is a map defect to fix in the same commit (the map describes
   the code, not aspirations).
5. **Size discipline**: the whole document stays within the <10-minute read budget (SC-006);
   reviewers push back on additions that would bloat it (spec Edge Case). Rows stay one-line.
   **Pinned executable caps** (r010 F6 — the SC-006 validation closure, quickstart Q9):
   ≤ **300 lines** (`wc -l`), ≤ **3000 words** (`wc -w`), exactly **one** `ARCHITECTURE*.md` at
   the repo root, and the `##` headings are exactly the four required sections of §2 in order
   (any other `##` heading — e.g. a C4-style layer — fails; FR-013/SC-006). Caps rationale:
   ship-time estimate ≈ 80–100 lines / ≈ 1500–1800 words (21 one-line rows + four sections);
   10 min at ~200 wpm ≈ 2000 words, so 3000 words ≈ 1.5× the nominal read budget — headroom for
   legitimate component growth (~1 line per component) while any bloat past it fails the cap.

## 4. Authoring & update discipline

- The map is authored/updated **in the same repository, same commit** as structural code changes
  (FR-009; commit-discipline-contract.md).
- Content audience: task-executing agents and maintainers of this repo (spec Assumptions) — no
  external consumers, no platform integration.
- The map must ship inside the delivery image (Dockerfile COPY) so the container gate can check
  it (layout-consistency-contract.md §4).

## 5. Anti-contract (explicitly forbidden)

- No multi-layer/C4 diagrams or component hierarchies beyond the flat table (FR-013). The §2 overview diagram is permitted only as a flat, single-service request-flow view (no layer-modeling semantics); anything implying multi-layer/C4 modeling still fails closed.
- No external platform references or hosted-modeling dependencies (FR-013, spec Scope Boundaries).
- No hand-maintained derived state that duplicates the index or ledger (mirrors Constitution
  Principle III's "index is auto-generated" spirit — the map is authored prose, not a cache).