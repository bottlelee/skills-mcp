# Architecture Map — mcp-skills

Living map of the `src/mcp_skills/` source tree: each component's responsibility,
its boundary (what it owns / does NOT own), allowed dependency directions, and the
infrastructure new work should reuse instead of rebuilding. Maintained in the same
repository and the same commits as the code it describes (FR-001/FR-009). The
`## Components` table is set-equal to the tree enumeration defined in
`specs/005-architecture-context/contracts/layout-consistency-contract.md` §2
(canonical keys; 21 members at ship time).

## Overview

mcp-skills is a reusable procedural-knowledge (SOP) library exposed as a single
MCP server: one FastMCP application over two interchangeable storage backends,
selected by configuration.

```mermaid
flowchart TB
    subgraph transport["Transport"]
        STDIO["stdio"]
        HTTP["HTTP: SSE + Streamable HTTP endpoints"]
    end
    subgraph app["FastMCP app — src/mcp_skills/server.py"]
        SVC["service.py — two-phase propose/apply orchestration"]
        WF["workflow/ — ledger: records run events against feature ledgers"]
    end
    subgraph store["store/ — make_backend(config)"]
        LOCAL["local: git-friendly on-disk layout"]
        SQLITE["sqlite: single WAL file"]
    end
    STDIO --> app
    HTTP --> app
    app --> SVC --> store
```

| Principle | Content |
|---|---|
| Closed SOP loop | Owns discover → load → execute → review → evolve as a disciplined store, not an autonomous editor |
| Every write | Two-phase propose → user-consent → apply; the index is auto-generated and never hand-maintained; capacity is evidence-not-verdict |
| Delivery & versioning | Gated by `make test` (container verdict, Constitution Principle I); this document ships with the code, versioned in the same git history |

## Components

One row per coverage-set member (21 — set equality, both directions, layout
contract §2/§5). Dependency cells list only allowed edges verified in the import
graph; `—` marks a leaf.

| Component | Responsibility | Owns / Does NOT own | Depends on (allowed) |
|---|---|---|---|
| `src/mcp_skills/__main__.py` | CLI entrypoint (`python -m mcp_skills stdio` / `http`); hands off to `server.main()` | Owns: process entrypoint and argument hand-off. Does NOT own: server assembly, transport details. | `src/mcp_skills/server.py` |
| `src/mcp_skills/config.py` | Config dataclass + lazy env-var parsing (`load_config`); workflow-root containment | Owns: the `MCP_SKILLS_*` env contract and validated config values. Does NOT own: storage, business logic. | — (leaf) |
| `src/mcp_skills/server.py` | FastMCP assembly: instructions, resources, tools; wires config → service → store → workflow | Owns: the MCP tool/resource surface and server bootstrap. Does NOT own: business orchestration, storage layout. | `src/mcp_skills/config.py`, `src/mcp_skills/service.py`, `src/mcp_skills/store/`, `src/mcp_skills/workflow/`, `src/mcp_skills/web.py` (lazy, http mode) |
| `src/mcp_skills/service.py` | Backend-agnostic propose/apply/read orchestration: validation, canonicalisation, hashing, diff, merge evidence, capacity gates, expiry | Owns: all two-phase-write business logic. Does NOT own: storage details (StoreBackend primitives only), MCP surface. | `src/mcp_skills/config.py`, `src/mcp_skills/store/` |
| `src/mcp_skills/web.py` | ASGI path dispatch: /health, /sse, /mcp, Bearer auth, loopback-default bind sockets, uvicorn lifecycle | Owns: HTTP transport routing, auth semantics, bind sockets. Does NOT own: MCP protocol handling (SDK), business logic. | — (leaf; the FastMCP app is injected via `build_app(server)`) |
| `src/mcp_skills/store/` | Storage package: `make_backend(config)` factory over the shared backend interface | Owns: backend selection (local / sqlite) and the package surface. Does NOT own: business orchestration, concrete layout details. | `src/mcp_skills/config.py`, `src/mcp_skills/store/base.py`, `src/mcp_skills/store/local.py`, `src/mcp_skills/store/sqlite.py` |
| `src/mcp_skills/store/base.py` | `StoreBackend` ABC + domain models (SkillRow etc.), keyed by (scope, skill_id); content is plain TEXT | Owns: the backend interface contract and domain types. Does NOT own: any concrete storage implementation. | — (leaf) |
| `src/mcp_skills/store/local.py` | LocalFS backend: on-disk git-friendly layout, per-skill + scope locks, atomic writes, audit/runs/proposals/archive | Owns: on-disk skill/history/audit/proposal layout (local backend). Does NOT own: sqlite storage, index semantics, lock primitives. | `src/mcp_skills/store/base.py`, `src/mcp_skills/store/skill.py`, `src/mcp_skills/store/lock.py` |
| `src/mcp_skills/store/sqlite.py` | SQLite backend: single WAL file, per-thread connections, busy_timeout, single-writer serialisation | Owns: the sqlite schema and write serialisation. Does NOT own: on-disk text layout, file locking. | `src/mcp_skills/store/base.py`, `src/mcp_skills/store/skill.py` |
| `src/mcp_skills/store/skill.py` | Frontmatter parsing, canonical form, validation, secret scanning, sha256 | Owns: canonical bytes (single source of truth for hashing/diffing) and the validation/secret-scan rules. Does NOT own: storage, diff generation. | — (leaf) |
| `src/mcp_skills/store/merge.py` | Similarity evidence for dedupe/merge suggestions (weighted scoring; no LLM call) | Owns: similarity scoring and the merge-evidence shape. Does NOT own: merge decisions (agent/user judges), storage. | `src/mcp_skills/store/skill.py` |
| `src/mcp_skills/store/diff.py` | Unified-diff generation for proposals | Owns: the diff format and algorithm. Does NOT own: proposal lifecycle, storage. | — (leaf) |
| `src/mcp_skills/store/index.py` | Index generation + eviction-candidate classification; alphabetical matching table, cap-pressure section at ≥90% | Owns: index semantics and eviction classification. Does NOT own: skill content, persistence (backends write it). | — (leaf) |
| `src/mcp_skills/store/lock.py` | flock + atomic writes (temp file + `os.replace`); per-skill and scope lock scopes | Owns: locking and atomic-write primitives for the LocalFS backend. Does NOT own: storage layout, sqlite serialisation. | — (leaf) |
| `src/mcp_skills/workflow/` | Workflow package: `WorkflowService` export; FR-024 structural guarantee — workflow tools never read or write the skills store | Owns: the workflow-ledger tool surface (record/parse-gate/query-metrics) and the package export. Does NOT own: skills-store access (by construction), IO details. | `src/mcp_skills/workflow/service.py` |
| `src/mcp_skills/workflow/contract.py` | Pure ledger-contract core: enums, per-type payload validation, id allocation, round discipline, size bounds, warning tokens | Owns: the ledger event schema. Does NOT own: IO, folding, gate parsing. | `src/mcp_skills/service.py` |
| `src/mcp_skills/workflow/fold.py` | Pure fold replay + aggregation over raw ledger lines (per-run records, per-stage/feature aggregates) | Owns: fold rules, aggregate computation, degraded-honesty handling. Does NOT own: ledger file IO. | `src/mcp_skills/workflow/contract.py`, `src/mcp_skills/service.py` |
| `src/mcp_skills/workflow/gate.py` | Canonical gate-verdict parser (pure, zero writes) | Owns: gate report → canonical verdict parsing. Does NOT own: ledger IO, verdict enforcement. | `src/mcp_skills/workflow/contract.py`, `src/mcp_skills/service.py` |
| `src/mcp_skills/workflow/ledger.py` | LedgerIO: the single serialisation boundary for event registration (pre-lock pure sequence + flock critical section) | Owns: ledger write serialisation and containment enforcement. Does NOT own: event schema, folding. | `src/mcp_skills/workflow/contract.py`, `src/mcp_skills/workflow/paths.py`, `src/mcp_skills/service.py` |
| `src/mcp_skills/workflow/paths.py` | Workflow-root canonicalisation + containment resolution; zero filesystem writes on every path | Owns: the path containment rules. Does NOT own: file/directory creation (an append-time concern of ledger). | — (leaf) |
| `src/mcp_skills/workflow/service.py` | WorkflowService: three tool methods (record_event/parse_gate/query_metrics), error mapping, envelope shaping | Owns: the workflow tool surface and error envelopes. Does NOT own: contract validation, IO, folding details. | `src/mcp_skills/workflow/fold.py`, `src/mcp_skills/workflow/gate.py`, `src/mcp_skills/workflow/ledger.py`, `src/mcp_skills/workflow/paths.py`, `src/mcp_skills/service.py` |

## Reusable infrastructure

Capabilities that already exist — new work should reuse them instead of rebuilding
(FR-004). Pointers are into the component table or in-repo assets.

- Dual storage backends, one domain model, interchangeable — `src/mcp_skills/store/base.py` (interface), `src/mcp_skills/store/local.py`, `src/mcp_skills/store/sqlite.py`; factory `src/mcp_skills/store/`.
- File locking + atomic writes (flock, per-skill/scope locks, temp+rename) — `src/mcp_skills/store/lock.py` (LocalFS backend only).
- Unified-diff generation for proposals — `src/mcp_skills/store/diff.py`.
- Index generation + eviction classification (auto-generated, alphabetical, never hand-maintained) — `src/mcp_skills/store/index.py`.
- Merge-candidate similarity evidence (scored, no LLM call) — `src/mcp_skills/store/merge.py`.
- Frontmatter parsing / canonicalisation / validation / secret scanning / sha256 — `src/mcp_skills/store/skill.py`.
- Two-phase propose/apply orchestration (validation, hashing, capacity gates, TTL/expiry, audit) — `src/mcp_skills/service.py`.
- Workflow ledger (event contract, serialised IO, fold/metrics, gate parsing) — `src/mcp_skills/workflow/`.
- HTTP dispatch + Bearer auth + loopback-default bind — `src/mcp_skills/web.py`.
- Env-var configuration + workflow-root containment — `src/mcp_skills/config.py`.
- New-skill skeleton template (served as `skills://template`) — `templates/skill.md`.
- Container delivery gate (`make test` = podman build + pytest inside the image) — `Makefile` + `Dockerfile`.

## Boundary rules

Allowed dependency directions; each must match the verified import graph — a listed
edge the code does not have is a map defect to fix in the same commit (map contract
§3 rule 4).

1. `__main__.py` → `server.py`: the CLI is the only entry into assembly; nothing
   besides `__main__.py` imports `server.py`.
2. `server.py` is the sole composer — it wires `config.py`, `service.py`, `store/`,
   `workflow/` (and `web.py` lazily for http mode); no other component imports it.
3. `service.py` reaches storage only through the `store/base.py` interface: it
   never names a concrete backend, so behaviour is identical under `local` and
   `sqlite` by construction.
4. Storage direction is one-way: `service.py` → `store/`; nothing under `store/`
   imports `service.py`, `server.py`, or `web.py`. Concrete backends depend only
   inside the `store/` package (plus `config.py` at the factory).
5. `workflow/` never imports `store/` — the standing FR-024 boundary: workflow
   tools never read or write the skills store. Workflow modules may import
   top-level `service.py` (error types, size constants) and each other — never
   the skills store in any path shape.
6. `web.py` owns transport/auth only; MCP protocol semantics belong to the SDK
   plus `server.py`.
7. Canonical keys: the table's Component paths are byte-identical to the
   layout-consistency-contract §2 enumeration — module = path as spelled, package
   = directory containing `__init__.py` + exactly one trailing `/`; kind is
   decided by the tree, never by the cell's spelling.
8. Commit discipline (FR-009): any commit changing `src/` structure — adding or
   removing modules/packages, or reversing a dependency direction — updates this
   map in the same commit; README ↔ tree consistency is enforced separately by
   the layout check inside `make test`.
