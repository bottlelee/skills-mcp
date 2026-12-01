# Data Model: Skills MCP Server

**Feature**: `001-skills-mcp-server`
**Basis**: Key Entities in `spec.md` + `docs/design.md` §3. The domain model is the same
across both backends; only the storage primitive differs.

Domain objects are keyed by `(scope, skill_id)`. `scope ∈ {global, project}`. Content is
always **canonical text** (canonical Markdown / JSONL), so the store is diffable and
git-friendly.

---

## 1. Entity: Skill

A reusable piece of procedural knowledge (SOP). One active Skill per `(scope, skill_id)`.

| Field | Type | Owner | Notes |
|---|---|---|---|
| `skill_id` (slug) | string | — | Primary key (with scope); `^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$`; must equal frontmatter `name` |
| `name` | string | agent | Frontmatter; must equal `skill_id` |
| `description` | string | agent | One-line; **primary matching signal** (FR-001/SC-001) |
| `tags` | string[] | agent | Frontmatter; used for matching/filtering (FR-009) |
| `scope` | `global` \| `project` | server | Rewritten every write to the target scope |
| `version` | int | server | 1 on create; monotonic increment on update/rollback/restore |
| `created` | ISO-8601 UTC | server | Set at create; immutable thereafter |
| `updated` | ISO-8601 UTC | server | Rewritten on every apply |
| `content` | canonical Markdown | — | `skill.md` = frontmatter + body |
| `stats` | derived | — | `{total, success, failure, partial, last_run}` computed from `runs`, **not stored inline** |

**Canonical frontmatter order** (`skill.FM_ORDER`): `scope, version, created, updated, name, description, tags`.
Server-owned keys are rewritten (agent values ignored); hash/diff compute over canonical bytes.

**Body sections** (from `templates/skill.md`): `## 適用場景`, `## 前置條件`, `## 步驟`,
`## 常見陷阱 / 例外處理`, `## 禁止事項`, optional `## 附件腳本` (data-processing scripts, §3.11).

### Validation rules
- `slug` must match the regex; path resolved inside scope root (no traversal).
- `name == slug`; `scope` param authoritative; `description` and `tags` required on create/update.
- Body size: warn > 20 KB, **reject > 50 KB** (`BODY_WARN_BYTES`/`BODY_REJECT_BYTES`, fixed).
- Missing `適用場景`/`步驟` sections → warning (non-blocking).
- Secret heuristics → warning (see §4).
- No `rename` action (rename = delete + create).

---

## 2. Entity: Version

A point-in-time snapshot recorded in `history.jsonl` and materialized as `versions/v<N>.md`.

| Field | Type | Notes |
|---|---|---|
| `version` | int | Monotonic; new version minted on update/rollback/restore |
| `ts` | ISO-8601 UTC | When the version was created |
| `action` | `create` \| `update` \| `rollback` \| `restore` | Record-level action |
| `reason` | string | Why the change was made (from proposal) |
| `source` | string | Currently always `agent` (extension point) |
| `session` | string | Agent session id |
| `prev_sha256` | hex | Hash of the previous version's canonical bytes |
| `content_sha256` | hex | Hash of this version's canonical bytes |
| `content` | canonical Markdown | Stored in `versions/v<N>.md` (and in history for local) |

**Retention**: `MCP_SKILLS_HISTORY_LIMIT` (default 10), FIFO prune; prune writes audit.
Over-retained versions are recoverable only if the user `git`s the `skills/` directory.

### State transition (skill version numbering)
```
create → v1
update → v2, v3, ...   (bump by +1)
rollback → new version minted from target body (history preserved)
restore → max(existing, archived) + 1
```

---

## 3. Entity: Run

An execution record in `runs.jsonl` (append-only, ring buffer).

| Field | Type | Notes |
|---|---|---|
| `ts` | ISO-8601 UTC | Execution time |
| `outcome` | `success` \| `failure` \| `partial` | Required |
| `notes` | string | Deviation observations (agent's update-decision input) |
| `session` | string | Agent session id |

**Retention**: `MCP_SKILLS_RUNS_LIMIT` (default 200), ring buffer (local: keep last N lines;
sqlite: `DELETE` keep last N). **Observation behavior identical across backends.**

**Derived statistics** (computed on read, never stored inline):
`{total, success, failure, partial, last_run}`.

**FR-007 semantics** (evidence, not verdict): a single one-off failure is **not** an update
reason; repeated same-direction deviations are evidence the agent may act on.

---

## 4. Entity: Proposal

A pending, un-applied change stored in `proposals/<id>.json` (local) / `proposals` table (sqlite).

| Field | Type | Notes |
|---|---|---|
| `id` | string | `prop-<YYYYMMDD-HHMMSS>-<hex>` |
| `status` | state (below) | pending / applied / discarded / expired / invalidated |
| `created` | ISO-8601 UTC | — |
| `expires` | ISO-8601 UTC | TTL (default 24h); `expired` is a **lazy** state (evaluated on read/apply/propose) |
| `action` | `create` \| `update` \| `rollback` \| `delete` \| `move` \| `restore` | — |
| `scope` | `global` \| `project` | — |
| `skill_id` | string | Target skill |
| `reason` | string | Required for all actions (audit history) |
| `session` | string | Agent session id |
| `base_sha256` | hex | Hash of current content at propose time (stale check) |
| `content_sha256` | hex | Hash of proposed content |
| `content` | canonical Markdown \| null | Materialized at propose (`delete`/`restore` may be null) |
| `diff` | unified diff | For review |
| `warnings` | string[] | Secrets, merge guidance, size, etc. |
| `validation` | object \| absent | Pre-apply validation-gate assessment for update proposals (FR-007) |
| `target_scope` | string \| null | For `move` |
| `applied_at` | ISO-8601 UTC \| null | — |
| `_archive_key` | string \| absent | Internal: archive key for delete/restore |

Multiple proposals may be pending for one skill; **applying one invalidates the others** for the
same skill (returned in the apply response as `invalidated`).

### Proposal state machine
```
                    ┌───────────────┐
        propose ──▶ │    pending    │
                    └──────┬────────┘
             ┌─────────────┼──────────────┬─────────────────┐
          apply        discard         TTL expired         skill changed /
             │            │               │                 target exists
             ▼            ▼               ▼                 ▼
        applied     discarded         expired         invalidated
```
- `expired` is lazy: flagged when `now > expires` on read/apply/propose (no daemon).
- Terminal proposals are GC'd after `MCP_SKILLS_PROPOSAL_KEEP_DAYS` (default 14); GC writes `op=prune`.

---

## 5. Entity: Index

An auto-generated, lightweight listing across scopes. **Single source of truth; never hand-maintained** (FR-019).

Rendered as Markdown (`index.md` materialized in local mode; `skills://index` resource in both modes).

| Column | Source |
|---|---|
| skill name | frontmatter |
| description | frontmatter (matching signal) |
| ver | current version |
| tags | frontmatter |
| runs ok/total | derived stats |
| updated | frontmatter |
| read | `skills://skill/<scope>/<name>` URI |

**Ordering**: alphabetical within scope (never by call count/recency) → stable, diff-friendly match table.

**Capacity section** (`> capacity:` header + `## cap pressure` at ≥90% of cap): lists
`eviction_candidates` as evidence.

**Pending proposals section**: lists pending (and lazily-expired) proposals.

---

## 6. Entity: Audit

Append-only log of every write in `audit.jsonl` / `audit` table (FR-018).

| Field | Type | Notes |
|---|---|---|
| `ts` | ISO-8601 UTC | — |
| `op` | `apply` \| `discard` \| `prune` | — |
| `action` | create/update/rollback/delete/move/restore \| null | Required on `apply`; null on discard/prune |
| `proposal_id` | string | Proposal reference |
| `scope`, `skill_id` | string | — |
| `new_version` | int \| null | — |
| `reason` | string | Permanently retained for user spot-checks |
| `session` | string | — |
| `invalidated` | string[] | Sibling proposals invalidated by this apply |

---

## 7. Relationships

```
Scope
  └─ Skill (scope, skill_id)
        ├─◀ 1:N ─ Version (history.jsonl + versions/v<N>.md)
        ├─◀ 1:N ─ Run (runs.jsonl)
        ├─◀ 1:N ─ Proposal (pending changes)
        └─ stats  ─ computed from Runs
  └─ Archive (soft-deleted Skill; restore mints a new Version)

Proposal ──(reference)──▶ Audit (op=apply)
Proposal.status transitions invalidate sibling Proposals for the same Skill
```

Scope separation: `global` and `project` are independent stores; same name coexists.
Local mode = independent directories; sqlite mode = `(scope, skill_id)` composite keys in one file.
Proposals / archive / audit do **not** cross scopes.

---

## 8. Key invariants

1. **Canonical bytes** are the hash/diff baseline; server-owned frontmatter is rewritten every write.
2. **Append-only** `history`/`audit`/`runs`; writes are temp-file + atomic rename.
3. **Index is generated**, not stored by the agent.
4. **Two-phase**: a proposal carries `base_sha256`/`content_sha256`; apply fails with
   `PROPOSAL_STALE` if the skill changed since propose.
5. **Capacity** enforced at propose and apply; `eviction_candidates` are evidence only.
