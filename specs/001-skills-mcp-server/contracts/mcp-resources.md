# Contracts: MCP Resources

**Feature**: `001-skills-mcp-server` · **Server name**: `skills`
**Section reference**: `docs/design.md` §4.2. All resources are **read-only**, `text/markdown`
(or JSON for proposal detail). `resources/list` returns only the URI directory with
title/description metadata — never full text (FR-001 / "first接入只返回 index 目錄").

Every URI is scoped with an explicit `<scope>` and carries no shadowing rules; the same name
may exist in both scopes.

---

## Resource table

| URI | Description | Notes |
|---|---|---|
| `skills://index` | Two-scope merged lightweight index (name, description, tags, ver, runs ok/total, updated, cap) | Read first at task start; no full skill text |
| `skills://template` | New-skill skeleton (frontmatter + fixed sections) | Copy, then go through two-phase propose/apply |
| `skills://skill/<scope>/<name>` | Current full skill text (frontmatter + body) | FR-002 |
| `skills://skill/<scope>/<name>/history` | Version list table (`version \| ts \| action \| reason \| source \| session`) | FR-002 |
| `skills://skill/<scope>/<name>/version/<n>` | Full text of a specific version | FR-002 |
| `skills://proposal/<id>` | Proposal detail (`action`, `reason`, `diff`, `warnings`, `expires`, `validation`) | FR-004 |

### Examples

```text
skills://index
skills://template
skills://skill/global/code-review-flow
skills://skill/project/db-migration-check/history
skills://skill/project/db-migration-check/version/3
skills://proposal/prop-20261129-101203-ab12cd
```

## Constraints

- `resources/list` returns the directory metadata only — the agent must `read` a URI to get
  full content (FR-001: discovery must not load full text).
- Scope is mandatory in the path; there is no default scope and no cross-scope shadowing.
- All resources are read-only; writing goes exclusively through the two-phase tools
  (see `contracts/mcp-tools.md`).
- `version/<n>` returns `VERSION_NOT_FOUND` when that version was pruned beyond the retention limit.
