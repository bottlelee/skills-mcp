# Contracts: Transport & Deployment

**Feature**: `001-skills-mcp-server` · **Section reference**: `docs/design.md` §4.5 / §10.
One codebase, three entry modes. **stdio and http are separate processes**; the http process
serves `/sse` and `/mcp` together via a single ASGI path-dispatch layer (`web.py`).

---

## Entry modes

| Mode | Entry | Scenario |
|---|---|---|
| stdio | `python -m mcp_skills stdio` | Local agent; client launches the process directly |
| SSE (legacy) | `/sse` (+ `/messages/`) | Older HTTP clients |
| Streamable HTTP | `/mcp` | **Recommended**; multi-agent concurrent access to a center server |

## HTTP routing (`web.py` single dispatcher)

```
GET  /health         → {"status":"ok"}           (no auth; container HEALTHCHECK)
POST /sse, /messages/ → SDK SSE transport         (Bearer if MCP_SKILLS_HTTP_TOKEN set)
POST /mcp             → SDK Streamable HTTP       (Bearer if MCP_SKILLS_HTTP_TOKEN set)
else                  → 404 {"detail":"not found"}
```

- Path dispatch (not dual Starlette mount) avoids first-match-wins on the same path.
- Streamable HTTP session manager runs inside the app lifespan; the dispatcher forwards the
  server lifespan and uvicorn runs with `lifespan="on"` (auto mode swallows handshake errors).
- `host=0.0.0.0`; `port = MCP_SKILLS_HTTP_PORT` (default **9527**).

## Authentication (optional)

- `MCP_SKILLS_HTTP_TOKEN` unset → no auth on any endpoint.
- Set → `/sse`, `/messages/`, `/mcp` require `Authorization: Bearer <token>`; `GET /health`
  stays unauthenticated (container HEALTHCHECK). Accepts `Bearer <token>` or raw token.
- SDK for `host=127.0.0.1` enables DNS-rebinding protection by default; center deployments
  (non-localhost clients) pass `TransportSecuritySettings(enable_dns_rebinding_protection=False)`.

## Config (environment variables)

| Var | Default | Purpose |
|---|---|---|
| `MCP_SKILLS_STORE` | `local` | Backend: `local` (stdio/local) / `sqlite` (center) |
| `MCP_SKILLS_HOME` | `~/.mcp-skills` | local: global scope root |
| `MCP_SKILLS_PROJECT` | unset | local: project root path (unset → project scope disabled) |
| `MCP_SKILLS_DATA` | `~/.mcp-skills/skills.db` | sqlite: db file path |
| `MCP_SKILLS_PROJECT_SLUG` | unset | sqlite: project slug (unset → project disabled) |
| `MCP_SKILLS_HISTORY_LIMIT` | `10` | versions kept per skill |
| `MCP_SKILLS_PROPOSAL_TTL_HOURS` | `24` | proposal TTL |
| `MCP_SKILLS_PROPOSAL_KEEP_DAYS` | `14` | terminal-proposal GC retention |
| `MCP_SKILLS_RUNS_LIMIT` | `200` | runs kept per skill |
| `MCP_SKILLS_MAX_SKILLS_PER_SCOPE` | `50` | active-skill cap per scope (`0` = unlimited) |
| `MCP_SKILLS_STALE_DAYS` | `90` | `stale` signal threshold |
| `MCP_SKILLS_ARCHIVE_KEEP_DAYS` | `180` | archive GC retention (`0` = unlimited) |
| `MCP_SKILLS_HTTP_PORT` | `9527` | HTTP listen port |
| `MCP_SKILLS_HTTP_TOKEN` | unset | optional Bearer token |

## Client configuration examples

```jsonc
// Local stdio (one client config per project)
{ "mcpServers": { "skills": {
    "command": "python", "args": ["-m", "mcp_skills", "stdio"],
    "env": { "MCP_SKILLS_PROJECT": "/path/to/your-project" } } }
}

// Center HTTP (multi-machine; prefer /mcp)
{ "mcpServers": { "skills": {
    "url": "http://skills-host:9527/mcp",
    "headers": { "Authorization": "Bearer YOUR_HTTP_TOKEN" } } }
}
```

## Container deployment (podman)

- `make test` = build image (`ARG BASE_IMAGE=python:3.12-slim`, offline vendor wheels) and run
  `pytest tests` inside it. **Green is the delivery / CI verdict** (Constitution Principle I).
- `podman build --format docker -t mcp-skills .` (OCI silently drops HEALTHCHECK on podman 6.2.0).
- Run: `podman run -d --name skills -p 9527:9527 -v skills-data:/data -e MCP_SKILLS_HTTP_TOKEN=*** mcp-skills`.
- Non-root; `VOLUME ["/data"]`; default HTTP center mode (`/sse` + `/mcp` + `/health`).
- WAL backup: checkpoint (`PRAGMA wal_checkpoint(TRUNCATE)`) or copy `.db` + `-wal` + `-shm`.
