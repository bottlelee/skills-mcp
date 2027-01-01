# mcp-skills

A reusable procedural-knowledge (SOP) library exposed as an **MCP server**. It forms a
closed loop for agents:

```
discover (index) → load on demand (skill full text) → execute → review (record runs) → evolve (update existing /沉淀 new)
```

The server is a disciplined store, **not** an autonomous editor: it owns hard constraints
(storage, validation, hashing, capacity caps, quality evidence) and **never** auto-archives
or auto-updates. The agent judges which skill matches a task; the **user approves every
write**.

## Two scopes

| Scope    | Meaning              | Where it lives (local backend)            |
|----------|----------------------|-------------------------------------------|
| `global` | cross-project        | `$MCP_SKILLS_HOME` (default `~/.mcp-skills`) |
| `project`| current project only | `<projectRoot>/` when `MCP_SKILLS_PROJECT` set |

The same skill name may coexist independently in each scope. Scope is always explicit in URIs
and tool parameters — there is no default scope and no cross-scope shadowing.

## The two-phase write flow (mandatory)

Every mutation (`create` / `update` / `rollback` / `delete` / `move` / `restore`) goes through
**`propose` → show the full diff → explicit user consent → `apply`**. The server never edits
`skills/` directly, and `apply_skill_change` is the client-side tool-approval gate.

```
propose_skill_change(action, scope, skill_id, content, reason, …)
   ──▶ { ok, proposal_id, diff, warnings, merge_candidates, expires_at, next }
        (writes NOTHING; computes a unified diff + base/content sha256)

   [ human reviews the diff ]

apply_skill_change(proposal_id)
   ──▶ { ok, scope, skill_id, version, invalidated }
        (bumps version, appends history/audit, regenerates the index)
```

A proposal carries a TTL (default 24h). If the skill changes after a proposal is created, the
stale proposal fails to apply with `PROPOSAL_STALE`. Applying one pending proposal for a skill
invalidates the others for that skill. Over shared-token HTTP this consent step is enforced by the
client only — see **Governance limitations of shared-token HTTP (FR-020)** under Entry modes below.

## Skill dependencies (delete guard)

A skill may declare dependencies on other skills via the agent-owned frontmatter key
`depends_on` (a list of skill ids). Dependencies are **scope-local**.

- Proposing `delete` for a skill that another active skill in the same scope depends on
  fails with `DEPENDENCY_REQUIRED` and a reminder listing the dependents; no delete
  proposal is created (the MCP reminds the user not to delete it).
- If the user insists, call `propose_skill_change` with `force: true`: the delete
  proposal is created as usual, and for every dependent an update proposal is created
  whose content removes only the target from that dependent's `depends_on` (other
  dependencies are preserved). All proposals are ordinary two-phase proposals the
  user reviews and applies.

Dependency validation is enforced at both phases: propose-time existence checks
(`VALIDATION_ERROR` naming every unresolvable id; nothing stored) and apply-time
revalidation inside the serialization boundary (`DEPENDENCY_UNRESOLVED`; zero
writes). **Delete protection fails closed**: when an in-scope stored skill's content
cannot be strictly parsed, its dependency declarations cannot be verified — delete
protection (ordinary AND forced paths alike) then refuses with `DEPENDENCY_REQUIRED`
naming those unparseable skills instead of proceeding on a possibly undercounted set.
Repair or remove the unreadable skill(s) first; this is a fail-closed obligation, not
an exclusion that can be waived.

Legacy dangling edges (declared before existence validation existed) stay functional:
preserving updates pass with a non-blocking warning listing each unresolved id, and
`search_skills` exposes them per record as `unresolved_legacy_dependencies` — which
lists **extractable declared ids only**; skills failing the strict parse probe are
named by delete-side refusals above, never surfaced as dependency edges.

## What the server exposes

**Resources (read-only, `text/markdown`)**

| URI | Description |
|---|---|
| `skills://index` | Two-scope lightweight index (name, description, tags, ver, runs ok/total, updated, cap). Read first. |
| `skills://template` | New-skill skeleton (frontmatter + fixed sections). |
| `skills://skill/<scope>/<name>` | Current full skill text. |
| `skills://skill/<scope>/<name>/history` | Version list. |
| `skills://skill/<scope>/<name>/version/<n>` | Full text of one version. |
| `skills://proposal/<id>` | Proposal detail (diff, warnings, expiry). |

**Tools**

| Tool | Kind | Notes |
|---|---|---|
| `search_skills(query?, scope?, tags?)` | read | Case-insensitive substring over name+description+tags; exact multi-value tag filter; all-empty returns the full scope set. |
| `propose_skill_change(action, scope, skill_id?, content?, reason, target_version?, target_scope?, session?, force?)` | write | Validate + unified diff + hashes; writes nothing. `force` (delete only) forces the delete of a skill that other skills depend on; the response then also carries `dependent_updates` (one update proposal per dependent, removing only the target from its `depends_on`). |
| `apply_skill_change(proposal_id, session?)` | write (gated) | Apply **only** after the user has seen the diff and consented. |
| `discard_proposal(proposal_id, reason?, session?)` | write | Reject a proposal → `discarded`. |
| `list_proposals(scope?)` | read | Pending / terminal proposals (no full diff). |
| `record_skill_run(scope, skill_id, outcome, notes?, session?)` | write | Record an execution outcome; returns `{stats, recent[≤3]}`. |
| `workflow_record_event(feature, run_id?, stage, type, payload)` | write | Register one lifecycle event into a feature's workflow ledger (`events.jsonl` under the workflow root); `run_id` is required for every event type except `run_dispatched`. |
| `workflow_parse_gate(report)` | read (pure) | Parse a gate verdict report into the canonical verdict — pure function, zero writes. |
| `workflow_query_metrics(feature, top_n?)` | read | Fold a feature's ledger into per-run records plus per-stage and feature-wide aggregates (run counts, failure rate, token/duration totals, top-N consumers); strictly read-only. `top_n` defaults to 3, bound 1..100. |

Every tool returns a single JSON object: `{ "ok": true, … }` on success, or
`{ "ok": false, "error": "<CODE>", "message": "…" }` with the MCP `isError` flag set.

## Storage: pure text, two interchangeable backends

Content is canonical Markdown + JSONL — diffable, human-readable, git-friendly. The same domain
model lives behind one `StoreBackend` interface, with two implementations:

- **`local`** (`LocalFS`) — on-disk git-friendly layout (`skills/<slug>/skill.md`,
  `history.jsonl`, `versions/v<N>.md`, `runs.jsonl`, `proposals/`, `archive/`, `audit.jsonl`,
  generated `index.md`). For stdio / local mode. Per-skill `flock` + scope-level lock; atomic
  temp-file + rename writes.
- **`sqlite`** (WAL single file) — the same content stored as TEXT in one WAL database. For
  center / multi-machine shared mode. Per-thread connections, `busy_timeout`, WAL single-writer.

The index is auto-generated (never hand-maintained) and listed **alphabetically within scope** —
it is a matching table, never a ranking.

## Capacity governance (evidence, not verdict)

Each scope has an active-skill cap (default 50, `MCP_SKILLS_MAX_SKILLS_PER_SCOPE`; `0` =
unlimited), enforced at **both** `propose` and `apply` with a `CAP_REACHED` error. On cap the
server surfaces `eviction_candidates` (`never_run` > `stale` > `failing`) and an index
`## cap pressure` section at ≥90% of cap — evidence only. Eviction is always a manual
two-step archive (`propose(action=delete)` → diff → consent → `apply`), and archived skills are
restorable.

## Environment variables

| Var | Default | Purpose |
|---|---|---|
| `MCP_SKILLS_STORE` | `local` | Backend: `local` (stdio/local) / `sqlite` (center) |
| `MCP_SKILLS_HOME` | `~/.mcp-skills` | local: global scope root |
| `MCP_SKILLS_PROJECT` | unset | local: project root path (unset → project scope disabled) |
| `MCP_SKILLS_DATA` | `~/.mcp-skills/skills.db` | sqlite: db file path |
| `MCP_SKILLS_PROJECT_SLUG` | unset | sqlite: project slug (unset → project disabled) |
| `MCP_SKILLS_HISTORY_LIMIT` | `10` | versions kept per skill |
| `MCP_SKILLS_PROPOSAL_TTL_HOURS` | `24` | proposal TTL |
| `MCP_SKILLS_PROPOSAL_KEEP_DAYS` | `0` | terminal-proposal GC retention (`0` = unlimited) |
| `MCP_SKILLS_AUDIT_KEEP_DAYS` | `0` | audit-record GC retention (`0` = unlimited) |
| `MCP_SKILLS_RUNS_LIMIT` | `200` | runs kept per skill |
| `MCP_SKILLS_MAX_SKILLS_PER_SCOPE` | `50` | active-skill cap per scope (`0` = unlimited) |
| `MCP_SKILLS_STALE_DAYS` | `90` | `stale` signal threshold |
| `MCP_SKILLS_ARCHIVE_KEEP_DAYS` | `180` | archive GC retention (`0` = unlimited) |
| `MCP_SKILLS_HTTP_PORT` | `9527` | HTTP listen port |
| `MCP_SKILLS_HTTP_HOST` | unset | HTTP bind address — **unset = loopback-only** (`127.0.0.1` + `::1`, dual-stack where available; non-loopback clients unreachable). A valid single IPv4/IPv6 address binds there exclusively (explicit operator decision ⇒ the governance limitations below apply in full); an invalid value fails startup with a clear error — no silent fallback |
| `MCP_SKILLS_HTTP_TOKEN` | unset | optional Bearer token |
| `MCP_SKILLS_BODY_WARN_BYTES` | `32768` | skill body size warning threshold (bytes; `warn > reject` fails config load) |
| `MCP_SKILLS_BODY_REJECT_BYTES` | `51200` | skill body size hard-reject threshold (bytes) |
| `MCP_SKILLS_WORKFLOW_ROOT` | server-process cwd at config load | Containment root for feature workflow ledgers: every ledger path must resolve inside it (canonicalized once at load; a mid-life cwd change cannot move it) |

Retention knobs (`MCP_SKILLS_PROPOSAL_KEEP_DAYS`, `MCP_SKILLS_AUDIT_KEEP_DAYS`) are knob-controlled and default to unlimited (`0`): with the shipped defaults, GC prunes nothing regardless of record age. Deviation declaration (ships with this knob documentation; contracts §4 item 2): setting a positive retention value knowingly deviates from Constitution Principle II's permanent-retention guarantee and constitutes an explicit operator decision — the constitution text is not amended, and positive values resume the established age-cutoff GC semantics unchanged. C-0 citation rule (contracts/proposal-lifecycle-contracts.md §5, quoted verbatim): "the early return gates retention-based pruning only; the FR-009 expired-marking duty (§2/§6) applies regardless of retention knobs".

Accepted-loss-window declaration (FR-008 / SC-005 State B — local backend only; the sqlite backend serializes writers at the database level via WAL single-writer + busy_timeout and has no such window): when `MCP_SKILLS_AUDIT_KEEP_DAYS` is set to a positive value, audit-file GC snapshots `audit.jsonl`, drops aged lines and replaces the file atomically. `append_audit` deliberately does not take the scope lock (inside `apply` that lock is already held — a nested acquisition would self-deadlock), so records appended between the snapshot read and the atomic rename may be dropped. That residual window is an accepted loss for the review trail, bounded by the per-record metadata size cap; it is declared here and in the `gc_expired_audit` module docstring, and exactly one state ships — never an undocumented middle. Under the shipped default (`0` = unlimited) GC returns before any rewrite, so the window is opt-in-only: it exists solely when an operator explicitly opts into positive audit retention (itself a Principle II deviation declared above).

## Entry modes (one codebase, three transports)

```bash
# stdio — local agent; the client launches the process directly
export MCP_SKILLS_PROJECT=/path/to/your-project
python -m mcp_skills stdio

# HTTP — center deployment; serves /sse + /mcp + /health on port 9527.
# Bind is LOOPBACK-ONLY by default (127.0.0.1 + ::1) since FR-019: re-exposing a
# previously network-exposed deployment requires an explicit MCP_SKILLS_HTTP_HOST
# (see the upgrade note below).
export MCP_SKILLS_STORE=sqlite MCP_SKILLS_DATA=/tmp/s.db MCP_SKILLS_PROJECT_SLUG=proj \
       MCP_SKILLS_HTTP_TOKEN=secret MCP_SKILLS_HTTP_HOST=0.0.0.0
python -m mcp_skills http
```

HTTP routing (single ASGI dispatcher in `web.py`):

```
GET  /health      → {"status":"ok"}   (no auth — container HEALTHCHECK)
POST /sse,/messages/ → SDK SSE transport    (Bearer if MCP_SKILLS_HTTP_TOKEN set)
POST /mcp          → SDK Streamable HTTP     (Bearer if MCP_SKILLS_HTTP_TOKEN set)
else               → 404 {"detail":"not found"}
```

prefer `/mcp` (Streamable HTTP) for center deployments; `/sse` is the legacy transport.

### Upgrade note (FR-019): default bind is now loopback-only

The HTTP server binds `127.0.0.1` + `::1` (dual-stack where available) unless told otherwise — non-loopback
clients cannot reach it by default. **Previous network-exposed deployments therefore require an explicit upgrade
step**: after this change, every deployment that used to be reachable from the network must set
`MCP_SKILLS_HTTP_HOST` explicitly again. This covers all three exposure vectors:

- bare `python -m mcp_skills http` on a shared host — set e.g. `MCP_SKILLS_HTTP_HOST=0.0.0.0`;
- container center-mode via port mapping (`podman run -p 9527:9527 …`) — the mapped host port forwards into
  the container, so the server inside must bind an address reachable from there (e.g. `-e MCP_SKILLS_HTTP_HOST=0.0.0.0`);
  a loopback-only bind inside the container leaves the mapping serving nothing;
- `make run` — same port-mapping story; the target's comment in the Makefile spells out how to pass the knob.

`MCP_SKILLS_HTTP_HOST` accepts exactly one valid IPv4 or IPv6 address (either family) and binds there exclusively;
an invalid value fails startup with a clear error naming the knob — no silent fallback, ever. The container
HEALTHCHECK is unaffected: it polls `http://127.0.0.1:9527/health` inside the container, which the loopback-only
default keeps serving (the Dockerfile needs no change). Auth semantics are frozen by this change: bearer-token
behavior and unauthenticated `GET /health` are untouched.

### Governance limitations of shared-token HTTP (FR-020)

This batch deliberately does NOT implement server-side enforcement for these two limits; the honest disclosure is
that operators must know them — they apply **in full** whenever an operator explicitly sets `MCP_SKILLS_HTTP_HOST`
to expose the server beyond loopback:

- **(a) Apply-time user consent is a client-side convention.** The two-phase flow's "explicit user consent → apply"
  step (see Two-phase write flow above) is enforced by the client's tool-approval configuration only — over
  shared-token HTTP the server cannot verify that any human actually reviewed the diff before `apply_skill_change`
  was called. Server-side per-proposal apply tokens are out of scope for this batch (spec adoption decision); audit
  records are a review trail you can spot-check at any time, not proof of consent.
- **(b) A shared bearer token provides no per-client attribution.** All HTTP clients share one credential: a request
  cannot be attributed to an individual client or human, so the recorded `session` / `reason` fields in audit entries
  (`audit.jsonl`) are caller-self-reported — claims made by the calling agent, not server-verified identity. Read
  them as evidence-with-caveats during review.

### Workflow-root governance (FR-025)

The three workflow tools (`workflow_record_event` / `workflow_parse_gate` / `workflow_query_metrics`) carry two
operator obligations of their own, beyond the shared-token limits above:

- **(a) Deployments other than local stdio SHOULD explicitly configure the workflow root** — the default root
  (the server-process working directory at config load) may be uncontrolled in a central deployment, and feature
  ledgers could be written beneath it. Set `MCP_SKILLS_WORKFLOW_ROOT` explicitly for every non-stdio deployment.
- **(b) Under shared-token HTTP authentication any token holder can register workflow events against ANY feature
  ledger under the workflow root** — an integrity exposure (no per-client attribution; mirrors the shared-token
  limitation recorded for feature 003, its FR-020(b)). Narrow the workflow root per deployment accordingly.

## Development

```bash
pip install -e ".[test]"     # deps: mcp==1.30.0, pyyaml, uvicorn, starlette; test: pytest, httpx
.venv/bin/python -m pytest -q tests   # fast host iteration
```

## Container delivery gate (Constitution Principle I)

`make test` is the single delivery / CI verdict: it builds the image and runs
`pytest tests` inside it. Green is required before delivery; host-side `pytest` does not count.

```bash
make test
# ≙ podman build --format docker -t mcp-skills . \
#     && podman run --rm --entrypoint python3 mcp-skills -m pytest -q tests
```

```bash
podman run --replace -d --name skills-mcp --restart=always \
     -p 9527:9527 -v skills-data:/data \
     -e MCP_SKILLS_HTTP_TOKEN=*** -e MCP_SKILLS_HTTP_HOST=0.0.0.0 mcp-skills
```

The container is persistent (`--restart=always`): it restarts after crashes and engine restarts;
re-running the same command upgrades in place (`--replace`). On rootless podman, also enable
boot-time auto-start: `systemctl --user enable --now podman-restart.service` (or
`loginctl enable-linger $USER` for system-level).

The image is non-root, exposes `VOLUME ["/data"]`, and serves HTTP (SSE + Streamable HTTP) by
default. End-to-end tests start a real `uvicorn` over real ports and drive both `/mcp` and
`/sse` with the real MCP SDK client — the transport is never mocked. Note the explicit
`MCP_SKILLS_HTTP_HOST=0.0.0.0`: without it the in-container server binds loopback-only (FR-019
default) and the mapped port serves nothing outside the container — see the upgrade note above.
The image HEALTHCHECK stays green either way: it polls `127.0.0.1` inside the container, an address
the loopback-only default keeps serving.

## Project layout

```text
pyproject.toml
Dockerfile            # podman build (make test gate)
Makefile              # make test / run / shell / build
README.md
templates/skill.md    # skills://template
skills/boxer.md       # seed skill
tests/
  unit/               # store / validation / diff / merge (dual-backend parametrized)
  integration/        # propose/apply loop, runs, capacity (dual-backend)
  e2e/                # real uvicorn + SDK client over /mcp and /sse
src/mcp_skills/
  __main__.py         # CLI: stdio | http
  server.py           # FastMCP assembly (instructions / resources / tools)
  web.py              # ASGI path-dispatch: /health, /sse, /mcp, Bearer auth
  config.py           # env-var parsing (Config dataclass)
  service.py          # backend-agnostic propose/apply/read orchestration
  store/
    base.py           # StoreBackend interface + domain models
    local.py          # LocalFS backend
    sqlite.py         # SQLite backend (WAL single-file)
    skill.py          # frontmatter / canonical / validate / secret scan
    merge.py          # merge_candidates similarity
    index.py          # index generation + eviction classification
    diff.py           # unified diff
    lock.py           # flock + atomic writes (local backend)
  workflow/
    contract.py       # pure workflow contract core
    fold.py           # fold replay + aggregation over ledger lines
    gate.py           # canonical gate-verdict parser
    ledger.py         # LedgerIO — flock-serialized ledger registration
    paths.py          # workflow-root canonicalization + containment
    service.py        # WorkflowService: tool-facing workflow surface
```
