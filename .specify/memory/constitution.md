<!--
SYNC IMPACT REPORT (temporary scratch for human review — REMOVE BEFORE COMMIT)
-----------------------------------------------------------------------------
Project: mcp-skills (reusable skills / SOP library exposed as an MCP server;
         stdio + SSE + Streamable HTTP)
Version change: placeholder scaffold → 1.0.0
Bump type: MAJOR — first ratified constitution; prior file was an unresolved
           template with no real content, so there is no prior number to compare.
Principles added: I. Container-First Test Gate, II. Two-Phase Write Approval,
           III. Append-Only/Atomic/Pure-Text Storage, IV. Responsibility
           Boundary, V. Capacity Governance.
Sections added: Security & Validation Constraints; Development Workflow & Quality Gates.
Sections removed: none (template example comments stripped).
Deferred / TODO:
  - RATIFICATION_DATE: filled with today (2026-11-29); prior scaffold had no date.
  - No unexplained bracket tokens remain; every placeholder resolved.
-->

# mcp-skills Constitution

## Core Principles

### I. Container-First Test Gate
All tests MUST pass inside the container; a host-side `pytest` run does not count. `make test` — build the image and run `pytest tests` inside it — is the single delivery / CI acceptance gate; its all-green result is the delivery/CI verdict. End-to-end tests MUST start a real uvicorn instance inside the container over real ports and exercise both `/mcp` and `/sse` with a real SDK client; transport is never mocked. Rationale: the container is the only environment proven to bundle all dependencies (including the offline vendor wheels) and to exercise the healthcheck, dual-endpoint, and non-root configuration correctly.

### II. Two-Phase Write Approval (propose → apply)
Every write to the skills library (create / update / rollback / delete / move / restore) MUST follow `propose_skill_change` (validate + unified diff, no write) → show the FULL diff to the user → obtain explicit user consent → `apply_skill_change`. Agents must never edit any file under `skills/` directly and must never apply without consent. Hard enforcement is client-side tool approval on `apply_skill_change` (the first defense layer); the two-phase flow plus the audit chain are defense-in-depth. Proposals carry a TTL (default 24h); a skill changed after a proposal invalidates that stale proposal.

### III. Append-Only, Atomic, Pure-Text Storage
`history.jsonl`, `audit.jsonl`, and `runs.jsonl` are append-only; file writes use a temp file + atomic rename; the `index` is auto-generated and is the single source of truth (never hand-maintained). Storage is pure text (Markdown + JSONL): git-friendly and human-readable/diffable. Frontmatter is canonical — the server owns `scope` / `version` / `created` / `updated` (rewritten on every write, ignoring agent values); the agent owns `name` / `description` / `tags`; `base_sha256` and `content_sha256` are computed over canonical bytes, and the diff compares canonical current vs canonical proposed.

### IV. Responsibility Boundary (server / agent / user)
The SERVER owns hard constraints, storage, verification, exposure (resources), capacity caps, and quality evidence — it NEVER auto-archives and NEVER auto-updates. The AGENT judges which skill matches a task and whether an update is warranted (using run stats), and MUST surface diffs, `merge_candidates`, and `eviction_candidates` to the user. The USER approves every write and every eviction. Rationale: keeps library quality human-gated; the server is a disciplined store, not an autonomous editor.

### V. Capacity Governance (caps + manual eviction)
Each scope has an active-skill cap (default 50, `MCP_SKILLS_MAX_SKILLS_PER_SCOPE`; `0` = unlimited), enforced in layers at both `propose` and `apply` with a `CAP_REACHED` error. The server computes quality evidence (`never_run` > `stale` > `failing`), surfaced in `CAP_REACHED` bodies and in the index `## cap pressure` section at ≥90% of cap — evidence, not verdict. Eviction is ALWAYS manual: `propose(action=delete)` → show the full diff → user consent → `apply` (archive, restorable). On cap, prefer merging into an existing skill (`merge_candidates`) before creating a new one.

## Security & Validation Constraints

- **Identity & paths**: slug must match `^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$`; every path is resolved inside its scope root to block traversal; there is no rename action (rename = delete + create), and updates still force frontmatter `name == slug`.
- **Secret scanning**: content hitting key/password/PEM patterns produces a warning shown with the diff; the user must confirm before apply.
- **Create validation**: required frontmatter (`name` / `description` / `tags`); body size gate (warn > 20 KB, reject > 50 KB); missing 適用場景 / 步驟 sections warn (non-blocking).
- **Scope separation**: `global` (cross-project) and `project` (single project) are independent stores; scope is explicit in URIs and tool params with no shadowing.
- **Concurrency**: local backend uses a per-skill `flock` plus a scope-level lock for index/audit writes with atomic rename; sqlite backend uses a per-request connection + `busy_timeout` + WAL single-writer.

## Development Workflow & Quality Gates

- **Delivery gate**: the container test gate (Principle I) is the only accepted delivery / CI verdict.
- **Write gate**: the two-phase approval (Principle II) governs every library mutation.
- **Capacity reporting**: the index shows `## cap pressure` at ≥90% of cap; the agent proactively proposes merge or eviction.
- **Index order**: alphabetical within a scope — never by call count or recency — so the index stays a stable, diff-friendly match table and `record_skill_run` causes no phantom churn.
- **Storage layout**: global under `$MCP_SKILLS_HOME` (default `~/.mcp-skills`), project under `<projectRoot>/.mcp-skills`; each root is self-contained (proposals / archive / audit do not cross scopes).
- **Transport**: stdio, `/sse` (SSE), and `/mcp` (Streamable HTTP) are served from one codebase; authentication is optional via `MCP_SKILLS_HTTP_TOKEN` (Bearer), and `GET /health` is unauthenticated for the container HEALTHCHECK.
- **Backend selection**: `local` (LocalFS) for stdio / local mode; `sqlite` (WAL, single file) for center / multi-machine shared mode.

## Governance

- This constitution supersedes all other practices for the principles above; runtime development guidance lives in the skill templates and the server instructions, not here.
- **Amendment**: this file is amended via `/speckit.constitution`; every amendment is recorded in a SYNC IMPACT REPORT and the version is bumped per the policy below. The SYNC IMPACT REPORT is scratch material for human review and MUST be removed before committing.
- **Versioning** (semver): MAJOR = backward-incompatible governance or principle removals/redefinitions; MINOR = a new principle/section or materially expanded guidance; PATCH = clarifications, wording, and typo fixes.
- **Compliance review**: every write and every new skill must verify compliance with these principles; the two-phase audit chain (permanently retained proposal `reason` + `diff`) enables user spot-checks, and every `apply` / `discard` / `prune` operation is fully recorded in `audit.jsonl`.

**Version**: 1.0.0 | **Ratified**: 2026-11-29 | **Last Amended**: 2026-11-29
