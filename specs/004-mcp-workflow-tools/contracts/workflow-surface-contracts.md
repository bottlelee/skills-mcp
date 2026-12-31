# Contract — Workflow Tool Surface, Metrics Query, Error & Config Catalog

Cross-cutting surface contract for feature 004: the three-tool family, the metrics-query contract (FR-016–FR-020), the new error-code catalog (FR-021), the new env knob (FR-025/A4), and the surface guarantees (FR-021–FR-024). Ledger semantics live in `ledger-contract.md`; parser semantics in `gate-verdict-contract.md`.

## 1. Tool surface (additive — FR-022/SC-005)

Three new tools registered through the existing `_register_tool` machinery in `server.py::build_server`; every one returns the established single-JSON envelope contract — `{ "ok": true, … }` on success, `{ "ok": false, "error": "<CODE>", "message": "…" }` with MCP `isError` set on failure (FR-021); unexpected internal failures contained exactly as the existing surface does (diagnostics server-side, genericized `INTERNAL_ERROR`).

| Tool | Kind | Params | Notes |
|---|---|---|---|
| `workflow_record_event` | write | `feature` (str, req), `run_id` (str\|null, req except run_dispatched), `stage` (str, req), `type` (str, req), `payload` (dict, req) | Ledger registration — semantics: `ledger-contract.md` |
| `workflow_parse_gate` | read (pure) | `report` (str, req) | Canonical gate parser — semantics: `gate-verdict-contract.md` |
| `workflow_query_metrics` | read | `feature` (str, req), `top_n` (int\|null, default 3, bound 1..100) | Fold + aggregation — §2 below |

- No new resources, no `changed_uris`, no resource-update notifications (workflow writes touch no MCP resource; `_register_write_tool`'s notification path is not used).
- No new MCP instructions change required for the skills flow; the tool descriptions carry the workflow guidance.
- All three tools available over stdio, `/sse`, `/mcp` from the one codebase (FR-023); authentication semantics (`MCP_SKILLS_HTTP_TOKEN` Bearer, unauthenticated `/health`) unchanged.
- Behavior identical under `local` and `sqlite` server configs (FR-024): workflow data lives exclusively in feature-directory files; the skills store is neither read nor written. Structural guarantee: the `workflow/` package never imports `store/`.

## 2. Metrics query contract (`workflow_query_metrics`, FR-016–FR-020)

### 2.1 Behavior

1. Resolve `feature` under the canonical workflow root (containment per FR-009 — `WORKFLOW_ROOT_ESCAPE` outside).
2. If `events.jsonl` absent ⇒ `{ok: true, ledger_present: false, runs: [], unresolved: [], aggregates: <zeroed>}` — an empty result, NOT an error ([ASSUMPTION P5]: a feature's first query legitimately precedes any dispatch; containment still applies).
3. Read the whole file (no lock — rename atomicity guarantees a complete file, FR-008); parse every line.
4. ANY corrupt line ⇒ `WORKFLOW_LEDGER_CORRUPT` error naming the line (number + byte offset + truncated excerpt), fail closed (FR-020/US3-AS6) — never a silently-skipped result.
5. Fold per the ledger contract's fold definition (data-model.md §7): per run — status = last `state_transition.to` (default `pending` when only a dispatch exists); session from `session_bound`; `ended_at`/`duration_s`/`tokens` from the last `metrics_backfilled` (last wins).
6. Aggregate per stage AND feature-wide (FR-017): run counts by state, failure rate (failed / terminal-state runs; denominator reported alongside; `terminal_runs` = 0 ⇒ `failure_rate` = 0.0 with denominator 0 alongside — NO division performed, T19), token totals per field (input/output/reasoning/cache_read — pass-through, no conversion — FR-019), duration totals, top-N consumption ranking (default 3, bound 1..100).
7. Strictly read-only (FR-018): no query path creates, modifies, or deletes any file — byte-identity after queries is asserted by tests (US3-AS5).

### 2.2 Result shape

The per-run entry below carries EVERY field of the data-model §7 folded-record table (T21 — the two shape documents agree; `notes` is in the §7 table via the degraded-backfill path).

```json
{
  "ok": true,
  "feature": "specs/004-mcp-workflow-tools",
  "ledger_present": true,
  "runs": [
    {
      "run_id": "r007", "stage": "plan", "task_id": null, "round": 1,
      "skill": "/speckit.plan", "agent": "…", "model": "…",
      "constitution_hash": "9a1b2c3d4e5f", "skill_version": "v20",
      "anchor": {"artifacts": ["specs/004-mcp-workflow-tools/plan.md"], "summary": "…"},
      "blocked_by": [],
      "status": "verified", "resolved": true,
      "session_id": "ses_abc123",
      "ended_at": "2026-12-31T10:06:52Z", "duration_s": 412,
      "tokens": {"input": 81234, "output": 3210, "reasoning": 1500, "cache_read": 40960},
      "backfill": "full",
      "notes": null,
      "last_event": {"event_id": "e0005", "type": "state_transition", "at": "…"}
    }
  ],
  "unresolved": [
    {"run_id": "r009", "stage": "implement", "status": "running",
     "last_event": {"event_id": "e0012", "type": "session_bound", "at": "…"}}
  ],
  "aggregates": {
    "by_stage": {
      "plan": {"runs": 2, "by_state": {"verified": 2}, "failure_rate": 0.0,
                "terminal_runs": 2,
                "tokens": {"input": 162468, "output": 6420, "reasoning": 3000, "cache_read": 81920},
                "duration_s": 824,
                "top_consumers": [{"run_id": "r007", "token_sum_reported": 129304}]}
    },
    "by_feature": {"runs": 2, "by_state": {"verified": 2}, "failure_rate": 0.0,
                    "terminal_runs": 2,
                    "tokens": {"input": 162468, "output": 6420, "reasoning": 3000, "cache_read": 81920},
                    "duration_s": 824,
                    "top_consumers": [{"run_id": "r007", "token_sum_reported": 129304}, …]}
  },
  "degraded_backfills": [{"run_id": "r003", "notes": "session lookup failed", "backfill": "degraded"}],
  "warnings": []
}
```

Semantics pins:

- **Degraded backfills** (null tokens + notes): per-run `backfill: "degraded"` + notes surfaced in `degraded_backfills` — reported as backfilled-without-data, never as missing and never as silent zero consumption (FR-019/US3-AS2). **Sum participation (T16 — pinned, replaces the old "contribute NO data" sentence which contradicted sum-consistency for the contract-legal degraded class)**: (a) token sums take EVERY non-null value of each field — a degraded run carries no token data, so its token contribution is zero as an AUTOMATIC consequence, not an exclusion rule; (b) duration sums include EVERY non-null `duration_s` INCLUDING degraded runs (reported real data — excluding it would break sum-consistency); (c) the `token_sum_reported` ranking metric requires all four token fields present ⇒ degraded runs are NATURALLY absent from `top_consumers`, stated in the response.
- **Unresolved runs** (status ∈ {pending, running} at fold time): listed in `unresolved` with last known event — COMPLETE, not sample-based (SC-008/US3-AS3); doubles as the recovery-scan aid.
- **`top_consumers` ranking metric**: `token_sum_reported` = sum of the four reported token fields as reported — explicitly labeled; NO OTel semconv composite is invented (FR-019 no-conversion; research R7). Default N=3 (FR-017/rule 16); bound 1..100 (out-of-range ⇒ `WORKFLOW_VALIDATION_ERROR`).
- **Sum-consistency**: aggregates equal the per-run fold values summed, NULLS SKIPPED, over the participation set pinned above (SC-004/US3-AS4; T16 — the golden fixtures cover the contract-legal record class that triggered the contradiction: non-null `duration_s` + null `tokens` + non-empty `notes`).
- **Top-N scoping**: `top_consumers` appears per-stage and feature-wide; each ranked list is over its own scope's runs.

## 3. Error-code catalog (new; FR-021)

All codes new at plan time (existing inventory grepped — no overlap). Every refusal carries the offending field/line/value in `message` (typed, actionable); zero-write discipline on every refusal path.

| Code | Family | Raised by |
|---|---|---|
| `WORKFLOW_VALIDATION_ERROR` | validation | payload/param validation: missing required field, wrong type, enum violation (stage/type/state/severity), unknown payload key, oversized string (> META_MAX_BYTES = 2 KB, FR-012), bad run_id format, missing/null trigger, malformed anchor/tokens/integrate shape, gate report > 256 KB, top_n out of bound |
| `WORKFLOW_ROOT_ESCAPE` | containment | ledger path resolves outside the canonical workflow root (FR-009; traversal / absolute / symlink) |
| `WORKFLOW_NOT_FOUND` | existence | non-`run_dispatched` registration against a nonexistent ledger (FR-011) — decided by a PRE-LOCK stat: zero creation, no directory, no lock file (T17; ledger-contract §7); lifecycle event referencing an unknown run_id |
| `WORKFLOW_STATE_CONFLICT` | state machine | illegal transition / terminal immutability / caller `from` ≠ derived state / second `ledger_migrated` (FR-005/FR-011) |
| `WORKFLOW_DEP_UNMET` | dependency gate | `blocked_by` task without a verified run (FR-006) |
| `WORKFLOW_ROUND_VIOLATION` | attempt discipline | round ≠ max(existing)+1 or round > attempt cap 3 (FR-007; message distinguishes causes) |
| `WORKFLOW_ID_EXHAUSTED` | id allocation | event_id overflow past e9999 / run_id overflow past r999 (FR-003/FR-010; fail closed) |
| `WORKFLOW_LEDGER_CORRUPT` | corruption | fold-dependent registration refused under a corrupt ledger (N2); metrics fold over any corrupt line (FR-020) — message names the line |
| `INTERNAL_ERROR` | (existing) | unexpected internal failure — reused unchanged; `_wrap` blanket containment (diagnostics server-side, genericized response) |

Machine-matchable WARNINGS (success-envelope `warnings: list[str]`, stable token prefixes):

| Token | Meaning |
|---|---|
| `WORKFLOW_LEDGER_CORRUPT:` | corrupt past line present; append proceeded per A12/N2 (line named) |
| `WORKFLOW_DUPLICATE_DIVERGENT:` | idempotency hit with divergent payload (FR-004; key + divergent fields named; also structured in `duplicate.divergent_fields`) |
| `GATE_UNKNOWN_FIELD:` | unknown extra field tolerated in a gate verdict (A6) |

## 4. Configuration (FR-025/A4)

| Knob | Default | Semantics |
|---|---|---|
| `MCP_SKILLS_WORKFLOW_ROOT` | server process working directory at config load | Canonical workflow root: every ledger path must resolve inside it (FR-009). Canonicalized (symlinks resolved) once at config load; frozen in `Config.workflow_root`. Unset ⇒ cwd (A4/OQ-008 resolved). |

No other new knobs. The per-task attempt cap (3) is a CONSTANT, not a knob (A10). `META_MAX_BYTES` (2 KB) is reused verbatim (FR-012 zero-invention).

## 5. Documentation obligations (FR-025)

Delivery updates the operator-facing surfaces:

1. **README.md tool table**: three new rows (`workflow_record_event` / `workflow_parse_gate` / `workflow_query_metrics`) with kind + one-line notes.
2. **README.md env-var table**: `MCP_SKILLS_WORKFLOW_ROOT` row (default: server-process working directory; purpose: containment root for feature ledgers).
3. **README.md governance note** (new subsection or extension of the shared-token section), stating verbatim-equivalent obligations:
   - (a) deployments other than local stdio SHOULD explicitly configure the workflow root — the default root (server-process cwd) may be uncontrolled in a central deployment, and ledgers could be written beneath it;
   - (b) under shared-token HTTP authentication any token holder can register workflow events against ANY feature ledger under the workflow root — an integrity exposure (no per-client attribution — mirrors the existing FR-020(b) limitation); narrow the workflow root per deployment accordingly.
4. **docs/design.md §8 env table**: the new knob row (same semantics), keeping the two operator surfaces consistent.

## 6. Surface guarantees (FR-022/FR-023/FR-024/SC-005)

- Zero regression: all existing tools, resources, and behaviors unchanged — the feature is strictly additive (new package + three registrations + one config field + docs). All pre-feature tests pass; the SOLE sanctioned exception (T14 ruling) is the ADDITIVE guard-matrix extension in `tests/unit/test_tool_boundary_errors.py` — three new tool entries + `WorkflowService` stub extension per the test's own failure-message protocol; existing six-tool entries and assertions byte-verbatim; weakening the set-equality assertion / removing or replacing the guard / excluding the new tools from the enumeration is forbidden (plan D-16).
- Existing e2e suites (transport/auth/bind) keep passing unmodified (subset-style surface assertions — additive-safe); new e2e coverage for the three tools rides the same `_e2eutil.py` real-uvicorn harness (`/mcp` + `/sse`) plus a stdio-subprocess test (FR-023).
- Delivery verdict: `make test` all-green in the container (FR-026/SC-006/Principle I) — host-side runs are iteration only.