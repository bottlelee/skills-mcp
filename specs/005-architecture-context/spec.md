# Feature Specification: Living Architecture Context — Architecture Map, Dispatch Injection & Drift Dual Defense

**Feature Branch**: `006-architecture-context`

**Created**: 2027-01-01

**Status**: Draft

**Input**: User description: "背景：本倉（mcp-skills，SOP 庫 / MCP server）以 Spec Kit（SDD）開發。評估 ArDD（Architecture Driven Development）白皮書（https://architecturedrivendevelopment.com/blog/architecture-driven-development）後，用戶決定借鑑其「架構作為一等 context 產物」的思想，補三個缺口：(1) 活架構地圖產物（living architecture map）：本倉目前系統級知識散在 README.md（Project layout、env vars、contracts）與 AGENTS.md，無單一產物描述「組件職責、邊界規則（什麼不擁有什麼）、既有基礎設施清單」，導致 AI agent 缺系統級 context、並行開發時可能重複建設。需建立一個 container 級（本倉是單一 Python 服務，不需要全套四層 C4）的輕量架構產物，與代碼同倉、隨代碼版本化。(2) dispatch 注入：speckit-hyperdrive 工作流 dispatch subagent 時，除 constitution 外附此架構地圖，使任務執行者獲得系統級 context（hyperdrive 規則 1 的擴充）。(3) drift 雙防線：(a) 自動化測試比對 README 的 Project layout 段與實際 src/ 樹，不一致即紅——納入 `make test` 交付門（Constitution Principle I）；(b) commit 紀律條款：改動 src/ 結構（增刪模組、改依賴方向）的 commit 必須同 commit 更新架構產物（hyperdrive 規則 7 的擴充）。範圍護欄：僅上述三項。不引入外部平台（不用 uxxu.io 之類產品）、不做全套 C4 四層建模、不改 Spec Kit 官方文件（.opencode/commands/、.specify/ 模板腳本）。"

## User Scenarios & Testing *(mandatory)*

This repo (mcp-skills — a reusable SOP library exposed as an MCP server) is developed through Spec Kit (spec-driven development). System-level knowledge — what the components are, where the boundaries lie, what already exists — is currently scattered across `README.md` (Project layout, env vars, contracts) and `AGENTS.md`, with no single artifact that a task executor can trust as one source of truth. The consequence: AI agents lack system-level context and parallel work risks duplicating existing infrastructure; and documented structure silently rots away from the code (a known instance exists today: README's Project layout omits the `workflow/` package that lives in `src/mcp_skills/`). After evaluating the ArDD whitepaper's "architecture as a first-class context artifact" idea, this feature closes three gaps: a living architecture map, dispatch injection of that map into the hyperdrive workflow, and a dual drift defense (an automated consistency check in the delivery gate + a same-commit update discipline).

### User Story 1 - Living architecture map (Priority: P1)

As a maintainer or AI agent working on this repo, I want a single, lightweight, container-level architecture artifact that lives in the repository and is versioned together with the code, describing each component's responsibilities, the boundary rules (what each component owns, what it explicitly does not own, allowed dependency directions), and an inventory of existing infrastructure — so that any task executor gets system-level context from one authoritative document instead of reconstructing it from scattered notes, and parallel work does not rebuild what already exists.

**Why this priority**: It is the first-class artifact everything else builds on — dispatch injection (US 3) has nothing to inject, and the same-commit discipline (US 2) has nothing to keep current, without it. It is independently valuable even on its own: maintainers and agents can consult it immediately.

**Independent Test**: The artifact exists in the repo as a plain-text document; a reviewer verifies it enumerates every source-tree component with a responsibility + boundary statement plus the reusable-infrastructure inventory, and can answer "which component owns X?" and "does reusable infrastructure for Y already exist?" from the artifact alone. Delivers value on its own as the single system-level context reference.

**Acceptance Scenarios**:

1. **Given** the repository at any delivered commit, **When** a maintainer or agent opens the architecture artifact, **Then** it contains an entry for every component of the source tree — responsibility plus boundary statement — and a list of existing reusable infrastructure.
2. **Given** a change to the code, **When** a maintainer traces the artifact's history in the repository, **Then** the artifact's revisions are traceable in the same git history as the code changes they describe (in-repo, versioned with the code).
3. **Given** an agent planning new functionality, **When** it consults the artifact before designing, **Then** it can identify existing infrastructure it should reuse instead of rebuilding (e.g., the storage backends, locking, diff, index, and workflow-ledger capabilities that already exist in the codebase).
4. **Given** the artifact, **When** a reviewer checks its shape and size, **Then** it is a single container-level document — no multi-layer (C4-style) modeling, no dependency on any external platform.

---

### User Story 2 - Drift dual defense (Priority: P2)

As a maintainer, I want two defense lines so documented structure cannot silently rot: (a) an automated check comparing README's Project layout section against the actual source tree, going red on any mismatch, running inside the container delivery gate; and (b) a commit-discipline clause requiring that any commit changing `src/` structure (adding/removing modules, reversing dependency direction) updates the architecture artifact in the same commit.

**Why this priority**: The map from US 1 starts decaying the moment code moves; the defenses must exist from day one. The failure mode is not hypothetical — README's layout section already omits the `workflow/` package that exists in the tree today.

**Independent Test**: Seed an intentional mismatch between README's layout section and the tree → the delivery gate goes red and names the mismatched entries; revert → green. Separately, the commit-discipline clause is inspectable in the workflow's commit contract, and structural commits in the audit trail carry the artifact update.

**Acceptance Scenarios**:

1. **Given** README's Project layout section and the actual source tree at delivery state, **When** the container delivery gate runs, **Then** the layout consistency check passes alongside the rest of the suite (all green).
2. **Given** an intentional mismatch (a module present in the tree but undocumented in the README layout section, or vice versa), **When** the delivery gate runs, **Then** the gate is red and the failure names the mismatched entries.
3. **Given** the check is introduced, **When** it first runs, **Then** it passes against the current tree — pre-existing mismatches (e.g., the undocumented `workflow/` package) are resolved as part of this feature, not grandfathered.
4. **Given** a commit that adds/removes a module or reverses a dependency direction, **When** it is committed under the workflow's commit contract, **Then** the same commit also updates the architecture artifact, and README↔tree consistency remains enforced by the automated check.

---

### User Story 3 - Dispatch injection into the hyperdrive workflow (Priority: P3)

As a speckit-hyperdrive orchestrator, I want every subagent dispatch to carry the architecture map in addition to the constitution (an extension of the rule-1 injection discipline), so that every task executor starts with system-level context and neither duplicates existing infrastructure nor violates boundary rules.

**Why this priority**: It consumes the US 1 artifact — injection is meaningless before the map exists — but it is in scope because injection is the point of "architecture as context": the map earns its keep only when it reaches task executors.

**Independent Test**: Run a dispatch cycle under the workflow and verify every dispatch's material contains both the constitution and the architecture map; verify the fail-closed behavior when the map cannot be read.

**Acceptance Scenarios**:

1. **Given** the workflow dispatches a task subagent, **When** dispatch materials are assembled, **Then** they include the constitution (per the existing injection rules) and the architecture map.
2. **Given** a dispatched subagent, **When** it reads its materials, **Then** it has the component responsibilities and boundary rules available without reconstructing them across the repo.
3. **Given** the architecture map is unreadable or missing at dispatch time, **When** injection runs, **Then** the dispatch fails closed and control returns to the user — mirroring the existing fail-closed behavior for constitution injection.

---

### Edge Cases

- README's Project layout section is deleted or renamed → the consistency check fails closed with a message naming the missing section; it never passes silently.
- Incidental or generated files inside `src/` (caches, fixtures) → excluded from comparison; the check compares source modules/packages per the layout contract, not arbitrary files.
- A structural change that keeps the same tree (dependency direction reversal, responsibility shift) → the automated check cannot see it; the commit-discipline clause covers it. When both defenses apply, both fire.
- The architecture map is missing or unreadable at dispatch time → fail closed: the dispatch aborts and returns control to the user (no degraded silent dispatch).
- Parallel branches both update the map → merge conflicts resolve like any in-repo document; at delivery, the layout check is the arbiter of README↔tree consistency.
- Artifact growth pressure → the single-document, container-level constraint (SC-006) is the check; multi-layer modeling is out of scope, and reviewers push back on additions that would bloat the artifact.

## Scope Boundaries *(out of scope)*

- No external architecture platform or service (no uxxu.io-style products, no hosted modeling tools).
- No full C4 four-layer modeling — container level only.
- No changes to Spec Kit official assets: `.opencode/commands/`, `.specify/` templates, scripts, memory files (read-only; upgrades are managed upstream).
- No redesign of `README.md` beyond resolving layout consistency; no change to runtime server behavior.
- No mechanical git hook for commit discipline — enforcement is a workflow clause, audited via git history; the automated defense line is the layout check.

## Requirements *(mandatory)*

### Functional Requirements

**Living architecture map (US 1)**

- **FR-001**: The repository MUST contain a single living architecture artifact, committed to the same repository as the source code and versioned together with it (same git history).
- **FR-002**: The artifact MUST describe, at service (container) level, the responsibilities of each component of the source tree — one entry per component, no multi-layer modeling.
- **FR-003**: The artifact MUST state boundary rules per component: what it owns, what it explicitly does not own, and the allowed dependency direction between components.
- **FR-004**: The artifact MUST include an inventory of existing infrastructure — capabilities already present in the codebase that new work can reuse — so that reuse candidates are discoverable before building.
- **FR-005**: The artifact MUST be discoverable from the repo's agent-guidance entry point (`AGENTS.md`), so a task executor finds it without prior knowledge.

**Drift dual defense (US 2)**

- **FR-006**: An automated check MUST compare README's Project layout section against the actual source tree (module/package level) and MUST fail the run on any mismatch — including entries documented in the README but absent from the tree, and source modules present in the tree but undocumented in the README.
- **FR-007**: The layout consistency check MUST execute as part of the container delivery gate (`make test`, Constitution Principle I): a green delivery requires a green check.
- **FR-008**: At the moment the check ships, it MUST pass against the current tree: the first implementation MUST resolve every pre-existing README↔tree mismatch (known instance: the `workflow/` package exists in `src/mcp_skills/` but is undocumented in README's Project layout).
- **FR-009**: The commit-discipline clause MUST require that any commit changing `src/` structure — adding/removing modules or packages, or changing dependency direction — updates the architecture artifact within the same commit.

**Dispatch injection (US 3)**

- **FR-010**: The workflow dispatch contract MUST be extended so that every subagent dispatch receives the architecture map in addition to the constitution; if the map is unreadable at dispatch time, the dispatch MUST fail closed and return control to the user.

**Governance & scope constraints**

- **FR-011**: Changes to the `speckit-hyperdrive` skill (rule 1 — dispatch injection; rule 7 — commit discipline) MUST land through the two-phase skills write flow (`propose_skill_change` → full-diff review → explicit user consent → `apply_skill_change`) per Constitution Principle II; direct edits to the live skill store are forbidden. The repo-root `skills/` mirror is synchronized through ordinary git commits.
- **FR-012**: This feature MUST NOT modify Spec Kit official assets (`.opencode/commands/`, `.specify/` templates, scripts, memory files).
- **FR-013**: This feature MUST NOT introduce an external architecture platform or service, and MUST NOT adopt multi-layer (C4-style) modeling.

### Key Entities

- **Architecture map**: the single in-repo plain-text artifact. Key attributes: component entries (responsibility, boundary, dependency direction), the reusable-infrastructure inventory, and provenance (in-repo versioning). Lightweight by contract: container level only, one document.
- **Component**: a unit of the source tree (package/module) that owns a responsibility and boundary statement; referenced by layout-contract entries.
- **Layout contract**: the correspondence between README's Project layout section and the source tree, enforced by the automated consistency check.
- **Dispatch context bundle**: the material handed to a task executor — constitution plus architecture map — whose completeness is auditable from dispatch records.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** (coverage): 100% of source-tree components at layout-contract granularity appear in the architecture map with a responsibility and boundary statement — verifiable by diffing the tree enumeration against the map's entries.
- **SC-002** (drift detection): any seeded README↔tree mismatch is caught by the delivery gate on its next run (100% catch rate across seeded drifts), and the failure message names the mismatched entries.
- **SC-003** (zero drift at delivery): whenever the delivery gate is green, README's Project layout section and the source tree are consistent; the known pre-existing drift (undocumented `workflow/` package) is resolved by ship and does not recur.
- **SC-004** (context delivery): after landing, 100% of workflow task dispatches carry both the constitution and the architecture map (auditable from dispatch records); zero dispatches proceed while the map is unreadable.
- **SC-005** (same-commit discipline): after the commit-discipline clause lands, 100% of commits that change `src/` structure include an architecture-map update in the same commit (auditable via git history).
- **SC-006** (lightweight): the artifact remains a single document a maintainer can read in under 10 minutes and that covers every component without multi-layer diagrams.

## Assumptions

- The artifact is a single plain-text (Markdown) document in the repo, consistent with the repo's pure-text, git-friendly storage philosophy (Constitution Principle III); its exact path and format are decided at planning time within the constraints of FR-001..FR-005.
- Layout-check comparison granularity: the `src/` portion of README's Project layout section, at module/package level; incidental files are excluded; layout entries describing paths outside `src/` are not part of the automated comparison — this feature's drift target is the source tree.
- Pre-existing drift is resolved, not grandfathered (FR-008): README's layout section is brought into consistency with the current tree as part of this feature.
- The `speckit-hyperdrive` rule changes land as updates to the live skill (global scope) through the two-phase flow (FR-011); the repo-root `skills/speckit-hyperdrive.md` mirror is synchronized by ordinary commit.
- Injection follows the workflow's existing dispatch-material mechanism; dispatch records (ledger payloads) capture what was injected, so SC-004 is auditable after the fact.
- Commit-discipline enforcement is a workflow clause (audited via git history per SC-005), not a mechanical git hook; the automated defense line is the layout check.
- No new runtime behavior: this feature touches documentation, tests, and workflow rules only — server code paths, the tool surface, and storage are unchanged.
- The audience of the artifact is task-executing agents and human maintainers of this repo; no external consumers exist.