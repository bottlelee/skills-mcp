# Quickstart — Validation Guide for 003-boxer-hardening

Runnable validation scenarios proving the feature works end-to-end. This is a run/verification guide: contracts (`contracts/*.md`) and data model (`data-model.md`) carry the normative details; implementation steps live in `tasks.md` / the implement phase. All citations at HEAD `1f6e679`.

## Prerequisites

- Linux with **podman** (or docker-compatible builder) — the container gate is the only delivery verdict (Constitution I).
- Repo checkout on branch `003-boxer-hardening`; no host-side Python environment needed for gated evidence.
- Optional manual scenarios: `curl`, one extra network interface / second container namespace for non-loopback trials, `python3` with an MCP SDK client if exercising tools over the wire by hand.

## 1. The delivery gate (SC-010 — sole verdict)

```bash
make test
# = podman build --format docker -t mcp-skills . &&
#   podman run --rm --entrypoint python3 mcp-skills -m pytest -q tests
```

**Expected**: all-green inside the container — layered unit/integration (dual-backend via `tests/conftest.py::backend`) plus real-transport e2e (real uvicorn over real ports, `/mcp` + `/sse`, real SDK client; transport never mocked). A host-side pytest run is NOT evidence. New suites this feature must contribute (tasks-defined names may vary): dependency-guard hardening, pending-cap atomics/races, sibling-batch safety, restore refusal matrix, retention defaults, secret fixtures, bind behavior, boundary errors — plus the four/five NFR-002 guard tests and the removal-probe round (plan §Testing strategy).

## 2. Attack-trigger replays (SC-001: 9/9 findings fail closed)

Each `Trigger:` line in `boxer-findings.md` becomes a regression test; manual spot-check equivalents inside a running container (`make shell`, then drive the service via any MCP client or python REPL against a temp store):

| Finding | Manual replay sketch | Expected (post-feature) |
|---|---|---|
| F1 | propose(delete b) with no dependents → apply(create c, `depends_on:[b]`) → apply(delete b) | third apply refused `DEPENDENCY_REQUIRED` naming `c`; `b` still active; zero unintended writes |
| F2 | create g with `depends_on:["typo-ed-nonexistent-id"]` | propose refused `VALIDATION_ERROR` listing the id; nothing stored |
| F3 | propose-loop never applying past `MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE=3` | 4th propose → `PENDING_CAP_REACHED`; store holds exactly cap records (§scaled-cap run below) |
| F4 | default config + aged records + repeated GC | 0 audit/proposal records pruned; everything retrievable |
| F5 | two pending updates u1/u2, stale u1 base, apply(u1) | failure leaves u2 byte-identical (status+content), both backends; rebased retry clean |
| F6 | tampered archive frontmatter `name` ≠ key slug → propose(restore)+apply | refused (`RESTORE_REJECTED` family per contract §1.2 placement rules — identity fault), zero writes; legitimate restore: history row present, index agrees with files, both backends |
| F7 | content carrying JWT-shaped / AWS-secret-context / token= samples through propose | secret warnings shown with diff (non-blocking); curated benign corpus: zero warnings |
| F8 | see §6 loopback scenarios below | non-loopback unreachable; explicit host binds |
| F9 | write-tool call omitting a required param, and passing explicit null | boundary `VALIDATION_ERROR` naming the parameter; no `...` sentinel anywhere user-visible; forced internal fault → genericized `INTERNAL_ERROR` + full traceback in server logs only |

## 3. FR-023 preservation & surface walk (SC-012 / US1-s6)

1. Seed a skill whose stored base carries `depends_on: [ghost]` (simulate pre-feature state by writing the record through the seeding path used by tests, or via a store fixture — implement supplies the exact seeded scenario).
2. Propose an update preserving `[ghost]` byte-identically → **expected**: propose ok, non-blocking warning listing `ghost`, diff shown.
3. Apply → **expected**: passes via base exemption (entry-level comparison per contracts/dependency-validation.md §2), skill remains functional/readable.
4. Query the named machine-readable surface (`search_skills` tool response) → **expected**: that skill's record carries `unresolved_legacy_dependencies: ["ghost"]`; identical information from both backends.
5. Try adding a NEW unresolvable entry alongside `[ghost]` → **expected**: refused (`VALIDATION_ERROR` at propose / `DEPENDENCY_UNRESOLVED` if forced through to apply) — absolutism holds while legacy edges survive.

## 4. Bounded storage & expiry (SC-004 / FR-009–FR-010, UV5 approach D-15)

Scaled-cap simulation (gated; dual-backend):

```bash
# inside a test run (env override), cap = 3:
MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE=3
# drive N+1 unapplied proposes → first 3 accepted, 4th PENDING_CAP_REACHED, nothing extra stored;
# measured store footprint ≤ cap × max proposal size (assertion in test).
```

Expiry marking: seed a pending with `expires` older than now+7d-grace boundary cases — inside validity → untouched by GC; past expiry but within grace → not marked/pruned; beyond `expires + 7d` → GC marks `expired` on both backends; under positive `MCP_SKILLS_PROPOSAL_KEEP_DAYS` it then becomes prunable; while unpruned it keeps counting toward the cap.

Optional non-gated full-scale sanity (UV5 record-keeping, NOT a delivery requirement): repeat the propose loop at default cap 500 with ~100 KB payloads against a scratch store and confirm rejection lands exactly at N+1 with growth bounded near ~50 MB/scope (analytical bound per spec A3).

## 5. Restore integrity walk (US5 / SC-014)

In a temp store: delete a skill (archives it), then exercise apply-time refusals — tampered `name` (§2 F6 row); archive declaring a nonexistent same-scope dependency → refused `DEPENDENCY_UNRESOLVED` naming the id, zero writes; legacy-style archive whose `depends_on` field is structurally broken (e.g. non-list) **with no recorded digest** → still refused fail-closed per the R3-F01 verbatim clause (contracts/dependency-validation.md §5) — A6 warning path never exempts it; verify identical behavior from local and sqlite backends, archive intact in both cases.

## 6. HTTP bind default (SC-008 / FR-019, dual-stack where the platform provides IPv6 loopback)

```bash
# inside the container (or any Linux host with the venv): start with NO host config
python -m mcp_skills http &        # binds loopback only: 127.0.0.1 + ::1 sockets
curl -fsS http://127.0.0.1:9527/health          # → {"status": "ok"} (unauthenticated, unchanged)
curl -fsS "http://[::1]:9527/health"            # → ok wherever IPv6 loopback exists
# non-loopback trial (container-to-container IP / other-interface address): connection fails 100% of trials

# explicit override (either family) binds there; invalid value fails startup with a clear error:
MCP_SKILLS_HTTP_HOST=0.0.0.0 python -m mcp_skills http   # operator's explicit choice; FR-020 limits apply in full
MCP_SKILLS_HTTP_HOST=not-an-ip    python -m mcp_skills http   # → startup error, no silent fallback
```

Auth semantics frozen: bearer-token behavior (`MCP_SKILLS_HTTP_TOKEN`, constant-time compare), fail-closed gate without token/allow-no-auth opt-in, and unauthenticated `/health` all regression-green. Container notes: in-container HEALTHCHECK (127.0.0.1) unaffected; port-mapped center deployments now need explicit `MCP_SKILLS_HTTP_HOST` — covered by the FR-019 upgrade-note doc duty. Gated coverage runs through the extracted bind helper in e2e over real sockets/uvicorn (never mocked); IPv6 trials skip-with-reason on platforms without v6 loopback, never silent-pass.

## 7. Retention & documentation audits (SC-003 / SC-005 / US2-s3 / US7-s3)

- Default-config store: age records beyond former defaults, run GC repeatedly → zero prunes (gated dual-backend test).
- Positive-retention deployment: pruning resumes with established semantics; knob docs + module docstrings carry the Principle-II deviation declaration.
- Audit-vs-GC concurrency: exactly one shipped state per FR-008 — proven-zero-loss test OR declared accepted-loss window in operator docs + `gc_expired_audit` docstring (assertion test checks the declaration exists when State B ships).
- Doc-surface greps gated as tests: no retention mismatch strings survive on enumerated surfaces; both FR-020 limitation statements present in README/design docs; upgrade note present.

## 8. Removal-probe round (frozen #15 — tasks deliverable, one实跑 under gate conditions)

After the suite is green: for each falsifiability clause, temporarily mutate the source to remove the guarded behavior, run the mapped seeded tests expecting RED, then restore (mutations never committed; evidence recorded in tasks deliverables):

| Mutation (remove…) | Expected red |
|---|---|
| FR-023 apply-time base exemption | SC-012 preservation test |
| propose warning obligation for legacy ids | SC-012 warning assertion |
| `unresolved_legacy_dependencies` surface population | SC-012 surface assertion |
| FR-004 apply-time revalidation call (create/update branches) | SC-013 disappearance tests |
| FR-013 restore dependency validation incl. parse-fail branch | both SC-014 variant tests |
| silent-skip of unparseable candidates in either recomputation path | both SC-011 paths |

A gate that stays green under any removal is not this feature's acceptance (per the SC falsifiability clauses + NFR-001).

## 9. Completion checklist for validators

- [ ] `make test` all-green in container (SC-010) — sole verdict
- [ ] dual-backend coverage present for every hardened guarantee (NFR-004); no host-only evidence counted
- [ ] SC-001 replay suite covers 9/9 documented triggers; SC-011–SC-014 dedicated anchors green with probe round evidenced
- [ ] NFR-002 guard matrix gaps closed (five tasks items) and existing suites green except the one named SC-002 exception (rewritten with rationale in deliverables)
- [ ] docs duties shipped: retention truth + deviation declaration, FR-020 limitations, FR-019 upgrade note, fail-closed scan behavior statement
