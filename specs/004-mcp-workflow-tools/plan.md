# Implementation Plan: MCP Workflow Tools (P3-06 — Dispatch / Gate / Metrics as MCP Tools)

**Branch**: `004-mcp-workflow-tools` | **Date**: 2026-12-31 | **Spec**: [spec.md](./spec.md)

**Note**: This file is the filled `/speckit.plan` output for feature 004. It responds to the three carry-to-plan findings from the specify gate (**N1** SC-002 equivalence domain, **N2** corrupt-line vs fold-dependent-check adjudication, **N3** gate-json severity enum) — dispositions in §Carry-to-plan findings; the normative statements they pin live in `data-model.md` §5/§6 and `contracts/`. Source citations refer to the working tree at plan time (branch `master`, HEAD `e8a39c0`); symbol names are the stable anchors. **Rework round 2 (run r013; triage-log r012, boxer-check-plan-r1)**: dispositions for T14–T22 landed in this file (D-16 guard matrix, D-04 pre-lock ordering, D-09/D-11 boundary pins, §N2 honest caveat, Project Structure tests/ entry, §Observations follow-ups 3/8/9) and across `data-model.md` / `contracts/` / `quickstart.md` / `research.md`; the sole spec delta = the single-line SC-005 audit-trail note (T14-authorized).

## Summary

Wrap the three `speckit-hyperdrive` workflow primitives — dispatch-lifecycle ledger discipline, fail-closed gate-json adjudication, and metrics fold/backfill — as server-side capabilities of the existing mcp-skills MCP server, so the mechanics get one canonical enforced implementation while policy (when to record, how to route, who decides) stays in the skill layer. Technical approach: a new `src/mcp_skills/workflow/` package (pure contract validation, path containment, flock-serialized append with temp+rename, pure fold/aggregation, pure gate parser) exposed as three additive tools (`workflow_record_event`, `workflow_parse_gate`, `workflow_query_metrics`) wired through the existing `_register_tool` envelope machinery; a new `MCP_SKILLS_WORKFLOW_ROOT` containment knob; zero changes to existing tools/resources/behaviors (FR-022/SC-005). The ledger stays append-only pure text in feature directories (A3); the skills store is never read or written by the new surface (FR-024). Delivery verdict: `make test` all-green in the container (Principle I / FR-026), with new unit/integration/e2e coverage dual-backend parametrized and real-transport e2e over `/mcp` + `/sse` + stdio.

## Technical Context

**Language/Version**: Python ≥3.10 (container base `python:3.12-slim` via `BASE_IMAGE`; host/dev on 3.14 — version-skew noise only matters inside the container, per AGENTS.md)

**Primary Dependencies**: `mcp==1.30.0` (FastMCP — tool registration via `_register_tool`/param_spec), stdlib only for the new code (`fcntl` flock, `tempfile`/`os.replace`, `json`, `re`, `datetime`, `pathlib`) — no new third-party dependency

**Storage**: feature-directory JSONL ledgers under the workflow root (`events.jsonl` + `.workflow-events.lock` per feature); NO skills-store involvement (FR-024 — identical under `local` and `sqlite` configs by construction, since the workflow package never imports `store/`)

**Testing**: pytest layered unit / integration / e2e; dual-backend parametrization via the existing `tests/conftest.py::backend` fixture (new `workflow` fixture reuses it — parity proof per FR-024); e2e = real uvicorn over real ports + real MCP SDK client on `/mcp` and `/sse` (`tests/_e2eutil.py` harness extended, never replaced) + stdio subprocess (`test_stdio.py` pattern); container gate `make test` = podman build + in-container pytest (Principle I)

**Target Platform**: Linux containers (podman/OCI), non-root; workflow root is an operator-configured directory tree (typically the repo root containing `specs/<NNN-name>/`)

**Project Type**: MCP server library/service (stdio + SSE + Streamable HTTP from one codebase) — additive tool family

**Performance Goals**: none new. Documented limits: registration critical section is O(ledger size) per append (full-file read + temp+rename) — milliseconds at workflow scale (10²–10³ events); blocking flock on the event loop accepted at this scale (research R3)

**Constraints**: Constitution v1.1.0 non-negotiable — Principle I (container gate; real-transport e2e, never mocked); Principle III discipline extended to the workflow domain (append-only, atomic temp+rename, pure text — A15); Principle IV (server = mechanism/scribe, never policy: the gate parser never routes, nothing auto-repairs, no auto-anything); Security & Validation Constraints (path containment FR-009, metadata bounds FR-012, concurrency model consistent with the existing flock/atomic-write discipline). Backward compatibility hard constraint (FR-022/SC-005): existing wire surface untouched.

**Scale/Scope**: 3 new tools + 1 new env knob + 1 new package; ledger scale bounded by workflow practice (one feature = 10¹–10³ events); field sizes bounded by META_MAX_BYTES = 2 KB per free-text field (FR-012); gate report input bounded at 256 KB (FR-013).

## Constitution Check

*GATE: evaluated before Phase 0 research and re-checked after Phase 1 design — result recorded per principle.*

| Principle / section | Alignment declaration | Verdict |
|---|---|---|
| **I. Container-First Test Gate** | Every FR ships tests in the existing layered structure executed by `make test` inside the container (FR-026/SC-006 encode this); e2e starts real uvicorn over real ports and drives `/mcp` + `/sse` with the real SDK client — transport never mocked — plus a stdio-subprocess e2e for the third transport (FR-023); no host-side-only evidence anywhere; quickstart.md names `make test` as the sole verdict. | PASS |
| **II. Two-Phase Write Approval** | The feature writes NOTHING to the skills library: no `skills/` file is touched, no propose/apply surface changes, no live-library write ships in this feature (A11(d) — skill-text updates pointing hyperdrive/ledger/boxer at the new tools are a separate follow-up through the two-phase flow with user consent). The ledger tools write feature-directory workflow data, which Principle II does not govern (it governs the skills library); even so, every ledger write is a validated, refused-on-violation, append-only operation — no silent mutation. The trigger-enum temptation is explicitly refused (FR-002 note: inventing one would be a contract change requiring Principle II flow — out of scope, tracked as follow-up). | PASS |
| **III. Append-Only, Atomic, Pure-Text Storage** | `events.jsonl` stays append-only pure text (JSONL, git-friendly, human-auditable): every supplementation is a NEW appended event; historical lines are never modified/rewritten/deleted by any capability path (FR-008); appends are atomic via temp-file + `os.replace` with the temp file created in the same directory as the target ledger (A15 — same filesystem, inside the canonical root); readers see old-or-new, never partial. No hand-maintained index is introduced (id derivation scans the authoritative ledger; the metrics fold is computed on read). The lock file is an operational artifact, not stored state. | PASS |
| **IV. Responsibility Boundary** | The server is the disciplined scribe, never an editor of history and never a policy actor: the gate parser returns a classification and NEVER routes/advances/halts/records (FR-015; residual semantic verdict-vs-body checks stay with the orchestrator, A7); corrupt-line repair is a manual/orchestrator decision (A12 — the server names the line and refuses fold-dependent work, it never auto-repairs); no capability auto-archives, auto-updates, or auto-migrates (`ledger_migrated` is registered BY the orchestrator, not synthesized by the server — A11(c)); divergences are surfaced as warnings, never silently reconciled (FR-004). | PASS |
| **V. Capacity Governance** | No new cap and no cap relaxation: the skills-store caps/eviction machinery is untouched. The workflow ledger has no GC by design (authoritative per-feature record; deletion only with the feature directory itself — operator/orchestrator action, not server action); disk exposure is bounded per record by the FR-012 2 KB field bound and per input by the FR-013 256 KB report bound, closing the disk-exhaustion vector the spec names (US1 edge case). | PASS |
| **VI. Dependency-Aware Deletion** | Not applicable — the feature deletes no skill and touches no `depends_on` machinery. (The workflow-domain "dependency gate" of FR-006 is a run-registry discipline, not a skills-store deletion guard; no interaction.) | PASS |
| **Security & Validation Constraints** | Path containment: every ledger path resolves against the canonicalized (symlink-resolved) workflow root before any filesystem operation — traversal, absolute escape, and symlink escape all refuse with typed errors and create/modify nothing (FR-009/US1-AS9), mirroring the `_safe_child` discipline. Metadata bounds: META_MAX_BYTES = 2 KB reused verbatim on every free-text field (FR-012, zero-invention). Concurrency: per-ledger blocking flock + atomic rename — consistent with the constitution's stated local-backend model; the sqlite backend's single-writer model is irrelevant to workflow files (FR-024) and no new lock ordering interacts with skills-store locks (the two domains share no locks). Identity/paths: no new slug-like identifiers; run_id/event_id formats are contract-pinned and validated. | PASS |
| **Development Workflow & Quality Gates** | Container gate remains the only delivery verdict (FR-026). Index order, storage roots, transports, auth, and backend selection semantics all unchanged. Operator documentation updated as part of delivery (FR-025: README tool table + env table + the two governance notes — uncontrolled-default-root recommendation and shared-token integrity exposure; `docs/design.md` §8 env table kept consistent). Spec Kit process followed: plan artifacts generated by this command; no upstream Spec Kit assets modified. | PASS |

**Gate result: no violations → Complexity Tracking is empty (see below).** Post-design re-check after Phase 1 artifacts (research.md R1–R13, data-model.md, contracts/, quickstart.md): same result — the design introduces no principle deviation. The two honestly-disclosed residuals (O(filesize) append cost at workflow scale; blocking-flock-on-event-loop) are within-principle engineering limits documented in research R3 and contracts §ledger §9, not violations.

## Project Structure

### Documentation (this feature)

```text
specs/004-mcp-workflow-tools/
├── plan.md              # This file (/speckit.plan output)
├── research.md          # Phase 0 output — R1..R13 decisions, alternatives
├── data-model.md        # Phase 1 output — entities, state machine, equivalence domain (N1), corrupt-line model (N2)
├── quickstart.md        # Phase 1 output — runnable validation guide (container gate first)
├── contracts/           # Phase 1 output — machine-matchable contracts
│   ├── ledger-contract.md              # registration semantics: params, enums, payloads, ids, idempotency, enforcement, serialization, replay
│   ├── gate-verdict-contract.md        # parser: bounds, structural rule set, reason codes, severity enum (N3), result shape
│   └── workflow-surface-contracts.md   # tool surface, metrics query contract, error catalog, env knob, doc duties
├── spec.md              # (input; gated — received EXACTLY ONE sanctioned delta: the SC-005 audit-trail note, triage r012/T14; SC-002-note precedent; no other spec edit)
├── checklists/          # (input; specify-stage checklist)
├── events.jsonl         # (orchestrator ledger — NOT touched by this phase)
├── open-questions.jsonl # (orchestrator ledger — NOT touched)
├── hyperdrive-state.md  # (orchestrator ledger — NOT touched)
├── triage-log.md        # (orchestrator ledger — NOT touched)
└── tasks.md             # Phase 2 output (/speckit.tasks — NOT created by /speckit.plan)
```

### Source Code (repository root)

```text
src/mcp_skills/
├── config.py            # +1 field: workflow_root (MCP_SKILLS_WORKFLOW_ROOT, default cwd at load)
├── server.py            # build_server(): construct WorkflowService + register 3 tools via _register_tool
│                        #   (additive; _wrap/_ok/_fail envelope machinery reused unchanged)
├── service.py           # UNCHANGED (skills-domain orchestration untouched)
├── web.py               # UNCHANGED (transports/auth untouched)
├── store/               # UNCHANGED (workflow package never imports it — FR-024)
└── workflow/            # NEW package
    ├── __init__.py      # exports WorkflowService
    ├── contract.py      # pure: enums, per-type payload validation, id format/allocation math,
    │                    #   size bounds, warning tokens, attempt-cap constant
    ├── paths.py         # pure: root canonicalization + containment resolution (FR-009)
    ├── ledger.py        # LedgerIO: flock boundary, line read, corrupt scan, temp+rename append
    ├── fold.py          # pure: fold replay + aggregation over parsed lines (FR-016..020)
    ├── gate.py          # pure: gate-json parser (FR-013..015)
    └── service.py       # WorkflowService: 3 tool methods, error mapping, envelope shaping

tests/
├── conftest.py          # ADDITIVE: `workflow` fixture (dual-backend, reuses `backend` env)
├── unit/
│   ├── test_tool_boundary_errors.py # MODIFY — T14 sanctioned: ADDITIVE guard-matrix extension ONLY (D-16): three new tool entries + WorkflowService stub extension; existing six entries/assertions byte-verbatim
│   ├── test_workflow_contract.py   # NEW
│   ├── test_workflow_paths.py      # NEW
│   ├── test_gate_parser.py         # NEW (SC-001 corpus)
│   └── test_workflow_fold.py       # NEW
├── integration/
│   ├── test_workflow_ledger_lifecycle.py  # NEW (US1 AS1–10)
│   ├── test_workflow_concurrency.py       # NEW (US1-AS8 races)
│   ├── test_workflow_corrupt_lines.py     # NEW (N2 matrix)
│   ├── test_workflow_metrics.py           # NEW (SC-004/SC-008)
│   └── test_workflow_sc007.py             # NEW (server-only lifecycle)
└── e2e/
    ├── test_workflow_tools.py  # NEW (real uvicorn; /mcp + /sse; real SDK client)
    └── test_workflow_stdio.py  # NEW (stdio subprocess; third transport)

README.md                # FR-025: tool table + env table + governance notes
docs/design.md           # FR-025: §8 env table row (keep surfaces consistent)
Makefile, Dockerfile, pyproject.toml   # UNCHANGED (make test gate already runs pytest tests/)
```

**Structure Decision**: single-project layout unchanged; the feature lands in ONE new package (`workflow/`) plus three additive wiring points (`config.py` field, `server.py` registration, docs). No new packages elsewhere, no storage-layout redesign, no changes to `store/` or the skills-domain `service.py`. The pure-function core (contract/paths/fold/gate) is unit-testable without any service or filesystem; the IO seam (ledger.py) is the only stateful unit and carries the serialization boundary.

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

None — Constitution Check passes on all principles with no deviations; this table is intentionally empty.

---

## Tool surface & naming ledger (A5 resolution — implement/tasks reference verbatim)

| # | Thing | **Canonical name** | Precedent / rationale |
|---|---|---|---|
| 1 | Registration tool | `workflow_record_event` | `workflow_` family prefix (A5 candidate direction); groups the 3 tools adjacently in alphabetized client listings; verb-object tail matches the existing surface's readability style |
| 2 | Gate parser tool | `workflow_parse_gate` | same family; pure read |
| 3 | Metrics tool | `workflow_query_metrics` | same family; read |
| 4 | Env knob | `MCP_SKILLS_WORKFLOW_ROOT` | parallels `MCP_SKILLS_HOME`/`MCP_SKILLS_DATA` path knobs; default = server-process cwd at config load (A4) |
| 5 | Lock file | `.workflow-events.lock` (inside feature directory) | dotfile operational artifact; per-ledger granularity; A15 same-directory rule for temps applies |
| 6 | Ledger file name | `events.jsonl` (inside feature directory) | pinned by the ledger skill contract v3 — zero invention |
| 7 | Attempt cap constant | `MAX_ATTEMPTS_PER_TASK = 3` (in `workflow/contract.py`) | A10: constant, not a knob (retry policy is a fixed skill contract; a knob invites drift) |
| 8 | Report input bound | `GATE_REPORT_MAX_BYTES = 256 * 1024` | FR-013 delegates the exact limit to plan; 5× the 50 KB body-reject gate ([ASSUMPTION P3]) |
| 9 | Fragment truncation | `GATE_FRAGMENT_MAX_BYTES = 512` + marker `…[gate-json fragment truncated]` | FR-013 delegates; keeps reasons under META_MAX_BYTES ([ASSUMPTION P4]) |
| 10 | Error-code family | `WORKFLOW_*` (8 codes — catalog in contracts/workflow-surface-contracts.md §3) | distinct family ⇒ machine-routed triage; `INTERNAL_ERROR` reused for blanket containment |
| 11 | Warning tokens | `WORKFLOW_LEDGER_CORRUPT:`, `WORKFLOW_DUPLICATE_DIVERGENT:`, `GATE_UNKNOWN_FIELD:` (stable string prefixes in `warnings: list[str]`) | machine-matchable warnings on success envelopes (FR-020/A12; FR-004 divergence; A6 tolerance) |
| 12 | Timestamp format | UTC `%Y-%m-%dT%H:%M:%SZ` | matches the ledger contract's own examples (`"at":"2026-12-24T10:00:00Z"`) |

## Design decisions

### D-01 — Three-tool additive surface (FR-021/FR-022/FR-023)
Three tools registered through the existing `_register_tool` + param_spec machinery; single-JSON envelope contract unchanged (`_ok`/`_fail`/`_wrap` reused verbatim ⇒ FR-021 free, including the blanket INTERNAL_ERROR containment). No new resources, no `changed_uris`/resource notifications (workflow writes touch no MCP resource). All three transports serve them from the one codebase; auth semantics untouched. Existing tools/resources/behaviors: zero delta (SC-005 — the pre-feature e2e suites assert the old surface and stay unmodified; the sole sanctioned test-side exception is the approved additive guard-matrix extension — D-16/T14).

### D-02 — One registration tool with typed payload dict (not per-type tools)
`workflow_record_event(feature, run_id, stage, type, payload)` — one envelope-handling/validation/idempotency/serialization pipeline for all seven types (research R1). Payload is strict: required keys, types, enums, unknown keys REFUSED with the key named (R10/[ASSUMPTION P7]); free-text bounded at META_MAX_BYTES (FR-012). `trigger` validated as required non-empty string with NO value enum (FR-002 note — the server must not invent a contract enum; introducing one is a Principle II contract change, out of scope per A11(d), tracked as follow-up).

### D-03 — `workflow/` package; `WorkflowService` beside `SkillsService`; zero store coupling (FR-024)
Research R8. Structural parity guarantee: the package never imports `store/`, so `local` vs `sqlite` config cannot affect behavior; the dual-backend test parametrization PROVES it (conftest `workflow` fixture reuses the `backend` fixture's env). Wiring: `build_server()` constructs `WorkflowService(config.workflow_root)` alongside the existing service.

### D-04 — Per-ledger flock + temp+rename append = one serialization boundary (FR-003/FR-004/FR-008, A15)
Research R3. A PRE-LOCK pure sequence runs first and creates NOTHING: containment resolution (FR-009), then — for non-`run_dispatched` types — an existence `stat` of the ledger; absent ⇒ `WORKFLOW_NOT_FOUND` with zero creation (no feature directory, no lock file — T17; TOCTOU-safe per ledger-contract §7 step 0). The whole registration — read → corrupt scan → idempotency lookup → all enforcement checks → id derivation → temp+`os.replace` append — then runs inside ONE blocking `flock` on `.workflow-events.lock`. This is the single serialization boundary FR-004 demands (concurrent same-key registrations ⇒ exactly one appended line, US1-AS8) and the point where FR-003 id derivation is exact (derived from the authoritative ledger at append time; restart-safe). Readers need no lock (rename atomicity ⇒ old-or-new, FR-008). flock per open-file-description serializes cross-process AND same-process threads. Own minimal flock helper (workflow package independence; ~10 lines duplicating `store/lock.py` semantics is the honest price of FR-024 decoupling). O(filesize) append cost accepted at workflow scale (documented limit).

### D-05 — Workflow root: `MCP_SKILLS_WORKFLOW_ROOT`, canonicalized once, containment enforced (FR-009, A4)
Research R2. Default = `Path.cwd()` at `load_config()` time (frozen in `Config` — a mid-life cwd change can never move the containment boundary). Containment: caller `feature` path → `realpath` (non-strict: resolves symlinked existing prefixes) → `is_relative_to(canonical_root)`; failure ⇒ `WORKFLOW_ROOT_ESCAPE`, nothing created/modified. Symlink escapes die at realpath; traversal and absolute escapes die at containment. Ledger creation (`run_dispatched` only, FR-011) creates feature directories under the canonical root; append temps are created in the same directory as the target (A15 — same filesystem, inside root).

### D-06 — Ledger-derived ID allocation, overflow fail-closed (FR-003/FR-010, A9)
Research R9. `event_id` e0001–e9999 and `run_id` r001–r999 allocated as "one past the highest well-formed contract-format id present" INSIDE the serialization boundary — restart-safe (no process-local counter), concurrency-exact (boundary-serialized), never reused/rewound within the authoritative set. Overflow ⇒ `WORKFLOW_ID_EXHAUSTED` (no wrapping, no format extension — FR-003/FR-010 verbatim). `run_id` auto-allocation only for `run_dispatched` when omitted; all other types require an explicit existing `run_id` (unknown ⇒ `WORKFLOW_NOT_FOUND`). Caller envelope (`event_id`/`at`): no wire channel exists (US1-AS10 — server assignment always wins).

### D-07 — Idempotency keys + fail-visible divergence (FR-004, A8)
Research R11. Keys: `run_dispatched`→(run_id); `session_bound`→(run_id); `metrics_backfilled`→(run_id, session_id); `commit_landed`→(run_id, stage). Hit+identical ⇒ existing record returned, `appended: false`, zero lines. Hit+divergent ⇒ existing record returned, zero lines, structured `duplicate` block + `WORKFLOW_DUPLICATE_DIVERGENT:` warning naming key and divergent field(s) — append-only: stored records never modified. Envelope fields excluded from comparison (server-owned). `null+notes` degraded backfill counts as covered; no superseding retry for the same pair (A8).

### D-08 — State-machine enforcement with derived-state authority (FR-005)
Six legal transitions exhaustive (data-model §2); terminal states immutable (rework = new run, round+1 — never a mutation); unknown run_id ⇒ refusal; caller-supplied `from` disagreeing with the FOLD-derived state ⇒ refusal (`WORKFLOW_STATE_CONFLICT` — fail-closed stale-caller/corrupted-replay signal per FR-005). Enforcement rides the D-04 boundary's fold of the ledger.

### D-09 — Dependency gate + attempt discipline (FR-006/FR-007, A10)
`blocked_by`: every listed task must have a FOLDED `verified` run at registration (task with no runs = not verified — edge case; unmet ⇒ `WORKFLOW_DEP_UNMET` naming each unmet task, zero writes). Round discipline (task_id non-null only): round = max(existing rounds for task) + 1 and round ≤ 3 (constant cap — A10) ⇒ else `WORKFLOW_ROUND_VIOLATION` (message distinguishes round≠max+1 from cap-exceeded), zero writes — a task with NO existing rounds ⇒ round MUST = 1 (`max(∅) := 0` convention, T18). Both are fold-dependent scans inside the boundary ⇒ N2 fail-closed under corrupt lines (D-13).

### D-10 — Gate parser: pure function, pinned bounds, severity enum locked (FR-013–FR-015, N3)
Research R4. Pure (no clock/random/IO/state ⇒ determinism structural). Input bound 256 KB ([ASSUMPTION P3]); fragment truncation 512 B + marker ([ASSUMPTION P4]); reason under META_MAX_BYTES (FR-012 coverage). Structural rule set exactly per contracts/gate-verdict-contract.md §2 (block discovery → terminal → JSON → required fields → types (bool≠int) → enums → per-finding fields → blocking arithmetic → gate/blocking consistency), first-failure-wins in pinned order. **Severity enum LOCKED {CRITICAL, HIGH, MEDIUM, LOW}** (N3 — see §Carry-to-plan). Unknown enum values ⇒ `UNKNOWN_ENUM:<field>=<value>` — the FR-014 drift family, distinct from structural codes. Unknown EXTRA fields tolerated with `GATE_UNKNOWN_FIELD:` warnings (A6). Malformed ⇒ `ok:true, valid:false` FAIL-equivalent (never PASS; declared gate/blocking never echoed as trusted; findings included when structurally parseable — triage aid). Oversized input ⇒ typed tool ERROR (not a verdict). The tool never routes/records (FR-015).

### D-11 — Metrics: read-only fold, honest degraded/unresolved semantics, labeled top-N (FR-016–FR-020)
Research R7. Fold per the ledger contract's definition verbatim (last transition wins, default pending; session from bind; last backfill wins for ended_at/duration_s/tokens). Degraded (null+notes) ⇒ `backfill: "degraded"` + notes surfaced — never missing, never silent zero (FR-019). Unresolved (non-terminal) ⇒ complete `unresolved` list with last known events (SC-008). Aggregates per stage + feature-wide: counts by state, failure rate (failed/terminal, denominator reported; `terminal_runs` = 0 ⇒ `failure_rate` = 0.0 — no division performed, T19), per-field token sums (pass-through — FR-019 no conversion), duration sums, top-N ranking (default 3, bound 1..100) by `token_sum_reported` (sum of the four reported fields, explicitly labeled — no OTel composite invented). Sum participation per T16 (normative: data-model §7): token sums take every non-null field value (degraded token contribution = zero automatically, not by exclusion); duration sums include degraded runs' non-null `duration_s`; the top-N metric requires all four token fields (degraded runs naturally absent); sum-consistency = per-run fold values summed, nulls skipped. Missing ledger ⇒ empty result + `ledger_present: false` ([ASSUMPTION P5]), containment still enforced. Corrupt line ⇒ `WORKFLOW_LEDGER_CORRUPT` fail-closed (FR-020/US3-AS6); "corrupt" = parse-fail OR type-check-fail OR contract-format violation — the 14-value stage set applies (T15/T22). Strictly read-only (FR-018) — byte-identity tested.

### D-12 — Error-code family + warning tokens (FR-021)
Research R12. Eight new `WORKFLOW_*` codes (catalog: contracts/workflow-surface-contracts.md §3; collision-checked against the existing inventory at plan time) + reused `INTERNAL_ERROR` via the existing `_wrap` blanket containment. Machine-matchable warnings ride `warnings: list[str]` with stable token prefixes. Every refusal names the offending field/line/value and (where a repair exists) the repair path — house style (actionable errors, cf. DEPENDENCY_* messages).

### D-13 — Corrupt-line adjudication: fold-dependent fail-closed, identity-level proceed+warning (FR-020, A12, N2)
See §Carry-to-plan findings — N2 adjudication table is normative (data-model §6). Net: appends proceed with `WORKFLOW_LEDGER_CORRUPT:` warning for session_bound/metrics_backfilled/commit_landed (existing run), task-null run_dispatched, recovery_scan; everything resting on derived state (state machine, dep gate, round discipline, ledger_migrated one-time) refuses with `WORKFLOW_LEDGER_CORRUPT` naming the line until manual repair.

### D-14 — FR-012 bounds: META_MAX_BYTES reused verbatim (zero invention)
The 2 KB constant from `service.py` is imported/referenced as the per-field bound for every free-text ledger payload field (anchor summary, notes, title, evidence, sha/anchor, session_id, skill, agent, model, task_id, constitution_hash) — same utf-8 byte-length enforcement style, same error family. No new bound constant for ledger fields (FR-012 "referenced zero-invention"). Server-generated gate reasons inherit the same bound with the D-10 truncation rule for embedded fragments.

### D-15 — Operator documentation as part of delivery (FR-025)
README: 3 tool-table rows; `MCP_SKILLS_WORKFLOW_ROOT` env row; governance subsection carrying (a) the explicit-root recommendation for non-stdio deployments (default root = server cwd may be uncontrolled centrally; ledgers could be written beneath it) and (b) the shared-token integrity exposure (any token holder can register events against any ledger under the root; no per-client attribution — mirrors the existing FR-020(b) limitation; narrow the root per deployment). `docs/design.md` §8 env table gains the same knob row (two operator surfaces stay consistent).

### D-16 — Guard-matrix update: the approved additive exception (T14 ruling; SC-005 compliance)

**Empirical basis (triage r012 取證)**: the repo-wide surface freeze is exactly ONE set-equality assertion — `tests/unit/test_tool_boundary_errors.py` (`REGISTERED_TOOL_NAMES = frozenset(REQUIRED_PARAMS)`, six tools hardcoded; `assert set(tools) == set(REGISTERED_TOOL_NAMES)`), whose own failure message opens the update protocol ("registered tool surface drifted: … — update REQUIRED_PARAMS/TOOL_METHOD in this module and re-derive from server.py registrations"). FR-022/A14 unconditional additive registration of the three workflow tools turns it red by construction ⇒ SC-005's literal "without modification" is unsatisfiable for any faithful implementation. Whole-repo scan (r012): the e2e side (`tests/e2e/test_streamable_http.py`) asserts a SUBSET (`{…} <= names`) — additive-safe, stays unmodified; this one file is the only set-equality freeze.

**(a) Approved guard-matrix update — additive ONLY** (per the test's own failure-message protocol): add entries for `workflow_record_event` / `workflow_parse_gate` / `workflow_query_metrics` to `REQUIRED_PARAMS` and `TOOL_METHOD` (required sets re-derived from the actual `build_server()` registrations — the test's protocol, no guessing); extend the hermetic stub mechanism to `WorkflowService` — the three `WorkflowService` methods are monkeypatch-stubbed exactly as the existing `SkillsService` methods are, and the harness additionally sets `MCP_SKILLS_WORKFLOW_ROOT` to a `tmp_path` subdirectory (additive lines only). **Hermeticity pinned (r013 attack-point self-defense)**: `WorkflowService.__init__` MUST be side-effect-free — construction under tmp config creates NO directory, writes NO file, touches NO store (FR-011: creation happens only at `run_dispatched` append time; D-05: root canonicalization at config load is pure path resolution) — so the guard test's interception path (`add_tool` override + monkeypatched env) never reaches the real filesystem and cannot fail on ambient state.

**(b) Additive-only discipline (T14 tripwire ii — failure ⇒ STOP and escalate, no silent weakening)**: the existing six tools' `REQUIRED_PARAMS`/`TOOL_METHOD` entries and ALL existing assertions stay BYTE-VERBATIM; the set-equality assertion is NOT weakened (no subset/`>=` form, no per-tool exemptions); the surface-freeze test is NOT removed, replaced, or skipped; the three new tools are NOT excluded from the enumeration (exclusion = gate-cheating). If extending the stub mechanism ever required rewriting existing legs ⇒ additive-only fails ⇒ halt + user escalation per the T14 tripwire.

**(c) Explicit forbidden list (rule 10 counterpoint — implement-stage violation = halt-level gate-cheating)**: weakening the equality assertion / removing or replacing the guard test / envelope-shape drift on the guard's pinned response shapes / silently narrowing the enumeration.

**(d) SC-005 compliance wording**: the pre-feature wire surface (names, envelope shapes, behaviors) is unchanged and every pre-feature test passes green — the guard-matrix extension is the SOLE sanctioned exception. The guard gets STRONGER, not weaker: the three new tools enter the same freeze. This is a criterion-contradiction correction, not an acceptance relaxation (precedent: T1/SC-002, specify-round2; triage r012 T14 ruling authorizes the single spec-side audit-trail note under SC-005 — the ONLY spec delta authorized for this rework round).

**(e) tasks.md downstream (note to the orchestrator)**: the guard-matrix update ships as its OWN task; per the 003-H1 附带 precedent, its reversal rationale (why a legacy test file is modified) is listed among the tasks deliverables (§Observations item 8).

## Carry-to-plan findings — dispositions (specify gate, non-blocking)

### N1 (MEDIUM) — SC-002 equivalence domain for unkeyed re-appendable events: RESOLVED

**Finding**: SC-002's equivalence criterion is unsound for unkeyed events legitimately re-appended on replay — `recovery_scan` findings depend on ledger state at scan time, so a replay appends a fresh scan line whose payload differs from the original; no faithful implementation can make the replayed ledger "equivalent" under the original phrasing.

**Disposition (LOCKED)**: the SC-002 test sequence is restricted to **keyed types + `state_transition` only** (recovery_scan/ledger_migrated excluded — they get dedicated repeatability/one-time tests). The equivalence predicate is pinned normatively (data-model §5; consumed by contracts/ledger-contract.md §8): per-run fold state identical; canonical-identity multiset identical (keyed records by idempotency key + type-specific payload; state_transition by (run_id, stage, from, to); all modulo server-owned `event_id`/`at` per FR-003); zero duplicate keyed lines; equal line counts (keyed replays append nothing — idempotency hit; replayed state_transition refuses — state already moved). Recovery_scan repeatability is tested SEPARATELY (fresh well-formed scan line appended; keyed idempotency untouched), preserving the edge-case substance without polluting the equivalence domain.

**Landing points**: plan §Carry-to-plan N1 (this section); data-model.md §5 (normative predicate); contracts/ledger-contract.md §8 (replay semantics); quickstart.md §2 (the walk); test design — `tests/integration/test_workflow_ledger_lifecycle.py` (SC-002 test: 50-step sequence, crash at step k, replay, predicate assertions) + the dedicated recovery_scan test in the same module.

### N2 (LOW) — corrupt historical lines vs fold-dependent registration checks: RESOLVED (adjudicated)

**Finding**: when the ledger contains pre-existing corrupt lines, the relationship between fold-dependent registration checks (FR-005 derived state, FR-006/FR-007 scans, FR-003 id derivation) and A12's "proceed with warning" was undecided.

**Disposition (LOCKED — the dispatch-recommended reading, made operational)**: every registration check is classified by what its acceptance decision consults (data-model §6 is the normative table):

- **Fold-dependent checks FAIL CLOSED** with `WORKFLOW_LEDGER_CORRUPT` (naming the line; zero writes) when ANY corrupt line exists: FR-005 state machine (every state_transition), FR-006 dependency gate (blocked_by scans), FR-007 round/attempt discipline (task-bound dispatch scans), FR-011 ledger_migrated one-time check. Rationale: acceptance on incomplete derivation is unsound (a corrupt region can hide a transition, a verification, a prior round, a prior migration — accepting could violate an invariant the corruption hides); matches FR-020's fold posture and the product's delete-protection fail-closed precedent.
- **Identity-level operations PROCEED** over well-formed lines ("well-formed" = passes the FULL corrupt definition — parse + type-check + contract format incl. the 14-value stage set, data-model §6), each success carrying a `WORKFLOW_LEDGER_CORRUPT:` warning: idempotency lookup — honest caveat (T20): the narrow claim "a corrupt line carries no extractable key" holds only for unparseable lines; a corrupt line whose OWN key fields are well-formed HIDES its key, so under a corrupt ledger an idempotent registration CAN append a second line with the same effective key — consequence fail-visible (warning on every PROCEED, line named), residual risk until manual repair (A12); the PROCEED verdict itself is unchanged (over-refusal alternative unsound; A12/FR-020 mandate proceed-with-warning), FR-003 event_id derivation and FR-010 run_id allocation (a corrupt line's id was never authoritative; monotonicity holds within the authoritative well-formed set — ids carried exclusively by corrupt lines are not counted), run-existence check (absent ⇒ honest `WORKFLOW_NOT_FOUND` — refusal direction, safe), ledger-file existence (direct stat).
- Net: appends that proceed under a corrupt ledger = session_bound / metrics_backfilled / commit_landed (existing run), task-null run_dispatched, recovery_scan. The metrics/fold query fails closed unconditionally (FR-020). Repair = manual/orchestrator decision (A12); refusal messages name the repair path.

**Landing points**: plan §D-13 + this section; data-model.md §6 (normative classification table); contracts/ledger-contract.md §6 (enforcement rows); contracts/workflow-surface-contracts.md §3 (warning token); tests — `tests/integration/test_workflow_corrupt_lines.py` (the full N2 matrix: four fold-dependent refusals with zero-write byte-identity assertions; identity-level proceeds with warning assertions; metrics fail-closed).

### N3 (LOW) — gate-json severity enum delegation ambiguity (boxer step 4 vs step 6): RESOLVED (locked)

**Finding**: the enforcement severity enum was ambiguous — boxer step 4's human-report format header lists CRITICAL/HIGH/MEDIUM, while step 6's JSON field contract says findings carry "every finding, confirmed or not" and separately names "MEDIUM/LOW findings" in the Recorded-non-blocking prose.

**Disposition (LOCKED)**: enforcement enum = **{CRITICAL, HIGH, MEDIUM, LOW}**. Rationale: (1) step 6 is the gate-json field contract (the JSON block's own rules) and explicitly places LOW inside the findings universe; (2) step 4's three-severity header governs the human-readable report format, not the JSON value domain; (3) the r003/r007 empirical verdicts cited by the specify-gate finding use this four-value universe; (4) blocking arithmetic is unaffected by the choice — it counts only confirmed CRITICAL/HIGH (step 6 verbatim), so MEDIUM/LOW never block either way. Unknown severity values remain fail-closed as `UNKNOWN_ENUM:severity=<v>` (A6: enum evolution requires a coordinated parser/contract update; FR-014's drift-vs-malformed distinction is carried by the reason-code family).

**Landing points**: contracts/gate-verdict-contract.md §2 rule 5 + §3 (normative enum); research.md R4 (rationale + alternatives); plan §D-10; constant in `workflow/contract.py` (naming ledger #7 area); tests — `tests/unit/test_gate_parser.py` corpus includes severity-enum cases: `critical` (case drift), `"CRITICAL "` (whitespace drift), `"BLOCKER"` (invention) all ⇒ `UNKNOWN_ENUM:severity=…`; `LOW` confirmed finding ⇒ valid verdict, non-blocking (arithmetic excludes it).

## Testing strategy (Principle I alignment; FR-023/FR-026)

| Layer | Harness | Coverage | FR/SC |
|---|---|---|---|
| unit — contract | pure-function tests (no fs) | per-type payload matrix (required/type/enum — stage = the 14-value set per OQ-001/T15/unknown-key/bounds), trigger non-empty + no enum, task_id nullable, degraded tokens shape, id format/allocation math + overflow both directions, attempt-cap constant + first-dispatch `round` MUST = 1 (max(∅) := 0, T18), warning tokens | FR-002/003/007/010/012 |
| unit — paths | tmp fs + symlinks | traversal / absolute escape / symlink escape / non-existent path / root-unset cwd default / canonical comparison | FR-009, US1-AS9 |
| unit — gate | string corpus | SC-001 ≥10 malformed families + valid PASS/FAIL + A6 tolerance + determinism (double-parse) + truncation marker + oversized refusal + reason-code stability | FR-013/014, SC-001 |
| unit — fold | fixture lines | last-wins, default pending, degraded/unresolved, corrupt-line typed error (all three corrupt classes: parse-fail / type-check / contract-format violation — T22), aggregation sums + failure-rate denominator (terminal_runs=0 ⇒ 0.0, no division — T19) + top-N labeling, sum-consistency (participation rule — T16) | FR-016–020 |
| integration | `workflow` fixture (dual-backend, reuses `backend` env) | US1 AS1–10 lifecycle (incl. first-dispatch round=1, T18); idempotency hits + divergence warning; byte-identical refusals (incl. WORKFLOW_NOT_FOUND zero-creation: no dir/lock file — T17); thread races (both-lines + same-key-one-line + id monotonicity); N2 corrupt matrix; SC-004 golden fixtures vs manual replay (incl. the degraded class with non-null duration_s — T16); SC-008 unresolved completeness; read-only byte-identity; SC-007 server-only lifecycle | US1/US3, SC-002/003/004/007/008, FR-004/005/006/011/018 |
| e2e — HTTP | `_e2eutil.py` real uvicorn, real ports, real SDK client, `/mcp` + `/sse` | all 3 tools over the wire; error envelopes + isError over the wire; SC-007 lifecycle over the wire; auth unchanged | FR-023, SC-006 |
| e2e — stdio | `python -m mcp_skills stdio` subprocess + SDK stdio client | the 3 tools (third transport) | FR-023 |
| regression | pre-feature wire surface zero delta + ALL pre-feature tests green; SOLE sanctioned exception = the APPROVED additive guard-matrix extension in `tests/unit/test_tool_boundary_errors.py` (D-16/T14 — three new entries per the test's own failure-message protocol; existing six-tool assertions byte-verbatim; weakening/removal/exclusion forbidden) | pre-feature wire surface + all pre-feature tests | SC-005, FR-022, T14 |

Every workflow test runs under BOTH `local` and `sqlite` configs (the `workflow` fixture parameterizes like `backend`) ⇒ FR-024 parity is proven, not assumed. The sole delivery verdict is `make test` (container): podman build + in-container pytest — no host-side evidence counts (Principle I / FR-026).

## [ASSUMPTION] register (plan-stage; HYPERDRIVE ON — recommended values, not blockers)

| # | Item | Recommended value | Rationale |
|---|---|---|---|
| P1 | Tool names | `workflow_record_event` / `workflow_parse_gate` / `workflow_query_metrics` | A5 delegated naming to plan; `workflow_*` family groups the additive surface (research R1) |
| P2 | Workflow-root knob | `MCP_SKILLS_WORKFLOW_ROOT`, default = server-process cwd at config load | A4 delegated the name; parallels existing path knobs; frozen-at-load containment (research R2) |
| P3 | Gate report input bound | 256 KB (`GATE_REPORT_MAX_BYTES`) | FR-013 delegated the exact limit; 5× the 50 KB body-reject gate — no legitimate report refused, DoS bounded (research R4) |
| P4 | Gate fragment truncation | 512 B + `…[gate-json fragment truncated]` marker | FR-013 delegated; keeps reasons under META_MAX_BYTES per FR-012's explicit coverage (research R4) |
| P5 | Metrics query vs missing ledger | empty result + `ledger_present: false` (NOT an error) | first query legitimately precedes any dispatch (recovery UX); containment still enforced (research R7) |
| P6 | `top_n` bound | 1..100, default 3 | FR-017 default; bound closes the unbounded-input vector; 100 ≫ any realistic stage size |
| P7 | Unknown payload keys | REFUSED (`WORKFLOW_VALIDATION_ERROR` naming the key) | typo/contract-drift visibility; silent-ignore is the data-rot class the feature exists to end (research R10) |
| P8 | Lock file location/name | `<feature-dir>/.workflow-events.lock` | per-ledger granularity; dotfile operational artifact; A15 same-directory discipline (research R3) |
| P9 | Blocking flock on the event loop | accepted (no retry/timeout knob) | critical section is milliseconds at workflow scale; a retry knob invites config drift; documented limit (research R3) |
| P10 | `commit_landed` payload shape | at least one of `sha`/`anchor` required (non-empty str); `integrate` optional `{branch, integrated}` | the contract's "sha/anchor" wording is ambiguous; accept-either with at-least-one is the fail-closed-but-non-inventing reading (research R10) |
| P11 | `constitution_hash` validation | non-empty string (type-level only) | the 12-hex shape of hyperdrive rule 1 is practice, not the ledger contract's field definition; over-constraining would refuse legitimate history (research R10) |
| P12 | `ended_at` validation | non-empty string (no ISO parse enforcement) | the contract gives examples, not a format regex; fold passes values through (FR-019 no-conversion posture) |

## Observations / follow-ups (for the orchestrator's ledger — NOT written here)

1. **Skill-text updates** pointing `speckit-hyperdrive` / `speckit-hyperdrive-ledger` / `speckit-boxer` at the new tools: live-library writes — separate follow-up via the two-phase propose→apply flow with user consent (Principle II; A11(d)). Out of this feature.
2. **Trigger enum** for `state_transition.trigger`: contract v3 defines none; introducing one is a contract change (Principle II) — follow-up candidate, not this feature (FR-002 note).
3. **OQ-001 server-enum alignment (T15)**: the server validates the 14-value stage set (A13's 11 + OQ-001's adopted `precheck`/`metrics`/`retro`) — this CONSUMES the already-adopted resolution ("期間按新值先行使用"), not a new scope decision. The ledger-skill contract text still names 11; updating it is a post-delivery follow-up via the Principle II two-phase propose→apply flow (user consent; OQ-001 `prompt_fix_candidate`). Until then the server is deliberately ahead of the skill text. (Empirical backing, triage r012: the live ledger's 55+ lines are 100% well-formed under the 14-value set + id-format rules — zero self-corruption.)
4. **Open-questions.jsonl registration tool**: separate ledger/contract, not one of the three named primitives (A11(a)) — candidate for a future feature.
5. **Read-only workflow resources** (e.g. ledger exposure as URIs): tools-only surface shipped per A11(e) — candidate for a future feature if orchestrator UX demands it.
6. **Lazy-migration synthesis** for legacy `runs.jsonl`: orchestrator policy, out of scope (A11(c)) — the metrics tool reads `events.jsonl` only.
7. **Latent OQ candidates** (for the orchestrator's open-questions ledger; this subagent does not write that file):
   - OQ-c1: severity enum {CRITICAL,H,M,L} locked per N3 — confirm alignment when the boxer skill text next changes (step 4 header lists three severities for the human format; if LOW ever needs formalizing there, the gate-json enum already covers it — no server change).
   - OQ-c2: [ASSUMPTION P5] metrics-vs-missing-ledger empty-result shape — alternative would be `WORKFLOW_NOT_FOUND`; empty result chosen for recovery-scan UX.
   - OQ-c3: [ASSUMPTION P10] `commit_landed` sha-or-anchor ambiguity — if the orchestrator's actual writes use a different field name, the contract validator is the single place to extend.
   - OQ-c4: N2 adjudication folds FR-011 (ledger_migrated one-time) into the fail-closed set — a second `ledger_migrated` is refused under a corrupt ledger rather than accepted-with-warning; impact is minimal (migration precedes corruption in practice) but the reading is recorded for visibility.
8. **Guard-matrix task reversal rationale (T14, for tasks.md)**: `tests/unit/test_tool_boundary_errors.py` is the ONE pre-feature test file this feature modifies — additively only (three new tool entries + `WorkflowService` stub extension per the test's own failure-message protocol; existing six-tool entries and assertions byte-verbatim; see D-16). tasks.md must ship the guard-matrix update as its own task and list the reversal rationale (why a legacy test file is modified) among its deliverables — 003-H1 附带 precedent.
9. **Unsatisfiable-acceptance family tripwire (armed — for tasks/implement gates)**: a 4th instance of the family (any SC/test criterion referencing an unsatisfiable literal), an additive-only failure on the T14 guard-matrix update, or a re-report of the fixed T1/T14 defects ⇒ halt + user escalation (triage-log r012 family-adjudication section). The rework runs of tasks/implement carry the extended duty: every acceptance criterion self-checked "faithfully satisfiable" (T1 flag duty, re-affirmed r012).

## Done-when (this plan's completion criteria)

- [x] Plan workflow executed per `.opencode/commands/speckit.plan.md` (setup_plan.py run; template filled; Phase 0 research.md; Phase 1 data-model.md + contracts/ + quickstart.md; Constitution Check pre- and post-design).
- [x] All three carry-to-plan findings (N1/N2/N3) dispositioned with normative landing points.
- [x] No forbidden file touched (events.jsonl / open-questions.jsonl / hyperdrive-state.md / triage-log.md / spec.md / skills files — read-only inputs only). EXCEPTION (plan-round2 rework, run r013): the single authorized spec delta — the SC-005 audit-trail note in spec.md (triage-log r012/T14 ruling; SC-002-note precedent); no other spec edit, no ledger file touched.
- [ ] `/speckit.tasks` consumes this plan (Phase 2 — NOT part of /speckit.plan).