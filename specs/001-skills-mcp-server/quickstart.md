# Quickstart: Skills MCP Server — Validation Guide

**Feature**: `001-skills-mcp-server`
**Purpose**: Prove the feature works end-to-end. This is a **validation/run guide**, not an
implementation spec — see `data-model.md`, `contracts/`, and `tasks.md` for the details.

---

## Prerequisites

- Python 3.10+ (runtime 3.14.10 in `.venv`).
- Local install: `pip install -e ".[test]"` (deps: `mcp==1.30.0`, `pyyaml`, `uvicorn`, `starlette`; test: `pytest`, `httpx`).
- Container install (delivery gate): build the image with the `Dockerfile` (M6 — see below).
- `podman` available for the container test gate.

## Status / Open gaps

The service, both backends, server assembly, and HTTP transport are implemented. **The test
suite, `Dockerfile`, and `Makefile` are not yet built.** Until they exist:
- The **container test gate** (`make test`) cannot run — it is the constitution delivery gate.
- Validation must fall back to a **manual stdio/local smoke test** (below).

---

## Scenario A — Container delivery gate (primary)

Once `Dockerfile` + `Makefile` + `tests/` exist (M6/M7):

```bash
make test
# ≙ podman build --format docker -t mcp-skills . \
#     && podman run --rm --entrypoint python3 mcp-skills -m pytest -q tests
```

**Expected**: all-green. Coverage must include:
- **unit** (dual-backend parametrized): slug/validate, secret scan, diff, merge relation,
  prune/TTL, hash-staleness, eviction classification.
- **integration** (dual-backend): propose→apply loop, runs + stats, capacity `CAP_REACHED`,
  concurrent-edit staleness, archive/restore, move.
- **e2e** (container): real `uvicorn` over real ports, real SDK client exercising `/mcp` **and**
  `/sse`: read `skills://index` → `propose_skill_change` → `apply_skill_change` → version +1 →
  index updated. Transport is never mocked.

---

## Scenario B — Manual local smoke test (fallback, pre-container)

Run against the `local` backend with a temp home; exercise the full loop.

```bash
export MCP_SKILLS_HOME=$(mktemp -d)
export MCP_SKILLS_PROJECT=$(mktemp -d)
.venv/bin/python -m mcp_skills stdio
```

In a client (or a small SDK script) with the stdio server attached:

1. **Discover** — `resources/read` `skills://index`.
   *Expected*: lightweight table (name/description/tags/ver/runs), **no full text**.
2. **Match & load** — `resources/read` `skills://skill/project/<name>` (e.g. the seed `boxer`).
   *Expected*: full canonical Markdown; then `.../history` and `.../version/<n>`.
3. **Record a run** — `record_skill_run(scope=project, skill_id=boxer, outcome=success, notes="ok")`.
   *Expected*: `{ ok, stats:{total:1,success:1,...}, recent:[...] }`.
4. **Propose an update** — `propose_skill_change(action=update, scope=project, skill_id=boxer, content=<modified>, reason="…")`.
   *Expected*: `{ ok, proposal_id, diff, warnings, merge_candidates, expires_at, next }`; **no file changed**.
5. **Verify no write** — read `skills://skill/project/boxer`.
   *Expected*: unchanged (FR-005).
6. **Apply** (only after reviewing the diff) — `apply_skill_change(proposal_id, session="smoke")`.
   *Expected*: `{ ok, scope, skill_id, version: <N+1>, invalidated:[] }`; history gained a version.
7. **Capacity** — set `MCP_SKILLS_MAX_SKILLS_PER_SCOPE=1`, propose another `create`.
   *Expected*: `{ ok:false, error:"CAP_REACHED", ...eviction_candidates }`.
8. **Secret scan** — propose content containing `sk-<16+ chars>`.
   *Expected*: `warnings` includes a potential-secret entry; user must confirm before apply.

**Also validate**: `skills://template` returns the skeleton; `search_skills` filters by
`query`/`scope`/`tags` (see `contracts/mcp-tools.md`); `discard_proposal` rejects a proposal.

---

## Scenario C — HTTP center mode (once built)

```bash
export MCP_SKILLS_STORE=sqlite MCP_SKILLS_DATA=/tmp/s.db MCP_SKILLS_PROJECT_SLUG=proj \
       MCP_SKILLS_HTTP_TOKEN=secret
.venv/bin/python -m mcp_skills http        # serves /sse + /mcp on :9527
curl -s http://127.0.0.1:9527/health       # → {"status":"ok"} (no auth)
```

Access via `http://127.0.0.1:9527/mcp` with `Authorization: Bearer secret`. End-to-end flow
mirrors Scenario B but over Streamable HTTP; the same flow should also work over `/sse`.

---

## Expected outcomes checklist

- [ ] Index is lightweight on discovery; full text only on explicit `read` (FR-001/SC-001).
- [ ] Every write requires `propose` → diff → consent → `apply`; nothing writes without consent (FR-005/SC-002).
- [ ] A change after a proposal fails with `PROPOSAL_STALE` (concurrency).
- [ ] Runs produce stats; a single failure is not an update trigger (FR-007).
- [ ] Capacity enforced at propose + apply; eviction candidates surfaced as evidence (FR-010/SC-005).
- [ ] Removal is a reversible archive, never a hard delete (FR-012/SC-006).
- [ ] Secrets block silent apply (FR-016/SC-007).
- [ ] Container gate `make test` is all-green (SC-008 / Principle I).
