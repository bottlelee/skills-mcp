# Phase 0 Research — Living Architecture Context

**Feature**: 005-architecture-context | **Date**: 2027-01-01 | **Plan**: [plan.md](./plan.md)

Inputs: [spec.md](./spec.md) (gate=PASS, user-approved), [constitution](../../.specify/memory/constitution.md) (v1.1.0), boxer gate findings F1–F5 (r004), OQ-001 resolution (path (a), user-decided).

All repo facts below were verified by direct inspection during this plan run (hyperdrive rule 8 — evidence discipline). Sources are cited as `path:line` or command output.

**Rework r010 note (triage-log r009 verdicts)**: evidence E1–E12 is unchanged; decisions R2/R3/R5/R6/R7 carry inline **r010 update** notes where the plan rework superseded the Phase 0 wording (canonical key — F4; anchored token grammar — F3; landing boundary — F2; ADR audit query — F1; content preconditions — F5). The contracts are normative where they disagree with Phase 0 text.

## Evidence log (verified repo facts)

| # | Fact | Source |
|---|------|--------|
| E1 | `make test` = `podman build --format docker -t mcp-skills .` + `podman run --rm --entrypoint python3 mcp-skills -m pytest -q tests`. A new test under `tests/` therefore runs in the container delivery gate with **zero Makefile change**. | `Makefile:17-19` |
| E2 | The delivery image ships exactly: `pyproject.toml`, `README.md`, `src/`, `templates/`, `tests/`, `vendor/` (`COPY pyproject.toml README.md ./` etc.). `AGENTS.md`, `Makefile`, and any new root doc are NOT in the image unless a COPY line is added. | `Dockerfile:25-36` |
| E3 | README's `## Project layout` section is a fenced ```` ```text ```` block (lines 273–299). It lists root files, `tests/`, `src/mcp_skills/` (5 modules + `store/` with 8 children). **Confirmed pre-existing drift**: the `workflow/` package (7 modules incl. `__init__.py`) exists in the tree but is absent from the block — the FR-008 known instance. `store/` children in the block match the tree exactly (base, local, sqlite, skill, merge, index, diff, lock). | `README.md:271-299`; `find src/mcp_skills` |
| E4 | Source-tree enumeration at layout-contract granularity (modules = `*.py` minus `__init__.py`; packages = directories with `__init__.py`; `__pycache__` excluded): top-level 5 (`__main__.py`, `config.py`, `server.py`, `service.py`, `web.py`) + `store/` (package + 8 modules) + `workflow/` (package + 6 modules: contract, fold, gate, ledger, paths, service) = **21 entries**. | `find src/mcp_skills -type f` (pycache filtered) |
| E5 | `run_dispatched` payload is a **closed schema**: required keys `skill, task_id, round, anchor, constitution_hash, skill_version, agent, model`; optional `blocked_by`; **unknown top-level keys refused** (strict contract R10/[P7]). `anchor` is strict `{artifacts: list[str], summary: str}` — both subkeys required, unknown subkeys refused; each field ≤ `META_MAX_BYTES` = **2048 utf-8 bytes**. `constitution_hash` = non-empty string at the contract layer; the 12-hex shape is hyperdrive practice, not server enforcement. | `src/mcp_skills/workflow/contract.py:225-246, 298-330, 509-532`; `src/mcp_skills/service.py:49` |
| E6 | Hyperdrive **rule 1** (mirror v24): dispatch injects `.specify/memory/constitution.md`; `constitution_hash` records "the sha256 first 12 chars" of the injected version; **fail-closed**: "讀不到即中止並交還用戶" (unreadable ⇒ abort, return control to user). **Rule 7**: the five-step commit contract (product → gate PASS → metrics backfill → commit → `commit_landed` verification). **Rule 13**: prompt/flow improvements land at the skill layer via two-phase MCP write; Spec Kit official files are read-only. **Rule 8**: evidence discipline (cite sources in anchor/notes). | `skills/speckit-hyperdrive.md:48, 54-55, 61` |
| E7 | Ledger skill v6: `run_dispatched` payload row documents `anchor{artifacts,summary}`; the skill "只承載格式與機制" (carries format & mechanism only) — policy changes go to `speckit-hyperdrive` via two-phase propose. The anchor shape itself has no key-value sub-convention for summary text. | `skills/speckit-hyperdrive-ledger.md:40, 117` |
| E8 | Live ledger practice: every `run_dispatched` line carries `constitution_hash` as 12-hex (e.g. `9900ebe34b6e`); `anchor.artifacts` is routinely `[]`; `anchor.summary` is free-form zh/en text well under 2048 bytes. A token appended to summary is compatible with all observed writers. | `specs/005-architecture-context/events.jsonl:1,5,6` |
| E9 | Verified intra-repo dependency graph (grep of all `from .` / `from mcp_skills` imports): `__main__→server`; `server→{config, service, store, workflow, web(lazy)}`; `service→{config, store(base/index/diff/merge/skill)}`; `workflow/{service,ledger,fold,gate}→mcp_skills.service` + `workflow`-internal (`contract`, `paths`, `fold`, `gate`, `ledger`); `store/local→{base,skill,lock}`; `store/sqlite→{base,skill}`; `store/merge→skill`; `store/__init__→{..config, base, backends}`; leaves (no internal imports): `config`, `web` (stdlib+uvicorn only), `store/{base,diff,index,lock,skill}`, `workflow/paths`. **`workflow/` never imports `store/`** (an existing, commented boundary — FR-024, `server.py:321`). | grep across `src/mcp_skills/**/*.py` |
| E10 | Precedent from feature 004: doc-surface tests read `README.md` from inside the image (which is why `Dockerfile:25` copies it) and use **skip-with-reason** for surfaces absent from the image (`docs/design.md`). This feature deliberately diverges: spec edge cases demand **fail closed, never pass silently** (FR-006, F5) — absence of a compared artifact is a red failure naming the reason, not a skip. | `tests/unit/test_governance_limitation_docs.py` (header) |
| E11 | `AGENTS.md` (66 lines, repo root) is the agent-guidance entry point — the FR-005 discoverability hook. It is repo-owned guidance, **not** a Spec Kit official asset (`.opencode/commands/`, `.specify/` templates/scripts/memory), so editing it is inside the guardrails. `README.md` likewise. | `AGENTS.md`; spec Scope Boundaries |
| E12 | `setup_plan.py`'s `BRANCH` field reads env `SPECIFY_FEATURE` (`common.py:82-83`) → printed `005-architecture-context`; the actual git branch is `006-architecture-context` (`git branch --show-current`). Independent per F2 closure (hook branch vs feature-dir numbering); the git branch is authoritative for the commit. | `.specify/scripts/python/common.py:82-83`; git |

## Research questions

### R1 — Where does the architecture map live, and in what format?

- **Decision**: single file `ARCHITECTURE.md` at the repo root; plain Markdown; one container-level document (overview, component table, reusable-infrastructure inventory, boundary rules).
- **Rationale**: root-level placement follows the repo's existing convention (`README.md`, `AGENTS.md`, `Makefile`, `Dockerfile` all at root) and makes the FR-005 pointer from `AGENTS.md` a one-hop reference; plain Markdown satisfies Principle III (pure-text, git-friendly, diffable) and versioning-with-code (FR-001, same git history). A table-keyed component list keeps SC-001's "diff tree enumeration against map entries" mechanical. SC-006's <10-minute budget bounds the document.
- **Alternatives considered**: `docs/architecture.md` (repo has no established `docs/` convention — the only `docs/` content is untracked demo material; deeper path = lower discoverability for agents); a README section (conflates the layout contract with the map, bloats the already 299-line README, and the map needs to be independently COPY-able into the image per E2/E10); multi-file/C4-style layered docs (explicitly out of scope — FR-013, SC-006).

### R2 — What is the automated comparison / map-modeling coverage set? (F3 — pinned)

- **Decision**: the set is **`src/mcp_skills/` only**, at the following pinned granularity:
  - **Included**: every `.py` module at any depth under `src/mcp_skills/` **except** `__init__.py` (package marker, not a component); every package directory at any depth (currently `store/`, `workflow/`).
  - **Excluded**: `__init__.py` files; `__pycache__/` and `*.pyc`; fixtures/caches inside `src/` (spec Edge Cases — "incidental or generated files … excluded").
  - **Out of the set entirely**: `tests/` (organized by test type, not by architecture; already described in README and in AGENTS.md guidance), root files (`pyproject.toml`, `Dockerfile`, `Makefile`, `README.md`), `templates/`, `skills/`, `specs/` — these are project infrastructure, not source-tree components. They may appear in the map's prose (e.g., infrastructure inventory pointers) but **never as component entries**, so SC-001's set-diff stays exact.
  - Layout-block lines describing paths outside `src/` are **not compared** (spec Assumptions: "this feature's drift target is the source tree").
- **Resulting pinned set**: 21 entries (E4). FR-002/SC-001 acceptance baseline = the map's component-entry paths equal this set exactly (both directions: no tree component without a map entry; no phantom map entry).
- **r010 update (F4)**: granularity confirmed as E4's — a package is a directory **containing
  `__init__.py`** (the layout contract's earlier "every directory at any depth" wording was the
  contradiction and is removed); the canonical key form is pinned — module = path as spelled (no
  trailing slash), package = directory + exactly one trailing slash — as the single normalization
  spec shared by all four consumers (layout-consistency-contract §2; data-model §1.2/§1.4).
- **Rationale**: matches the spec Assumption (module/package granularity on the `src/` portion of the layout block); file-level granularity inside packages matches the README's own existing style (it already enumerates all 8 `store/*.py` children — E3), so no README re-format beyond the FR-008 workflow addition is needed; package-marker exclusion keeps the check stable against Python packaging boilerplate.
- **Alternatives considered**: package-only granularity (too coarse — the README already itemizes store modules, and a coarse check would miss intra-package drift the map is meant to prevent); including `tests/` or root files (spec Assumptions explicitly scope drift to the source tree; including them adds brittle churn surface for zero architectural gain); full file-level including `__init__.py` (README doesn't list markers, and they carry no independent responsibility).

### R3 — How is the README layout block parsed, and what does "unparseable" mean? (F5)

- **Decision**: locate the `## Project layout` heading; require a fenced ```` ```text ```` block after it; walk the block's tree lines (strip tree-drawing glyphs `├─ └─ │ #`, trailing `#` comments, indentation) maintaining a directory stack anchored at the `src/mcp_skills/` line; each normalized path becomes a set element. **Fail-closed classes** (each red, message names the reason — never a silent partial comparison):
  1. `## Project layout` section absent/renamed → "layout section missing" (spec Edge Case).
  2. Section present but no fenced ```` ```text ```` block (missing fence, unclosed fence) → "layout block missing/unparseable: …".
  3. A line inside the `src/mcp_skills/` subtree that yields no normalizable path → names the line number + content ("unparseable layout line").
  Resolvable-but-mismatching sets are ordinary set-diff failures naming each mismatched entry (FR-006/SC-002).
- **Rationale**: the block's concrete format is verified (E3); parsing is pure text, no external deps. F5's requirement (boxer finding) is that unparseable ≠ silently skipped — every parse defect is a named red.
- **r010 update (F4)**: normalized paths are emitted as **canonical keys** (package = `dir/` with
  one trailing slash; module = path as spelled; kind decided by the tree) — layout-consistency-
  contract §2/§3 is the single normalization spec; the old "strip trailing `/`" comparison detail
  is replaced.
- **Alternatives considered**: strict tree-glyph parsing (brittle to cosmetic edits); regexing arbitrary `src/...` strings anywhere in README (picks up prose mentions outside the layout block — false positives); markdown-heading-based layout (not the repo's format).

### R4 — Where does the check run, and what ships in the image?

- **Decision**: one new pytest module `tests/unit/test_layout_consistency.py` (pure repo-file test, no backend parametrization — it touches no storage); it is picked up automatically by `pytest -q tests` inside the `make test` container gate (E1) — **no Makefile change**. The `Dockerfile` gains one COPY entry (`ARCHITECTURE.md` alongside `README.md`, E2/E10 precedent). Both compared artifacts (README, ARCHITECTURE) must exist in the image; **absence is a fail-closed red naming the artifact**, not a skip (deliberate divergence from the 004 skip-with-reason precedent, E10, because the spec demands "never passes silently").
- **Rationale**: Constitution Principle I — the check must run in the container gate; putting it in `tests/` is the only way to join the existing gate without touching the Makefile or the image's pytest invocation. The Dockerfile line is a build-manifest change (shipped data), not a runtime/server-behavior change — the guardrail "no runtime change" is preserved (zero `src/` edits).
- **Alternatives considered**: a standalone script target in the Makefile (changes the gate's shape; unnecessary — pytest is the gate's engine); host-only check outside the image (violates Principle I); skip-with-reason when artifacts absent (violates the spec's fail-closed edge cases).

### R5 — Injection mechanism and hash convention (FR-010, F1/OQ-001 path (a))

- **Decision**:
  - **What**: extend hyperdrive **rule 1** — every dispatch injects the full text of `ARCHITECTURE.md` in addition to the constitution. No task-type gradation for the map (unlike the constitution's full-vs-excerpt split): the document is bounded by SC-006, so one rule covers all dispatch types and SC-004's "100%" is unambiguous.
  - **Hash**: sha256 of the `ARCHITECTURE.md` file bytes at dispatch time, **first 12 hex chars** — mirroring rule 1's `constitution_hash` convention exactly (E6: "sha256 前 12 碼"; E8: live 12-hex practice).
  - **Where it is recorded (F1 path (a), zero server change)**: appended as a key-value token in the `run_dispatched` **`anchor.summary`** free text — canonical form **`archmap=<12-hex>`** (e.g. `…覆盤材料核對 archmap=3f2a9c1d0e4b`). The token fits the closed schemas untouched: `anchor` stays `{artifacts, summary}` (no new subkeys — R10), no new top-level payload keys (E5 closed schema), summary stays ≤ 2048 bytes (token ≈ 25 bytes). `anchor.artifacts` is deliberately left alone: it lists produced artifacts; the map is consumed context, and a single canonical location keeps the audit query trivial.
  - **Fail-closed**: map unreadable/missing at dispatch time ⇒ abort the dispatch, return control to the user — mirroring rule 1's constitution fail-closed verbatim in behavior (E6, spec US3-AS3/Edge Case).
  - **Ledger skill**: **unchanged** — the anchor shape is untouched, and per E7 policy/format division the token convention belongs in the hyperdrive rule text; the ledger skill carries no policy.
- **Rationale**: OQ-001 was decided by the user: path (a) — record the map version hash in anchor free text + define an audit query; zero server changes. The closed-schema evidence (E5) proves payload extension (path (b)) would require `contract.py` edits, which the "no runtime change" guardrail forbids. Summary-text placement is proven compatible with every observed writer (E8).
- **Alternatives considered**: new payload key `archmap_hash` (requires contract.py change — guardrail violation, rejected at gate); recording in `anchor.artifacts` (semantically wrong — artifacts are produced outputs; scatters the audit across two fields); full 64-hex sha256 (token bloat, diverges from the established 12-hex practice without any scale need).
- **r010 updates (F3/F5)**: the token regex is **word-boundary anchored** — `\barchmap=[0-9a-f]{12}\b` (jq source `\\b`) + capture/`length == 12` assertion + all-tokens freshness variant (`match(re; "g")`) + a mandatory 9-row test matrix (11-hex, 13-hex, uppercase, glued prefix, double token, trailing punctuation, underscore prefix); and injection adds **content preconditions** (non-empty, four sections, parseable Components table) evaluated on the **same bytes snapshot** used for hashing and injection (TOCTOU guard) — dispatch-injection-contract §1.1/§2.

### R6 — Audit queries for SC-004 (F1 path (a), second half)

- **Decision**: define two canonical queries, shipped in the contract and quoted into the skill rule so future dispatchers can self-audit:
  - **Coverage (SC-004 100%)**:
    ```bash
    jq -r 'select(.type=="run_dispatched") | .event_id' events.jsonl | wc -l
    jq -r 'select(.type=="run_dispatched" and
                   (.payload.anchor.summary | test("archmap=[0-9a-f]{12}")))
           | .event_id' events.jsonl | wc -l
    ```
    Equal counts ⇒ every recorded dispatch carries the token.
  - **Freshness (the hash matches the map as injected)**:
    ```bash
    sha256sum ARCHITECTURE.md | cut -c1-12   # expected value
    jq -r 'select(.type=="run_dispatched") | "\(.run_id) \(.payload.anchor.summary)"' \
      events.jsonl | grep -o 'archmap=[0-9a-f]\{12\}'
    ```
  - **Scope note**: the ledger is append-only and historical lines predate this rule; the audit is **forward-looking** — it applies to dispatches recorded after the rule's landing commit (spec SC-004: "after landing, 100% of …").
- **r010 update (F2)**: whole-file scans were the defect — pre-landing events pollute the population. The queries are replaced by the **landing-boundary** population: `run_dispatched` events with `skill_version` = `speckit-hyperdrive@N`, N ≥ N_land (the numeric suffix returned by the apply that landed rule 1; expected 25, verified at implement); both counts share the same filter; denominator 0 ⇒ "population empty", no pass claim; **no backfill** of historical lines. dispatch-injection-contract §3 is normative.
- **Rationale**: jq/grep are already in use across the repo's verification practice (`.tmp/verify-*` logs); the queries consume the exact field the token lives in; no server tooling needed.
- **Alternatives considered**: a new MCP tool to report injection coverage (runtime change — forbidden); deriving coverage from dispatch prompts alone (prompts are not persisted — events.jsonl is the "唯一权威台账", rule 5).

### R7 — How is the SC-005 audit claim split? (F4)

- **Decision**: the commit-discipline clause (rule 7 extension) states **two audit classes** explicitly:
  - **Add/remove class** (modules/packages added or removed under `src/`): **mechanically auditable via git diff** —
    ```bash
    git log --diff-filter=AR --name-only --format='%H %s' -- 'src/mcp_skills'
    # each listed commit must also touch ARCHITECTURE.md:
    git show --stat <sha> | grep -q ARCHITECTURE.md
    ```
  - **Dependency-direction class** (tree unchanged; imports/dependency direction reversed or responsibility shifted): **not mechanically visible** (spec Edge Case — "the automated check cannot see it") — the **reviewer compares the map's dependency-direction entries against the clause during retrospective review** (git history of import lines + the map's Depends-on column), judging same-commit update compliance by clause.
- **Rationale**: boxer F4 requires the split so SC-005's audit claim is honest about what git can and cannot prove mechanically; spec US2-AS4/Edge Cases already presuppose the two classes.
- **r010 update (F1)**: `--diff-filter=AR` was unsound (rename excludes deletion — a delete-only commit escaped the audit). Replaced by `git log -M --diff-filter=ADR --name-status` over `src/mcp_skills` with the coverage-set filter (module `.py` add/remove; `__init__.py` A/D = package-entry flip; rename qualifies on either side), plus a **mandatory synthetic deletion verification** at landing (delete-a-module-without-map-update must be flagged). commit-discipline-contract §2.1 is normative.
- **Alternatives considered**: a mechanical git hook (explicitly out of scope — spec Scope Boundaries: "No mechanical git hook … enforcement is a workflow clause"); claiming full mechanical auditability (false — the dependency class is invisible to tree-level diffs).

## Open items resolved

All Technical Context fields were verifiable from repo evidence (E1–E12); **no NEEDS CLARIFICATION remains** entering Phase 1. The only decision delegated to the implement stage is content authoring (the map's per-component prose), bounded by the contracts below.