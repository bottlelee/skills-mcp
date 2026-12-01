# Research: Skills MCP Server

**Feature**: `001-skills-mcp-server` — reusable procedural-knowledge (SOP) library as an MCP server
**Date**: 2026-11-29
**Status**: Resolved. The design was ratified (2026-11-23) and implemented; this document
records the resolved technical decisions, the open gaps surfaced during planning, and the
best-practice findings that inform the remaining work (test suite + container gate).

---

## 1. Resolved technical decisions (from ratified `docs/design.md`)

These were `NEEDS CLARIFICATION` items during early design; all are now settled.

### Decision R1 — SDK, language, and pin
- **Decision**: Python 3.10+, `mcp==1.30.0` (official SDK, FastMCP), `pyyaml`, `uvicorn`, `starlette`.
- **Rationale**: Official SDK gives FastMCP tools/resources, stdio + SSE + Streamable HTTP,
  and `notifications/resources/updated` for client change notification. Pin avoids drift.
- **Alternatives**: `mcp 2.3.0` (referenced in an early spike) — superseded; the delivered
  code and `pyproject.toml` pin 1.30.0. Any other MCP framework would require reimplementing
  the transport + tool contract.
- **Verification**: `.venv` has `mcp 1.30.0`, Python 3.14.10 (runtime ≥3.10).

### Decision R2 — Two interchangeable storage backends
- **Decision**: `StoreBackend` interface with `local` (LocalFS) and `sqlite` (WAL) implementations.
- **Rationale**: Local mode needs on-disk git-friendly pure-text layout for stdio agents;
  center mode needs a shared single-file store for multi-machine HTTP. Same domain model
  keyed by `(scope, skill_id)` keeps the service layer backend-agnostic.
- **Alternatives**: git for sharing — rejected because clients may not have git tooling
  (review decision 2). Postgres — `StoreBackend` stays the same; add an implementation.

### Decision R3 — Canonical frontmatter + two-pass hashing
- **Decision**: Server owns `scope`/`version`/`created`/`updated` (rewritten every write);
  agent owns `name`/`description`/`tags`; hashes/diffs compute over canonical bytes.
- **Rationale**: Deterministic canonical bytes make `base_sha256`/`content_sha256` stable,
  so a change after a proposal is detectable (`PROPOSAL_STALE`) and diffs compare apples-to-apples.
- **Alternatives**: hashing raw agent input — rejected because agent-supplied frontmatter
  (order, casing, server-owned fields) would make hashes non-reproducible.

### Decision R4 — Two-phase write approval
- **Decision**: `propose_skill_change` (validate + unified diff, no write) → show full diff →
  explicit consent → `apply_skill_change`. `apply_skill_change` is the client tool-approval gate.
- **Rationale**: Trust anchor — the user reviews the exact diff being applied. Defense-in-depth:
  two-phase flow + instructions + audit chain + client approval.
- **Alternatives**: protocol-level "sensitive tool" marking — MCP has none; enforcement is
  client configuration.

### Decision R5 — Pure-text, append-only, atomic storage
- **Decision**: Markdown + JSONL; `history/audit/runs` append-only; temp-file + `os.replace`.
- **Rationale**: Diffable, human-readable, git-friendly, crash-safe.
- **Alternatives**: binary/DB-only — loses human review and git history.

### Decision R6 — Capacity governance as evidence, not verdict
- **Decision**: Per-scope cap (default 50, `0`=unlimited), enforced at propose + apply with
  `CAP_REACHED`; `eviction_candidates` (`never_run` > `stale` > `failing`); index `## cap pressure`
  at ≥90%. Eviction is always manual two-step archive (restorable).
- **Rationale**: Bounds index context cost without ever silently losing knowledge.

### Decision R7 — LLM-assisted merge suggestions (server does no LLM call)
- **Decision**: Server emits structured `merge_candidates` (tag/section/description/name similarity
  → `duplicate`/`subcase`/`related`); the agent (the "LLM") judges and proposes to the user.
- **Rationale**: Avoids secret-key management and cost; the loop's LLM is the接入 agent itself.
- **Alternatives**: server-embedded LLM scoring — left as optional `MCP_SKILLS_LLM_ENDPOINT`.

### Decision R8 — Transport: stdio + `/sse` + `/mcp` from one codebase
- **Decision**: Single ASGI path-dispatch layer (`web.py`, not FastAPI): `/health` (no auth) →
  `/sse`+`/messages/` → `/mcp` → 404. Optional Bearer token (`MCP_SKILLS_HTTP_TOKEN`).
- **Rationale**: Starlette won't dual-mount the same path; a dispatcher avoids first-match-wins.
- **Alternatives**: separate FastAPI apps — rejected (E1); single dispatcher with forwarded lifespan.

---

## 2. Open gaps surfaced during planning

These are not open *design* questions — the design is settled. They are **missing deliverables**
that must be built to satisfy the constitution before delivery.

### Gap G1 — Container-first test gate (Constitution Principle I / SC-008)
- **Decision**: Build `Dockerfile` (podman, `ARG BASE_IMAGE=python:3.12-slim`, offline vendor wheels)
  and `Makefile` so `make test` builds the image and runs `pytest tests` inside it; green = delivery verdict.
- **Rationale**: The container is the only environment proven to bundle offline vendor wheels, the
  healthcheck, dual-endpoint, and non-root config. Host `pytest` does not count.
- **Status**: **NOT BUILT** — no `Dockerfile`, no `Makefile`, no `tests/`. Top priority.
- **Alternatives considered**: host-side pytest — rejected by constitution.

### Gap G2 — Test suite (unit + integration + e2e)
- **Decision**: Unit (store/validation/diff/merge, dual-backend parametrized), integration
  (propose/apply loop, runs, capacity, concurrency), e2e (container uvicorn + real SDK client
  over `/mcp` and `/sse`, transport not mocked).
- **Rationale**: SC-008 requires a complete passing suite; dual-backend parametrization proves
  the abstraction; e2e proves the real transports.
- **Status**: **NOT BUILT**.

### Gap G3 — SDK version pin alignment
- **Decision**: Keep `mcp==1.30.0` (matches delivered code); do **not** chase the `2.3.0` mentioned
  in the older spike.
- **Rationale**: The delivered `server.py`/`web.py` target the 1.30.0 surface; upgrading risks
  breaking the transport dispatch. Only upgrade if a concrete need arises, with e2e regression.

---

## 3. Best-practice findings informing remaining work

- **Concurrency**: local per-skill `flock` + scope lock; sqlite per-request connection + `busy_timeout`
  + WAL single-writer with **per-thread** connections (`threading.local`) — the SDK dispatches sync
  handlers to worker threads, so an instance-level connection leaks across threads.
- **Index stability**: alphabetical within scope → stable, diff-friendly match table; `record_skill_run`
  must not cause phantom index churn (index is only rewritten on writes, not on runs).
- **Capacity signals**: deterministic server-side classification; `eviction_candidates` capped at 10,
  ordering `never_run` (created asc) → `stale` (last_run asc) → `failing` (success-rate asc).
- **Secret scanning**: regex heuristics (`sk-`, `AKIA`, `api_key=`, `password=`, PEM) → warning only;
  user confirms before apply.
- **Container HEALTHCHECK**: use exec form with retries; `podman build --format docker` (OCI silently
  drops HEALTHCHECK on podman 6.2.0).
- **WAL backup**: checkpoint (`PRAGMA wal_checkpoint(TRUNCATE)`) or copy `.db`+`-wal`+`-shm` together.
