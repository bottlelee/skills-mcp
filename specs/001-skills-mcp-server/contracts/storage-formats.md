# Contracts: Storage Formats

**Feature**: `001-skills-mcp-server` · **Section reference**: `docs/design.md` §3.
Pure-text storage (Markdown + JSONL) — git-friendly, human-readable, diffable. Same logical
model across the `local` (LocalFS) and `sqlite` (WAL) backends; this documents the on-disk
canonical forms (local mode is the reference layout).

---

## Local layout

```
$MCP_SKILLS_HOME/                      # global scope (default ~/.mcp-skills)
├── index.md                           # auto-generated (materialized, local only)
├── skills/
│   └── <slug>/
│       ├── skill.md                   # current version (canonical frontmatter + body)
│       ├── history.jsonl              # version metadata, keep last N (default 10)
│       ├── versions/
│       │   └── v<N>.md                # full text of each version, keep last N
│       ├── runs.jsonl                 # execution records, ring buffer (default 200)
│       └── .lock                      # flock (per-skill read-validate-write)
├── proposals/
│   └── <proposal_id>.json             # pending / terminal proposals
├── archive/
│   └── <slug>__<YYYYMMDD-HHMMSS>/      # archived skill (whole dir moved in)
│       ├── skill.md
│       └── _meta.json                 # { history, runs, versions }
└── audit.jsonl                        # all write operations
.lock                                  # scope-level lock (index rewrite + audit append)

<projectRoot>/.mcp-skills/             # project scope (identical structure)
```

- Directories auto-created on server start; empty `index.md` materialized per enabled scope.
- `MCP_SKILLS_PROJECT` unset → project scope disabled (`SCOPE_DISABLED`).
- Each scope root is self-contained (proposals / archive / audit do not cross scopes).
- Timestamps are **UTC ISO-8601**.

---

## `skill.md` (canonical)

```markdown
---
scope: project
version: 3
created: 2026-11-01T00:00:00+00:00
updated: 2026-11-29T10:00:00+00:00
name: db-migration-check
description: DB schema 遷移前的必做檢查清單（備份、回滾腳本、鎖表窗口）
tags: [database, migration, checklist]
---

## 適用場景
...

## 前置條件
...

## 步驟
1. ...

## 常見陷阱 / 例外處理
...

## 禁止事項
...

## 附件腳本（選用）
### stage-1
```bash
...
```
```

- **Order** (fixed, `FM_ORDER`): `scope, version, created, updated, name, description, tags`.
- **Server-owned** (`scope, version, created, updated`) rewritten every write (agent values ignored).
- **Agent-owned** (`name, description, tags`) + body come from the proposal.
- `name == slug`; `description` is the primary matching signal; execution stats **not** stored inline.
- Body size: warn > 20 KB, reject > 50 KB.

---

## `history.jsonl` (append-only)

```json
{"version":3,"ts":"2026-11-29T10:00:00+00:00","action":"update","reason":"補充回滾步驟","source":"agent","session":"s-123","prev_sha256":"…","content_sha256":"…"}
```
Fields: `version, ts, action, reason, source, session, prev_sha256, content_sha256`.

## `runs.jsonl` (append-only, ring buffer)

```json
{"ts":"2026-11-29T09:12:00+00:00","outcome":"failure","notes":"步驟 3 備份命令超時","session":"s-123"}
```
Fields: `ts, outcome, notes, session`. Kept as last N lines.

## `proposals/<id>.json`

```json
{
  "id": "prop-20261129-101203-ab12cd",
  "status": "pending",
  "created": "2026-11-29T10:12:03+00:00",
  "expires": "2026-11-30T10:12:03+00:00",
  "action": "update",
  "scope": "project",
  "skill_id": "db-migration-check",
  "reason": "兩次失敗都在步驟 3 備份超時",
  "session": "s-123",
  "base_sha256": "…",
  "content_sha256": "…",
  "content": "<canonical markdown>",
  "diff": "<unified diff>",
  "warnings": ["potential secret detected: sk-…"],
  "applied_at": null,
  "target_scope": null
}
```
Fields: `id, status, created, expires, action, scope, skill_id, reason, session,
base_sha256, content_sha256, content, diff, warnings, applied_at, target_scope`.
`delete`/`restore` may omit `content`; `_archive_key` for delete/restore.

## `audit.jsonl` (append-only)

```json
{"ts":"…","op":"apply","action":"update","proposal_id":"…","scope":"project","skill_id":"db-migration-check","new_version":4,"reason":"…","session":"s-123","invalidated":["prop-…"]}
```
`op ∈ {apply, discard, prune}`; `action ∈ {create, update, rollback, delete, move, restore}` (null on discard/prune).

---

## SQLite backend (center / multi-machine mode)

Single file + WAL (multi-read / single-writer). Content stored as plain TEXT.

```sql
skills    (scope, skill_id, content, version, created, updated, PRIMARY KEY(scope, skill_id))
versions  (scope, skill_id, version, ts, action, reason, source, session,
           prev_sha256, content_sha256, content, PRIMARY KEY(scope, skill_id, version))
runs      (scope, skill_id, ts, outcome, notes, session)
proposals (id, status, created, expires, action, scope, skill_id, reason, session,
           base_sha256, content_sha256, content, diff, warnings_json, applied_at,
           target_scope, extra_json, PRIMARY KEY(id))
audit     (ts, op, action, proposal_id, scope, skill_id, new_version, reason, session, invalidated_json)
archived  (scope, key, skill_id, created_at, content, version, created, updated,
           history_json, runs_json, versions_json, PRIMARY KEY(scope, key))
```
- Per-thread connections (`threading.local`); `busy_timeout=30000`; `journal_mode=WAL`.
- Center mode identifies project scope by slug (`MCP_SKILLS_PROJECT_SLUG`), not a host path.
