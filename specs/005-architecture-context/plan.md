# Implementation Plan: Living Architecture Context — Architecture Map, Dispatch Injection & Drift Dual Defense

**Branch**: `006-architecture-context` | **Date**: 2027-01-01 | **Spec**: [spec.md](./spec.md)

Filled by `/speckit.plan` (run r007); **reworked r010 (round 2)** absorbing all six triage-log r009 verdicts (F1–F6, all 必修) + the orchestrator's one-proposal ruling — see "Rework r010 absorption" below. Evidence log: [research.md](./research.md) E1–E12. Phase artifacts: [research.md](./research.md) · [data-model.md](./data-model.md) · [contracts/](./contracts/) · [quickstart.md](./quickstart.md).

## Summary

This feature closes three gaps with **zero runtime changes**: (1) a single living architecture map — `ARCHITECTURE.md` at the repo root, plain Markdown, container-level, versioned with the code; (2) a drift dual defense — an automated consistency check (README Project layout ↔ `src/` tree, plus architecture-map coverage ↔ tree) implemented as one pytest module that runs inside the existing `make test` container gate with **no Makefile change**, paired with a commit-discipline clause (structural `src/` changes update the map in the same commit) landing as a hyperdrive rule-7 extension; (3) dispatch injection — a hyperdrive rule-1 extension making every dispatch carry the constitution **and** the architecture map, fail-closed when the map is unreadable **or fails content preconditions** (non-empty, four sections, parseable Components table — all validated on the one bytes snapshot that is also hashed and injected), with the map's version hash recorded as an `archmap=<12-hex>` token in the `run_dispatched` **anchor free text** (OQ-001 path (a) — zero server changes, closed ledger schemas untouched) and **landing-boundary-pinned** jq audit queries defined for SC-004. Skill changes land exclusively through the two-phase skills flow (Principle II) as **one** `speckit-hyperdrive` update proposal carrying both rule texts (r010 ruling: applying one pending proposal invalidates the others for the same skill — README); the repo-root `skills/` mirror syncs by ordinary git commit.

## Technical Context

**Language/Version**: Python ≥3.10 (`pyproject.toml` `requires-python`); host venv 3.14 vs delivery image `python:3.12-slim` (`Makefile:9`) — version-skew runs are iteration noise; only the container `make test` is proof (AGENTS.md gotcha).

**Primary Dependencies**: runtime `mcp==1.30.0`, `pyyaml`, `uvicorn`, `starlette`; test `pytest`, `httpx` (`pyproject.toml:12-23`). **This feature adds none** — the new check uses only stdlib (`pathlib`, `re`, `hashlib`).

**Storage**: N/A for this feature — no storage backend, ledger, or tool-surface change. The only new persisted artifact is the plain-text `ARCHITECTURE.md` in git (Principle III philosophy borrowed: pure text, diffable, git-friendly).

**Testing**: pytest (`tests/unit|integration|e2e`, dual-backend parametrized where storage is involved — not applicable here). Delivery gate: `make test` = `podman build --format docker -t mcp-skills . && podman run --rm --entrypoint python3 mcp-skills -m pytest -q tests` (`Makefile:17-19`, verified E1) — a new `tests/unit/` module joins the gate automatically.

**Target Platform**: Linux + podman (container-first delivery); the check itself is platform-neutral file parsing.

**Project Type**: MCP server (SOP library) — this feature touches documentation, one test module, one Dockerfile COPY line, and workflow skill rules only.

**Performance Goals**: N/A (no runtime path added). The consistency check must stay sub-second (pure text parse of one README block + one map table + tree walk).

**Constraints**:
- **Zero changes** to `src/**` server code paths, tool surface, and storage (spec Assumptions; user guardrail).
- **No changes** to Spec Kit official assets (`.opencode/commands/`, `.specify/` templates/scripts/memory) — FR-012.
- `run_dispatched` payload and `anchor` are **closed schemas** (unknown keys refused — `contract.py:509-532, 298-330`, E5): the map hash rides `anchor.summary` free text only; no new keys anywhere.
- Consistency check **fails closed** on every parse defect — never silently partial (F5, spec Edge Cases).
- **One canonical key spec** for every path consumer (README check, map check, data model, test
  implementation): module = path as spelled (no trailing slash); package = directory containing
  `__init__.py` + exactly one trailing slash (r010 F4; layout-consistency-contract §2).
- SC-004 audit population is **landing-boundary-pinned** (`skill_version` ≥ `speckit-hyperdrive@N_land`, numeric suffix compare — r010 F2; no whole-file scans, no backfill).
- Map is a single document readable in <10 minutes (SC-006, pinned executable caps: ≤300 lines / ≤3000 words / exactly four `##` sections — r010 F6); container-level only, no C4 layering (FR-013).
- Skill writes only via propose → full diff → user consent → apply (Principle II, FR-011).

**Scale/Scope**: 1 new document (21 component entries at ship time — E4), 1 new test module, 2 doc edits (`README.md` layout fix, `AGENTS.md` pointer), 1 Dockerfile COPY entry, **one** live-skill update proposal carrying both the rule-1 and rule-7 text (r010 ruling) + mirror sync commit.

**Unknowns**: none — every Technical Context field was verified against repo evidence (research.md E1–E12); no NEEDS CLARIFICATION carried into Phase 0.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.* — **Pre-design result: PASS (no violations), Phase 0 proceeded.**

| Principle | Assessment |
|---|---|
| I. Container-First Test Gate | The drift check ships as `tests/unit/test_layout_consistency.py` → runs inside `make test`'s container pytest automatically (E1). The compared artifacts must exist **in the image**: `README.md` already ships (`Dockerfile:25`); `ARCHITECTURE.md` gets one added COPY line (D4) — a build-manifest change, not a runtime change. Green delivery requires green check (FR-007). ✓ |
| II. Two-Phase Write Approval | The only library mutations are the `speckit-hyperdrive` rule texts → `propose_skill_change` → full diff → user consent → `apply_skill_change` (D8). Plan artifacts touch nothing in the live store. ✓ |
| III. Append-Only, Atomic, Pure-Text | Map is pure Markdown in git; no storage touched; the injection record rides the existing append-only ledger (new events only, never rewriting history — token is forward-looking). ✓ |
| IV. Responsibility Boundary | No new server capability, no auto-anything; the map is documentation, the check is a test, injection is a workflow rule. ✓ |
| V. Capacity Governance / VI. Dependency-Aware Deletion | N/A — no skill created, deleted, or moved (only text updates to an existing skill). ✓ |
| Security & Validation Constraints | N/A at plan stage; at apply time the skill diff passes the server's normal validation + secret scanning. ✓ |

**Post-design re-check (after Phase 1): PASS** — every design element below stays within the principles; the two items that could have bent them were resolved in-constraint: the Dockerfile COPY (Principle I enabler, build-manifest only) and the anchor token (Principle III/append-only respected — no schema change, no history rewrite).

## Project Structure

### Documentation (this feature)

```text
specs/005-architecture-context/
├── plan.md              # This file (/speckit.plan output)
├── research.md          # Phase 0 — evidence log E1–E12 + decisions R1–R7
├── data-model.md        # Phase 1 — entities, coverage-set algorithm, trace matrix
├── quickstart.md        # Phase 1 — validation scenarios Q1–Q9
├── contracts/           # Phase 1 — normative contracts (4)
│   ├── architecture-map-contract.md      # ARCHITECTURE.md format (FR-001..005, SC-001/006)
│   ├── layout-consistency-contract.md    # check parse rules, pinned set, fail-closed classes (FR-006..008, SC-002/003, F5)
│   ├── dispatch-injection-contract.md    # rule-1 extension: injection, hash, token, audit (FR-010, SC-004, F1)
│   └── commit-discipline-contract.md     # rule-7 extension: clause + two-class audit (FR-009, SC-005, F4)
└── tasks.md             # Phase 2 output (/speckit.tasks — NOT created here)
```

### Source Code (repository root)

```text
ARCHITECTURE.md                          # NEW — living architecture map (FR-001..FR-005, SC-001/006)
Dockerfile                               # EDIT — add ARCHITECTURE.md to the COPY line (build manifest only;
                                         #        enabler for the in-container check, Principle I)
README.md                                # EDIT — Project layout block: add workflow/ subtree (FR-008;
                                         #        resolves the verified pre-existing drift, E3)
AGENTS.md                                # EDIT — discoverability pointer to ARCHITECTURE.md (FR-005)
tests/unit/test_layout_consistency.py    # NEW — Check A (README↔tree) + Check B (map↔tree), fail-closed
skills/speckit-hyperdrive.md             # MIRROR SYNC — rule 1 + rule 7 extension, ordinary git commit
                                         #        AFTER the live two-phase apply (D8)

# Intentionally UNCHANGED (guardrails): src/** (zero server changes), Makefile (pytest picked up
# automatically — E1), pyproject.toml, .specify/**, .opencode/** (official assets — FR-012),
# skills/speckit-hyperdrive-ledger.md (anchor shape untouched — research E7/R5), storage/ledger schemas.
```

**Structure Decision**: single-project layout already in place (`src/mcp_skills/` + `tests/`); this feature adds one root-level artifact, one unit-test module, three small doc edits, and one Dockerfile COPY entry. No new package, no new test tier (the check touches no storage → no dual-backend parametrization; it is a pure repo-file test in the `tests/unit/` tier alongside the 004 doc-surface tests, but **fail-closed instead of skip-with-reason** — E10 divergence justified by the spec's "never passes silently" requirement).

## Design

### D1 — Architecture map: `ARCHITECTURE.md`, root, single container-level document

Single Markdown file at the repo root (research R1): fixed section order `Overview` → `Components` (machine-checkable table) → `Reusable infrastructure` → `Boundary rules` ([contracts/architecture-map-contract.md](./contracts/architecture-map-contract.md)). Root placement follows repo convention (`README.md`/`AGENTS.md` at root) and makes the FR-005 AGENTS.md pointer one-hop; plain Markdown honors Principle III and same-git-history versioning (FR-001). The component table's first cell is the backticked path — the byte-identical key that makes SC-001 a mechanical set-diff. Rejected alternatives: `docs/architecture.md` (no repo `docs/` convention, lower discoverability), README section (conflates contracts, bloats README), multi-file/C4 (FR-013).

### D2 — Coverage set pinned (F3 closure; canonical key — r010 F4)

The pinned enumeration (research R2; [data-model.md](./data-model.md) §1.4; [contracts/layout-consistency-contract.md](./contracts/layout-consistency-contract.md) §2): **all `.py` modules at any depth under `src/mcp_skills/` except `__init__.py` markers, plus every directory containing `__init__.py`** (a package is a directory *with* `__init__.py` — not "any directory"; the F4 contradiction is removed here and in the contract, E4's granularity is authoritative); `__pycache__`/`*.pyc`/fixtures excluded. Every consumer emits one **canonical key form**: module = path as spelled (no trailing slash), package = directory path + exactly one trailing slash; kind is decided by the tree, never by a token's spelling (single normalization spec — layout contract §2; implemented once in the test module). Ship-time cardinality **21** (E4 — unchanged: `store/` and `workflow/` both contain `__init__.py`). `tests/`, root files, `templates/`, `skills/`, `specs/` are **out of the set** — infrastructure, not source components; map prose may mention them, entries may not. This is the FR-002/SC-001 acceptance baseline: map entry paths ≡ coverage set ≡ README src-lines, in both directions.

### D3 — Layout parsing + fail-closed classes (F5 closure)

Parse the `## Project layout` heading + first ```` ```text ```` fenced block; indentation-stack normalization strips tree glyphs and trailing comments and emits each line's **canonical key** (D2 spec — package-shaped tokens → `dir/`, module tokens → as spelled; kind decided by the tree); only `src/mcp_skills/` subtree lines are compared (spec Assumption). Five red classes, each naming its reason — artifact missing / section missing / block missing-unparseable / unnormalizable line (names line no + content) / set mismatch (names every entry) ([contracts/layout-consistency-contract.md](./contracts/layout-consistency-contract.md) §6). No silent partial comparison anywhere (F5).

### D4 — Check placement: one pytest module in the existing container gate + one Dockerfile line

`tests/unit/test_layout_consistency.py` runs Check A (README block ↔ tree, FR-006/SC-002/SC-003) and Check B (map components ↔ tree + non-empty responsibility/boundary cells, FR-002/SC-001). `make test` picks it up with **no Makefile change** (E1). `Dockerfile` line 25 becomes `COPY pyproject.toml README.md ARCHITECTURE.md ./` — the map must exist in the image or the check reds fail-closed (Principle I; precedent: README is already shipped for doc-surface tests, E2/E10). This is a build-manifest edit; no server behavior changes.

### D5 — FR-008 ship-green: README gains the `workflow/` subtree

The verified drift (E3): `workflow/` (contract, fold, gate, ledger, paths, service + package line) is in the tree but absent from the README block. The README edit is part of this feature — the check is green from its first run, nothing grandfathered (FR-008/SC-003). `store/` children already match the tree exactly (E3) — no other README layout edits needed.

### D6 — Dispatch injection (FR-010): rule-1 extension, full map on every dispatch, fail-closed (+ r010 F5 content preconditions)

Extend hyperdrive **rule 1**: every dispatch's materials = constitution (unchanged gradation) **+ full `ARCHITECTURE.md` text, every task type** (no gradation — SC-006 bounds the document, so "100% of dispatches" is one unambiguous rule; research R5). Map unreadable at dispatch time ⇒ **abort, return control to the user** — behavioral mirror of rule 1's constitution fail-closed ("讀不到即中止並交還用戶"; US3-AS3). **Readable ≠ injectable (r010 F5)**: before injection the orchestrator reads `ARCHITECTURE.md` **once into a single bytes snapshot** and validates content preconditions against that snapshot — non-empty, all four required sections present, Components table parseable (map contract §2/§3); **any failure takes the same fail-closed branch**, with the failure message naming the failed precondition. The hash is computed over the **same snapshot** that is injected — no re-read between validation, hashing, and injection (TOCTOU guard; a later on-disk change is picked up by the next dispatch's fresh read). Landing: live `speckit-hyperdrive` via two-phase propose→consent→apply (D8); no ledger-skill change (anchor shape untouched; the ledger skill carries format only, E7).

### D7 — F1/OQ-001 path (a): `archmap=<12-hex>` token in anchor free text + landing-boundary audit queries (+ r010 F2/F3 fixes)

- **Hash**: `sha256(ARCHITECTURE.md snapshot bytes)[:12]` at dispatch time — mirrors the `constitution_hash` 12-hex convention verbatim (E6 rule-1 text, E8 live practice). The snapshot is the same validated bytes read/injected per D6 (TOCTOU guard).
- **Token**: `archmap=<12-hex>` appended to `run_dispatched.payload.anchor.summary` (free text) — canonical grammar **word-boundary anchored** (r010 F3): detection regex `\barchmap=[0-9a-f]{12}\b` (jq source `\\b`) + capture with `length == 12` assertion; freshness uses the all-tokens variant (`match(re; "g")`) so double-token writer defects stay visible; lowercase-only; writer places exactly one token, last element, nothing after it; a mandatory 9-row test matrix (11-hex / 13-hex / uppercase / glued prefix / double token / trailing punctuation / underscore prefix) must pass against the shipped jq expressions at implement ([contracts/dispatch-injection-contract.md](./contracts/dispatch-injection-contract.md) §2). Closed schemas untouched: no new top-level keys (refused by `contract.py:526-532`), no new anchor subkeys (R10 strict shape), summary ≈25 bytes of the 2048-byte `META_MAX_BYTES` budget (E5). **Zero server changes** — `contract.py` and everything else in `src/` stays untouched; the token is a writer convention, which is exactly why path (a) was chosen (OQ-001 resolution).
- **Why summary, not artifacts**: artifacts lists produced outputs; the map is consumed context; one canonical location keeps the audit query trivial (research R5).
- **Audit (SC-004) — landing-boundary population (r010 F2)**: whole-file scans mix pre-landing history (no token) into the population, making "100% after landing" unverifiable. The population is pinned by `skill_version` — a **required** `run_dispatched` field (E5 closed schema) recording the orchestrating workflow's version (live practice `speckit-hyperdrive@N`, E8): population = events with `skill_version` = `speckit-hyperdrive@N`, **N ≥ N_land**, N_land = the version suffix returned by the apply that landed rule 1 (expected 25; implement verifies the actual). Coverage (token-carrying ≡ total) and freshness (token == `sha256sum ARCHITECTURE.md | cut -c1-12`) queries share the same filter; denominator 0 ⇒ "population empty", no pass claim; **no backfill** of historical lines. Shipped in [contracts/dispatch-injection-contract.md](./contracts/dispatch-injection-contract.md) §3 and quoted into the skill rule text (mechanism) + quickstart Q6 (numbers).

### D8 — SC-005 commit discipline (FR-009) + F4 split audit (+ r010 F1 fix)

Extend hyperdrive **rule 7** with a content precondition on step ④: any commit changing `src/` structure (add/remove module/package at coverage granularity, or dependency-direction reversal) updates `ARCHITECTURE.md` in the same commit. The audit claim is **split** per F4 ([contracts/commit-discipline-contract.md](./contracts/commit-discipline-contract.md) §2):
- **Add/remove class — mechanically auditable**: `git log -M --diff-filter=ADR --name-status` over `src/mcp_skills`, filtered to coverage-set entries (module `.py` add/remove; `__init__.py` A/D = package-entry flip; rename qualifies on either side) + `git show --stat <sha> | grep ARCHITECTURE.md`. **`--diff-filter=AR` alone was the r009 finding** — rename excludes deletion, so a delete-only commit escaped the audit; `ADR` + `--name-status` closes it. A **synthetic deletion verification is mandatory at landing**: on a scratch branch, delete a module without a map update and the query must flag it (contract §2.1; quickstart Q8).
- **Dependency-direction class — reviewer judgment**: tree-invariant changes are invisible to mechanical diffs (spec Edge Case); the reviewer compares the map's dependency/boundary entries against the clause during retrospective review, and violations route through the normal gate/triage flow.
No mechanical git hook (explicitly out of scope). **Landing granularity (r010 orchestrator ruling — gate-decided)**: the rule-1 + rule-7 edits land as **one** `speckit-hyperdrive` update proposal. README (two-phase flow): "Applying one pending proposal for a skill invalidates the others for that skill" — two parallel proposals against the same skill would invalidate each other, so the mechanism permits exactly one proposal carrying both rule texts. (Former open discretionary item — now closed.)

### D9 — Skill governance path (FR-011, Principle II, hyperdrive rule 13)

All live-skill writes: `propose_skill_change` → show full diff → explicit user consent → `apply_skill_change`; direct live-store edits forbidden. This feature's writes are **one proposal** carrying both rule texts (D8 ruling). After apply, sync the repo-root `skills/speckit-hyperdrive.md` mirror by ordinary git commit (AGENTS.md gotcha: the mirror is repo content; the live store is MCP-managed). This plan's artifacts themselves touch neither. Post-apply regression per rule 13: `make test` green. The implement stage also records the **apply-returned version** as N_land for the D7 audit boundary (expected 25).

### FR/SC → design trace

| Requirement | Design element |
|---|---|
| FR-001 same-repo versioning | D1 (root artifact, git history) |
| FR-002 per-component responsibility | D1 table + D2 set + Check B |
| FR-003 boundary rules | D1 sections 3–4 (owns/does-not-own/depends-on per row) |
| FR-004 infrastructure inventory | D1 section 3 (capability → pointer, ≥ the spec-named capabilities) |
| FR-005 discoverability | `AGENTS.md` pointer edit (D1; E11 — not an official asset) |
| FR-006/FR-007 check + container gate | D3 parse + D4 pytest-in-gate + Dockerfile COPY |
| FR-008 ship-green | D5 README workflow/ fix |
| FR-009 same-commit clause | D8 rule-7 extension |
| FR-010 injection + fail-closed | D6 rule-1 extension + content preconditions on the bytes snapshot (r010 F5) |
| FR-011 two-phase skill writes | D9 governance path |
| FR-012/FR-013 no official assets / no platform-C4 | Scope guardrails — Project Structure "unchanged" list; D1 single-doc |
| SC-001 coverage 100% | D2 set equality, Check B (mechanical) |
| SC-002 drift caught + named | D3 failure classes name entries (Q3/Q5 validation) |
| SC-003 zero drift at delivery | D5 + green first run |
| SC-004 context delivery auditable | D7 anchored token + landing-boundary jq queries (Q6) |
| SC-005 same-commit discipline | D8 ADR+name-status two-class audit + synthetic deletion verification (Q8) |
| SC-006 lightweight | D1 size discipline + pinned executable caps / Q9 validation closure (map contract §3 rule 5) + reviewer pushback |

### Gate findings absorption (r004 boxer + user rulings)

| Finding | Closure in this plan |
|---|---|
| **F1** (MEDIUM, OQ-001) | Path (a) implemented: D7 — hash in anchor free text, key-value convention `archmap=<12-hex>` compatible with the ledger anchor schema (shape untouched), jq/grep audit queries defined; zero server changes verified against the closed-schema code (E5) |
| **F2** (LOW) | Already closed at spec gate; noted here: setup script's `BRANCH` field is env-derived (`SPECIFY_FEATURE`, E12) — the git branch `006-architecture-context` is authoritative |
| **F3** (LOW) | Pinned: D2 — coverage set fixed (src/ modules+packages, exclusions, out-of-set items) → FR-002/SC-001 baseline |
| **F4** (LOW) | Split: D8 — add/remove class mechanically auditable via git diff; dependency-direction class judged by reviewer against the clause at retrospective |
| **F5** (LOW) | D3 — unparseable README layout block is a named fail-closed red (classes F-2/F-3), never a silent partial comparison |

### Rework r010 absorption (triage-log r009 verdicts — all six 必修)

Distinct finding set from the r004 boxer table above (the F-numbers are reused; the two tables are
independent ledgers). Each row: triage fingerprint → where the fix landed → what changed.

| Triage fingerprint (r009) | Fix location(s) | Change |
|---|---|---|
| `commit-discipline-contract.md#SC-005-audit/add-remove-audit-miss-deletes` | contract §2.1; plan D8; quickstart Q8; research R7 note | `--diff-filter=AR` → `git log -M --diff-filter=ADR --name-status` + coverage-set filter (`R` alone hides deletions — `D` was missing entirely); **synthetic deletion verification mandatory at landing** (delete module w/o map update must be flagged; positive control with map update) |
| `dispatch-injection-contract.md#SC-004-audit-queries/no-landing-boundary-filter` | contract §3; plan D7; data-model §1.5/§1.6; quickstart Q6; research R6 note | Landing boundary pinned: population = `run_dispatched` with `skill_version` = `speckit-hyperdrive@N`, N ≥ N_land (numeric suffix; N_land = apply-returned version, expected 25, verified at implement); **both counts share the filter**; denominator 0 ⇒ "population empty" (no pass); **backfill explicitly forbidden**; whole-file scans rejected as the F2 defect |
| `dispatch-injection-contract.md#token-regex/unanchored-regex-hex-length` | contract §2; plan D7; data-model §1.6; quickstart Q6 | Word-boundary anchored detection `\barchmap=[0-9a-f]{12}\b` (jq `\\b`) + capture/`length == 12` assertion + all-tokens freshness variant (`match(re;"g")` — double tokens stay visible) + writer placement (one token, last element, nothing after) + **mandatory 9-row test matrix**: 11-hex / 13-hex / uppercase hex / glued prefix / double token / trailing punctuation / underscore prefix |
| `layout-consistency-contract.md#coverage-and-normalization/canonical-key-contradiction` | layout contract §2/§3/§4/§5; map contract §3 rule 1; data-model §1.2/§1.3/§1.4; plan D2/D3 | **One canonical key spec** (single source of truth — layout contract §2): package = directory **containing `__init__.py`** → key `dir/` (exactly one trailing slash); module = path as spelled, no slash; kind decided by the tree, never by token spelling; "every directory" and "strip trailing `/`" wordings removed; all four consumers (Check A, Check B, data model, one test-module implementation) share the spec; ship cardinality stays 21 (E4) |
| `dispatch-injection-contract.md#injection-preconditions/degenerate-content-not-fail-closed` | contract §1.1; plan D6; data-model §1.5; quickstart Q7 | Content preconditions on **one bytes snapshot** (single read): non-empty + four required sections present + Components table parseable; any failure → same fail-closed branch, message names the failed precondition; hash + injection consume the same snapshot (no re-read — TOCTOU guard) |
| `quickstart.md#SC-006-validation/sc006-validation-missing` | quickstart Q9; map contract §3 rule 5; data-model §1.1; plan trace SC-006 | Executable proxy caps: **≤300 lines, ≤3000 words**, single `ARCHITECTURE*.md` at root, `##` headings exactly the four required sections in order (any other `##` = C4-style layering → fail); caps rationale pinned (ship estimate ≈80–100 lines / ≈1500–1800 words; 10 min @ ~200 wpm ≈ 2000 words ⇒ 3000 ≈ 1.5× read budget); Done-when re-runs after any map edit |

**Also absorbed — orchestrator ruling (gate-decided)**: the rule-1 + rule-7 edits land as **one**
`speckit-hyperdrive` update proposal; basis: README "Applying one pending proposal for a skill
invalidates the others for that skill" — two parallel proposals on the same skill would invalidate
each other, so the mechanism permits exactly one. Written into plan D8/D9, dispatch contract §4,
commit-discipline contract §4; former open item 1 closed.

### Data flows

```text
drift defense (every make test):
  src/mcp_skills/ tree ──enumerate(D2, canonical keys)──▶ tree_set
  README layout block ──parse+normalize(D3)──▶ src_lines   src_lines ≡ tree_set   (Check A)
  ARCHITECTURE.md table ──parse+normalize──▶ map_set       map_set   ≡ tree_set   (Check B)
  any defect ──▶ red, names reason/entries (fail-closed)

injection + audit (every dispatch, post-landing):
  read ARCHITECTURE.md ONCE ──▶ bytes snapshot
        ├── unreadable? ──────────────────────────▶ abort, return to user (fail-closed)
        ├── content preconditions fail (empty / section missing / table unparseable, D6)
        │                                          ▶ abort, return to user, name precondition
        └── OK ──▶ inject snapshot text + sha256(snapshot)[:12]  (same bytes — TOCTOU guard)
  run_dispatched.payload.anchor.summary += "archmap=<12-hex>"   (closed schemas untouched)
  events.jsonl ──jq──▶ boundary population: skill_version = speckit-hyperdrive@N, N ≥ N_land
                       coverage: token-carrying ≡ total  (SC-004; denominator 0 ⇒ no claim)
                       freshness: each token ≡ current sha256 prefix  (no backfill, ever)
```

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

No violations — the pre-design and post-design Constitution Checks both pass with no justified exceptions needed. (The two borderline items were designed in-constraint rather than waived: Dockerfile COPY is a Principle-I build-manifest enabler, not a runtime change; the anchor token respects the closed ledger schema and append-only history.)

## Open items for the gate (non-blocking)

1. **Map prose authoring** lands at implement (task-level), bounded by the map contract; the plan
   pins format, coverage, and validation, not the per-component sentences.
2. ~~Skill-proposal granularity~~ — **CLOSED by orchestrator ruling (r010 gate)**: one proposal
   carries both the rule-1 and rule-7 edits (README: applying one pending proposal invalidates the
   others for that skill — mechanism permits exactly one). Written into D8/D9 and both contracts
   §4; the implement stage additionally records the apply-returned version as N_land (D7/D9).