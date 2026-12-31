# Phase 1 Data Model — Living Architecture Context

**Feature**: 005-architecture-context | **Date**: 2027-01-01

This feature introduces **no storage entities and no server state** — the runtime data model
(`StoreBackend`, skills/proposals/audit, workflow ledger events) is unchanged. What follows are
the feature's own document-level entities, the correspondence they encode, and the validation
rules each requirement imposes on them.

## 1. Entities

### 1.1 ArchitectureMap

The single living architecture artifact (FR-001..FR-005).

| Field | Type | Constraint |
|---|---|---|
| path | repo-relative path | `ARCHITECTURE.md`, repo root (R1 research decision) |
| sections | ordered Markdown sections | exactly four: `Overview` (container-level system description), `Components` (the component table), `Reusable infrastructure` (FR-004 inventory), `Boundary rules` (cross-component dependency directions) |
| component_entries | set of `Component` | one per coverage-set member (R2 pinned set: 21 at ship time); no multi-layer modeling (FR-013) |
| infrastructure_inventory | list of `{capability, pointer}` | every capability that new work can reuse; pointer = in-repo path(s) |
| provenance | implicit | same git repository/history as the code it describes (FR-001); no external platform (FR-013) |
| size | bytes | bounded so a maintainer reads it in <10 minutes (SC-006); single document. **Pinned executable caps** (r010 F6, map contract §3 rule 5, quickstart Q9): ≤300 lines, ≤3000 words, exactly the four `##` sections of map contract §2 in order, one `ARCHITECTURE*.md` at root |

**Validation rules**
- Every `component_entries[].path` ∈ coverage set (R2) and vice versa — set equality, both directions (SC-001).
- Every entry has non-empty responsibility AND non-empty boundary statement (FR-002, FR-003).
- No component entry for `tests/`, root files, `templates/`, `skills/`, `specs/` (R2 — they may appear in prose only).

### 1.2 Component

One source-tree unit with a responsibility and a boundary.

| Field | Type | Constraint |
|---|---|---|
| path | relative path, e.g. `src/mcp_skills/store/local.py` (module) or `src/mcp_skills/store/` (package) | the map's key; **canonical key form** (single spec: layout-consistency-contract §2, r010 F4): module = path as spelled, no trailing slash; package = directory path + exactly one trailing slash; byte-identical to coverage-set enumeration (SC-001 diffability) |
| kind | `module` \| `package` | packages = directories **containing `__init__.py`** (R2/E4); a directory without `__init__.py` is not a package and yields no entry; kind is decided by the tree, never by the path token's spelling |
| responsibility | non-empty text | what the component does (FR-002) |
| owns | non-empty text | what it owns / is authoritative for (FR-003) |
| not_owns | non-empty text | what it explicitly does NOT own (FR-003 — the boundary half that prevents parallel-work duplication) |
| depends_on | list of paths (or `∅`) | allowed dependency directions only (FR-003); must match the verified import graph (research E9) — a component may only list directions that exist or are sanctioned; **`workflow/` must state it never imports `store/`** (existing FR-024 boundary, E9) |

**Relationships**: a `package` entry's children are themselves `Component` entries; the
component table is flat (no nesting) — the parent/child relation is carried by the path strings.

### 1.3 LayoutContract

The correspondence between README's Project layout section and the source tree (FR-006).

| Field | Type | Constraint |
|---|---|---|
| source | README section | `## Project layout` heading + first fenced ```` ```text ```` block after it |
| src_lines | canonical keys | lines of the block resolving under `src/mcp_skills/` (glyph/comment-stripped, indentation stack, normalized per §1.4 canonical-key rules) — the only compared subset (spec Assumption) |
| tree_set | canonical keys | the pinned coverage set (R2), computed from the filesystem, emitted in canonical-key form (§1.4) |
| relation | set equality | `src_lines == tree_set`; any asymmetry fails (FR-006 both directions) |

**Failure classes** (all fail closed, message names the reason — F5):
1. section missing → "layout section missing";
2. block missing/unclosed → "layout block missing/unparseable: …";
3. unnormalizable line inside the src subtree → names line no. + content;
4. resolvable mismatch → names every mismatched entry (FR-006/SC-002).

### 1.4 CoverageSet (pinned — F3; canonical key — r010 F4)

The enumeration algorithm shared by the layout check and the map-coverage check, so SC-001 and
FR-006 speak of one set; its **canonical-key rules are the single normalization spec** for every
consumer (README block, ARCHITECTURE.md table, this data model, and the one pytest implementation —
layout-consistency-contract §2 is the normative source):

```text
enumerate(root = src/mcp_skills/):
  include: every *.py file (any depth), EXCEPT basename == "__init__.py"
           → canonical key = repo-relative path as spelled, NO trailing slash
  include: every directory (any depth) THAT CONTAINS __init__.py
           → canonical key = directory path + exactly ONE trailing "/"
           (a directory without __init__.py is NOT a package → no entry;
            the root src/mcp_skills/ itself is the anchor, not an entry)
  exclude: __pycache__/, *.pyc, fixtures/caches of any kind
  stop:    no recursion outside root
```

Ship-time result (research E4): 21 entries — top-level `__main__.py, config.py, server.py,
service.py, web.py`; `store/` + 8 modules; `workflow/` + 6 modules. Unchanged by the F4 fix
(`store/` and `workflow/` both contain `__init__.py`, so both remain package entries; the previous
"every directory at any depth" wording was the contradiction triage r009 flagged).

**Out of scope by decision (R2)**: `tests/`, root files, `templates/`, `skills/`, `specs/` —
infrastructure, not source components; they may appear in map prose but never as entries.

### 1.5 DispatchContextBundle

The material handed to a task executor (FR-010; Key Entities "Dispatch context bundle").

| Field | Source | Constraint |
|---|---|---|
| constitution | `.specify/memory/constitution.md` | per existing rule 1 (full text for design/impl/acceptance tasks; excerpt allowed for mechanical tasks) — unchanged |
| architecture_map | `ARCHITECTURE.md` full text | every dispatch, every task type (R5 — no gradation; SC-004's 100% is unambiguous). **Content preconditions (r010 F5 — dispatch-injection-contract §1.1)**: validated on a **single bytes snapshot** — non-empty, all four map-contract §2 sections present, Components table parseable; any failure ⇒ abort + return to user (same fail-closed branch as unreadable), message names the failed precondition |
| constitution_hash | sha256 first 12 hex of constitution at dispatch time | recorded in `run_dispatched.payload.constitution_hash` (existing field — unchanged) |
| archmap_token | `archmap=<sha256 first 12 hex of ARCHITECTURE.md bytes>` | computed over the **same validated bytes snapshot** that is injected (no re-read between validation, hashing, injection — TOCTOU guard); appended to `run_dispatched.payload.anchor.summary` free text, exactly one token, anchored grammar per §1.6 (F1 path (a) — new convention, new field nowhere) |

**Completeness invariant (SC-004)**: after landing, every `run_dispatched` line recorded **within
the landing-boundary population** (dispatch-injection-contract §3: `skill_version` =
`speckit-hyperdrive@N`, N ≥ N_land — the version returned by the apply that landed rule 1) carries
both hashes (constitution_hash field non-empty + archmap token in summary); zero dispatches proceed
while the map is unreadable or fails content preconditions (fail-closed, US3-AS3 + r010 F5).

### 1.6 ArchMapHashToken

| Aspect | Definition |
|---|---|
| canonical form | `archmap=` + 12 lowercase hex chars. **Word-boundary anchored grammar (r010 F3 — dispatch-injection-contract §2)**: detection `\barchmap=[0-9a-f]{12}\b` (jq source `\\b`); extraction captures the hex group and asserts `length == 12`; freshness uses the all-tokens variant (`match(re; "g")`) so duplicate tokens stay visible; unanchored or first-match-only matching is forbidden |
| writer placement | last element of `anchor.summary` (`<summary> archmap=<12-hex>`, one space, nothing after); exactly one token per summary — replace, never double-append |
| derivation | `sha256(ARCHITECTURE.md bytes)[:12]` at dispatch time — mirrors rule 1's constitution_hash convention (research E6/E8); bytes = the same validated snapshot as injection (TOCTOU guard) |
| location | `anchor.summary` only (never `anchor.artifacts`, never a top-level payload key — closed schemas untouched, research E5/R5) |
| size budget | ≈ 25 bytes of the 2048-byte `META_MAX_BYTES` summary bound |
| scope | forward-looking, **boundary-pinned**: the audit population is `run_dispatched` events with `skill_version` = `speckit-hyperdrive@N`, N ≥ N_land (the apply-returned version; dispatch-injection-contract §3); pre-landing lines stay token-less forever — no backfill (append-only, rule 5) |

## 2. State transitions

**None added.** The run state machine (pending/running/verified/failed/cancelled, ledger skill +
hyperdrive rule 4) is unchanged; the archmap token rides the existing `run_dispatched` event.
The ArchitectureMap has no lifecycle state — it is a document versioned by git.

## 3. Requirement → entity trace

| Requirement | Entity/field carrying it |
|---|---|
| FR-001 (same-repo versioning) | ArchitectureMap.provenance |
| FR-002 (per-component responsibility) | Component.responsibility; coverage via CoverageSet set-equality (SC-001) |
| FR-003 (boundary rules) | Component.owns / not_owns / depends_on; ArchitectureMap "Boundary rules" section |
| FR-004 (infrastructure inventory) | ArchitectureMap.infrastructure_inventory |
| FR-005 (discoverability) | AGENTS.md pointer (repo-guidance file, not a Spec Kit asset — research E11) |
| FR-006/FR-007 (check + gate) | LayoutContract relation; runs via tests/ → make test container gate (research E1) |
| FR-008 (ship-green) | LayoutContract validated against current tree at ship; README gains workflow/ subtree |
| FR-009 (same-commit clause) | hyperdrive rule 7 extension (workflow clause, not a model entity) |
| FR-010 (injection + fail-closed) | DispatchContextBundle.architecture_map + archmap_token; fail-closed mirrors rule 1 |
| FR-011 (two-phase skill writes) | Process constraint on the rule changes — Constitution Principle II |
| FR-012/FR-013 (no official assets, no platform/C4) | Scope constraints — ArchitectureMap is single-doc, in-repo, plain text |
| SC-001..SC-006 | mapped above; SC-004 → DispatchContextBundle invariant (boundary-pinned population + content preconditions) + dispatch-injection-contract §3 queries (r010 F2/F3/F5 fixes); SC-005 → commit-discipline-contract §2 two-class audit (ADR+name-status + synthetic deletion verification, r010 F1 fix); SC-006 → ArchitectureMap.size pinned caps + quickstart Q9 (r010 F6) |