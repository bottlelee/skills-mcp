# Contracts: MCP Tools

**Feature**: `001-skills-mcp-server` · **Server name**: `skills`
**Section reference**: `docs/design.md` §4.3. The authoritative contract for every tool.

## Universal conventions

- **Result shape (fixed)**: each tool returns a single `TextContent` whose body is a JSON
  object. Success → `{ "ok": true, ... }`; failure → `{ "ok": false, "error": "<CODE>", "message": "..." }`
  **and** the MCP tool result `isError` flag set to `true`.
- **Write tools** carry an optional `session` (agent session id, recorded in audit).
- **User input is required** for `apply_skill_change` / `discard_proposal` — the user must have
  seen the diff and consented first.
- **No tool writes to `skills/` directly**; all mutations go through `propose` → consent → `apply`.

---

## `search_skills(query?, scope?, tags?)` — READ

Search existing skills (dedupe before create/update; precise index filter).

| Param | Type | Required | Description |
|---|---|---|---|
| `query` | string | no | Case-insensitive **substring** match over `name` + `description` + `tags` (FR-009) |
| `scope` | `global` \| `project` | no | Restrict to one scope |
| `tags` | string[] | no | Exact multi-value filter — **all** must match |

**Returns** `[{ scope, name, description, version, tags, runs: {total, success, last_run}, updated, uri }]`
(uri = `skills://skill/<scope>/<name>`). All-params-empty returns the full scope set.

---

## `propose_skill_change(action, scope, skill_id?, content?, reason, target_version?, target_scope?, session?)` — WRITE

Propose one write (validate + diff + hash; **writes nothing**). FR-004 / FR-005.

| Param | Type | Required | Description |
|---|---|---|---|
| `action` | `create` \| `update` \| `rollback` \| `delete` \| `move` \| `restore` | yes | — |
| `scope` | `global` \| `project` | yes | Target scope |
| `skill_id` | string | per action | create: new slug; else current slug |
| `content` | markdown | per action | create/update: full new text; else omitted |
| `reason` | string | yes (all) | Written to history + audit; empty → rejected |
| `target_version` | int | rollback | Version to roll back to (pruned → `VERSION_NOT_FOUND`) |
| `target_scope` | `global` \| `project` | move | Destination scope |
| `session` | string | no | Audit session id |

### Action-specific requirements
| action | requirements |
|---|---|
| `create` | `content` + `skill_id` (new slug) required; skill must **not** already exist in scope |
| `update` | `content` required; name still must equal slug |
| `rollback` | `target_version` required; content auto-taken from history |
| `delete` | no content; soft-delete (archive) |
| `move` | `target_scope` required; no new version; rewrites frontmatter `scope` (URI changes) |
| `restore` | restore an archived skill to original scope; mints a new version; target must be absent |

### Flow
validate (§7) → **capacity check** (create/restore/move target scope cap → `CAP_REACHED`) →
dedupe (`merge_candidates` for create) → generate diff + hash → write proposal file. **No skill file modified.**

**Returns** `{ ok, proposal_id, uri, diff, warnings, merge_candidates, expires_at, next }`
- `merge_candidates`: `[{ scope, name, relation: duplicate\|subcase\|related, evidence, suggestion }]`
  (empty array when none; required on create).
- `next`: guidance to show the diff + merge candidates to the user and call `apply_skill_change`.

---

## `apply_skill_change(proposal_id, session?)` — WRITE (GATED)

Apply **only after** the user has seen the full diff and explicitly consented. FR-004 / FR-005.

| Param | Type | Required | Description |
|---|---|---|---|
| `proposal_id` | string | yes | From `propose_skill_change` |
| `session` | string | no | Audit session id |

### Preconditions (fail otherwise)
- status == `pending` and not expired (`PROPOSAL_EXPIRED` / `PROPOSAL_NOT_PENDING`);
- update/rollback/delete: current content hash == `base_sha256` else `PROPOSAL_STALE`;
- create/move/restore: target slug must **not** exist else `PROPOSAL_STALE`;
- create/move/restore: target scope not at cap (`CAP_REACHED`) — the proposal stays `pending`
  so it can apply after an eviction.

### On success
Write `skill.md` + `history.jsonl` + `versions/` + prune + regenerate index + audit;
sibling pending proposals for the same skill → `invalidated`; emit `notifications/resources/updated`.

**Returns** `{ ok, scope, skill_id, version, invalidated: [...] }`.

> **First defense layer**: `apply_skill_change` must be configured for **user tool approval**
> on the client (Claude Code `permissions` / Qwen Code `mcp__skills__apply_skill_change`).

---

## `discard_proposal(proposal_id, reason?, session?)` — WRITE

User rejects or the agent declines. status → `discarded`; audit written.

## `list_proposals(scope?)` — READ

`[{ id, action, scope, skill_id, created, expires, status, reason }]` (scope optional).
Full diff is **not** returned here — read `skills://proposal/<id>` for it.

## `record_skill_run(scope, skill_id, outcome, notes?, session?)` — WRITE

Record one execution outcome (FR-006 / FR-007).

| Param | Type | Required | Description |
|---|---|---|---|
| `scope` | `global` \| `project` | yes | — |
| `skill_id` | string | yes | — |
| `outcome` | `success` \| `failure` \| `partial` | yes | — |
| `notes` | string | no | Deviation observations (update-decision input) |
| `session` | string | no | Audit session id |

append to `runs.jsonl` (ring buffer). **Returns** `{ ok, stats: {total, success, failure, partial, last_run}, recent: [≤3 runs] }`.

---

## Error codes

| Code | Meaning |
|---|---|
| `SCOPE_DISABLED` | project scope not configured (`MCP_SKILLS_PROJECT` / `MCP_SKILLS_PROJECT_SLUG`) |
| `SKILL_NOT_FOUND` / `PROPOSAL_NOT_FOUND` | target does not exist |
| `INVALID_SLUG` / `VALIDATION_ERROR` | naming / format validation failed |
| `NO_CHANGE` | proposed content identical to current; no proposal created |
| `PROPOSAL_EXPIRED` / `PROPOSAL_NOT_PENDING` | proposal expired or already terminal |
| `PROPOSAL_STALE` | skill changed since propose (hash mismatch), or create/move target slug exists |
| `VERSION_NOT_FOUND` | rollback target pruned beyond retention |
| `CAP_REACHED` | target scope active-skill count at cap; body includes `scope, count, cap, eviction_candidates, next` |

## Capacity error body (FR-010 / §3.10)
```json
{ "ok": false, "error": "CAP_REACHED", "message": "...",
  "scope": "global", "count": 50, "cap": 50,
  "eviction_candidates": [ { "name", "uri", "signal", "runs", "last_run", "created", "updated" } ],
  "next": "...guidance..." }
```
`eviction_candidates` signals (priority `never_run > stale > failing`), capped at 10.
