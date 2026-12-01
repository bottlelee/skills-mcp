# Implementation Plan: Skills MCP Server

**Branch**: `001-skills-mcp-server` | **Date**: 2026-11-29 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-skills-mcp-server/spec.md`

## Summary

A reusable procedural-knowledge (SOP) library exposed as an MCP server that forms a
closed loop for agents: **discover (index) → load on demand (skill full text) →
execute → review (record runs) → evolve (update existing /沉淀 new)**. Two scopes
exist — `global` (cross-project) and `project` (current project only) — with the same
skill name allowed in each. Every write follows a mandatory two-phase review flow
(`propose_skill_change` → show full diff → explicit user consent → `apply_skill_change`);
the server never edits `skills/` directly and never auto-archives or auto-updates.
Storage is pure text (canonical Markdown + JSONL), git-friendly and diffable; an
auto-generated index is the single source of truth. Two interchangeable backends are
abstracted behind `StoreBackend`: `local` (LocalFS, stdio/local mode) and `sqlite`
(WAL single-file, center/multi-machine HTTP mode).

The implementation is **substantially built** (service layer, both backends, server
assembly, HTTP transport). This plan documents that design, closes the remaining
gaps identified below (test suite + container delivery gate), and pins the contracts
that tasks will implement against.

## Technical Context

**Language/Version**: Python 3.10+ (runtime is 3.14.10 in `.venv`; `requires-python = ">=3.10"`).

**Primary Dependencies**: `mcp==1.30.0` (official SDK, FastMCP — pinned), `pyyaml>=6.0`,
`uvicorn>=0.29`, `starlette>=0.37`; test deps `pytest>=8.0`, `httpx>=0.27`.
> Note: early design docs referenced an `mcp 2.3.0` spike; the delivered code and
> `pyproject.toml` pin `1.30.0`. Keep the pin aligned with the SDK surface used in
> `server.py` / `web.py` (`sse_app`, `streamable_http_app`, `session_manager`).

**Storage**: Pure text on disk — `local` backend uses a directory layout
(`skills/<slug>/skill.md`, `history.jsonl`, `versions/v<N>.md`, `runs.jsonl`,
`proposals/<id>.json`, `archive/`, `audit.jsonl`, generated `index.md`). `sqlite`
backend stores the same content as plain TEXT in a single WAL file
(`skills`, `versions`, `runs`, `proposals`, `audit`, `archived` tables). Both are
reachable through `StoreBackend`.

**Testing**: `pytest` + `httpx`; e2e starts a real `uvicorn` instance inside the
container over real ports and exercises both `/mcp` and `/sse` with a real SDK client
(transport never mocked). **Container-first gate**: `make test` (build image, run
`pytest tests` inside it) is the single delivery / CI verdict.
> **GAP (open)**: no `tests/` suite, no `Dockerfile`, no `Makefile` exist yet.
> Constitution Principle I / SC-008 require this gate; it is the top deliverable to
> close. See Complexity Tracking gaps.

**Target Platform**: Linux server, containerized (podman); stdio for local agents,
HTTP (SSE + Streamable HTTP) for center deployment. Binds `0.0.0.0:9527` (configurable
via `MCP_SKILLS_HTTP_PORT`).

**Project Type**: MCP server / library with a web service transport (FastMCP tools +
resources exposed over stdio and HTTP).

**Performance Goals**: Small and bounded — the full index stays ~2–3 KB even at the
default 50-skill cap (single lightweight read for discovery); index is alphabetical
within scope so `record_skill_run` produces no phantom index churn.

**Constraints**:
- Every write requires explicit user consent after the full diff is shown (Principle II).
- Storage is pure text; frontmatter is canonical — server owns `scope`/`version`/`created`/`updated`,
  agent owns `name`/`description`/`tags`; hashes/diffs compute over canonical bytes.
- Append-only `history.jsonl` / `audit.jsonl` / `runs.jsonl`; writes are temp-file + atomic rename.
- Per-scope active-skill cap (default 50, `0`=unlimited) enforced at both propose and apply.
- No `rename` action (rename = delete + create); slug must match `^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$`.
- Concurrency: local = per-skill `flock` + scope-level lock; sqlite = per-request connection +
  `busy_timeout` + WAL single-writer (per-thread connections).

**Scale/Scope**: Two scopes (`global`, `project`); same name may exist in both. Default
cap 50 active skills per scope; history retains 10 versions, runs retain 200; proposal
TTL 24h; archive retention 180 days — all configurable via env vars.

**Concurrency / Serialization**: Read-validate-write for a skill is serialized by a
per-skill lock (local) or DB single-writer (sqlite); index rewrite + audit append by a
scope-level lock (local) or per-request transaction (sqlite). A change after a proposal
is created invalidates that stale proposal (`PROPOSAL_STALE`).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-checked after Phase 1 design.*

| Principle | Gate | Post-Design Verdict |
|---|---|---|
| **I. Container-First Test Gate** | `make test` must be all-green before delivery; e2e over real ports, real SDK client, transport not mocked. | **PENDING** — no `tests/`, `Dockerfile`, or `Makefile` yet. Must be built (M6/M7) as the delivery gate. Documented as the top open gap. |
| **II. Two-Phase Write Approval** | Every mutation (create/update/rollback/delete/move/restore) goes `propose` → show diff → consent → `apply`; agents never write `skills/` directly; `apply_skill_change` gated by client tool approval. | **SATISFIED** — `SkillsService.propose`/`apply` enforce this; `apply` checks status, expiry, and `base_sha256`. First defense layer is client-side tool approval. |
| **III. Append-Only, Atomic, Pure-Text** | `history/audit/runs` append-only; temp-file + atomic rename; index auto-generated; frontmatter canonical; hashes/diffs over canonical bytes. | **SATISFIED** — `lock.atomic_write_text/atomic_append_text`; `index.py` regenerates; `skill.build_canonical` + `compute_sha256`. |
| **IV. Responsibility Boundary** | Server owns hard constraints, storage, verification, exposure, capacity caps, evidence; never auto-archives/updates; agent judges; user approves. | **SATISFIED** — server returns evidence (`merge_candidates`, `eviction_candidates`); agent/user decide. |
| **V. Capacity Governance** | Per-scope cap (default 50) enforced at propose + apply with `CAP_REACHED`; `eviction_candidates` as evidence; index `## cap pressure` at ≥90%; eviction always manual two-step archive. | **SATISFIED** — `_cap_reached` at both phases; `index.eviction_candidates`; `CAP_PRESSURE_RATIO = 0.9`. |

**Complexity justifications**: none required — all five principles are met without
structural complexity beyond what the requirements demand.

## Project Structure

### Documentation (this feature)

```text
specs/001-skills-mcp-server/
├── plan.md              # This file
├── research.md          # Phase 0 output (this run)
├── data-model.md        # Phase 1 output (this run)
├── quickstart.md        # Phase 1 output (this run)
├── contracts/           # Phase 1 output (this run)
│   ├── mcp-resources.md
│   ├── mcp-tools.md
│   ├── storage-formats.md
│   └── transport.md
└── tasks.md             # Phase 2 output (/speckit.tasks — NOT created by /speckit.plan)
```

### Source Code (repository root)

```text
mcp-skills/
├── pyproject.toml
├── Dockerfile               # podman build (M6 — TBD)
├── Makefile                 # make test = container test gate (M6 — TBD)
├── README.md
├── docs/
│   └── design.md            # ratified design (source of truth for this plan)
├── templates/
│   └── skill.md             # skill skeleton (skills://template)
├── skills/
│   └── boxer.md             # seed skill
├── tests/
│   ├── unit/                # store / validation / diff / merge (dual-backend parametrized)
│   ├── integration/         # propose/apply loop, runs, capacity (dual-backend)
│   └── e2e/                 # container uvicorn + SDK client over /mcp and /sse
└── src/mcp_skills/
    ├── __main__.py          # CLI subcommands: stdio | http
    ├── server.py            # FastMCP assembly: instructions / resources / tools
    ├── web.py               # ASGI path-dispatch: /health, /sse, /mcp, Bearer auth
    ├── config.py            # env-var parsing (Config dataclass)
    ├── service.py           # backend-agnostic propose/apply/read orchestration
    └── store/
        ├── __init__.py      # make_backend(local | sqlite)
        ├── base.py          # StoreBackend interface + domain models
        ├── local.py         # LocalFS backend (§3.1–3.7 layout)
        ├── sqlite.py        # SQLite backend (WAL single-file, §3.8)
        ├── skill.py         # frontmatter parse / canonicalize / validate / secret scan
        ├── merge.py         # merge_candidates similarity (§4.4)
        ├── index.py         # index generation + eviction classification (§3.7 / §3.10)
        ├── diff.py          # unified diff (§4.3)
        └── lock.py          # flock + atomic writes (local backend)
```

**Structure Decision**: Backend-abstracted store (two implementations behind one
interface), a transport-agnostic service layer, and a thin FastMCP/ASGI surface.
LocalFS for stdio/local; SQLite for center/multi-machine HTTP. Single canonical text
format keeps everything diffable and git-friendly.

## Complexity Tracking

No unjustified complexity violations — all five constitution principles are satisfied
with the natural structure. Open gaps are **missing deliverables**, not complexity:

| Gap | Why Needed | Simpler Alternative Rejected Because |
|-----|------------|--------------------------------------|
| Dual backend (`StoreBackend`) | `local` for stdio/local, `sqlite` for center/multi-machine sharing; same domain model | A single backend can't serve both on-disk git-friendly layout and shared WAL store; interface keeps them swappable |
| Container-first test gate (Dockerfile + Makefile) | Constitution Principle I / SC-008 require all tests pass in container; offline vendor wheels | Host `pytest` doesn't prove the image bundles deps + healthcheck + non-root config |
