# AGENTS.md

Instructions for OpenCode sessions working in this repo.

## What this repo is

**mcp-skills** — a reusable procedural-knowledge (SOP) library exposed as an MCP
server (Python / FastMCP; stdio + HTTP transports, `local` and `sqlite` storage
backends). It is an application: dependencies, tests, and a container delivery
gate all exist here.

The product contract — env vars, tool/resource surface, storage layout, project
tree — lives in **README.md**. Read it instead of guessing; this file only covers
how to work here safely.

System-level context — component responsibilities, boundary rules, and existing
reusable infrastructure — lives in **ARCHITECTURE.md**, the living architecture
map; consult it before designing, so work reuses rather than rebuilds.

## Commands

- Install for dev: `pip install -e ".[test]"` (into `.venv`).
- Fast iteration: `.venv/bin/python -m pytest -q tests`.
- **Delivery verdict: `make test`** — builds the podman image and runs the full
  suite inside it (Constitution Principle I). A feature counts as delivered only
  when `make test` is green; a host-side run is iteration, not delivery.
- Run the server: `python -m mcp_skills stdio` or `http` (see README "Entry modes").

## Tests

`tests/unit` and `tests/integration` are parametrized over **both** storage
backends — a change green on only one backend is incomplete. `tests/e2e` starts
real uvicorn servers and drives `/mcp` + `/sse` with the real MCP SDK client;
the transport is never mocked.

## Spec Kit workflow

This repo is developed through Spec Kit. Canonical cycle, with human review gates
between phases:

```
/speckit.specify  → (approve spec)  → /speckit.plan  → (approve plan)  →
/speckit.tasks    → /speckit.implement
```

- Command definitions: `.opencode/commands/speckit-*.md` — the source of truth
  for the process. Prefer running these over hand-writing spec/plan/tasks files.
- Feature artifacts live in `specs/<NNN-name>/`, numbered sequentially
  (e.g., `003-boxer-hardening/`).
- Governance: `.specify/memory/constitution.md` — non-negotiable rules; amend only
  via `/speckit.constitution`. Principle I is the container gate above.

Automated variant of the cycle: the `speckit-hyperdrive` skill orchestrates the
whole pipeline with adversarial validation. Its rules are self-contained — load
them on demand from skills MCP resource
`skills://skill/global/speckit-hyperdrive`; nothing is duplicated here.

## Gotchas

- `.specify/init-options.json`: features are created **in place** (`here: true`),
  numbered **sequentially**, use the **python** scripts (`script: py`), and
  symlinks are **disabled**. Don't fight these.
- `skills/` at repo root holds markdown copies (skills-MCP frontmatter) of the
  speckit-* workflow skills — they are not the live store; skill content is
  managed through the skills MCP two-phase propose → apply flow. Constitution
  Principle II's no-direct-edit ban binds the live library in the MCP store, not
  these mirrors: they are maintained like any repo file, via git commits.
- The host `.venv` interpreter and the delivery image's Python can differ (today:
  3.14 on host vs `python:3.12-slim` via `BASE_IMAGE`). Version-skew failures
  are iteration noise — only the container run of `make test` is proof.
