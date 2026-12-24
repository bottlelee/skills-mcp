# Contract: Error Codes & Configuration Knobs

Machine-matchable product contracts for 003-boxer-hardening. Authority chain: spec Assumptions A8 (stable identifiers are contracts, not reworded) + A9 (brand-new identifiers named at plan stage without altering behavioral clauses) + frozen register #4 (naming is binding; implement/tasks reference verbatim — no re-derivation). Response envelope for tool-layer failures stays the existing `{"ok": false, "error": <CODE>, "message": ...}` JSON shape (`server.py::_fail` L56–61); propose-side capacity rejection mirrors the existing CAP_REACHED dict-return precedent (service.py L261–272).

## 1. Error code catalog

### 1.1 New codes introduced by this feature (binding names)

| Code | Raised when | Machine-matchable guarantees | Spec anchor |
|---|---|---|---|
| `PENDING_CAP_REACHED` | a propose would push the scope's unresolved-proposal count above `MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE`; includes whole-set rejection of a forced delete's companion set when any part would exceed the cap | Capacity-family, same class as `CAP_REACHED`, **distinguishable string**; response carries scope/count/cap context; nothing stored (fail-before-store). Clients match on `error`/code string only — message is human guidance. Response shape pinned to field set `{ok:false, error:\"PENDING_CAP_REACHED\", message, scope, count, cap}` with optional `next` guidance that MUST point only at real levers (discard old proposals; retention knobs per proposal-lifecycle contract §3). The active-skill `CAP_REACHED` precedent dict carries fields — notably `eviction_candidates` and skill-merge suggestions — that are **prohibited** here: active-skill eviction does not reduce the unresolved-proposal count, so mirroring those fields would be wrong-family guidance (Edge 'Cap accounting': operator levers = discard ＋ retention). | FR-010 L179; SC-004 L248; A3/A9 |
| `DEPENDENCY_UNRESOLVED` | apply-time failure of a declared-dependency check: (a) create/update(/rollback) revalidation inside the serialization boundary finds a non-exempt declared id missing in scope; (b) restore ingestion — an archived version's `depends_on` declares a same-scope id that does not exist, **or** the field fails to parse structurally | Actionable dependency-family error: message names each unresolvable/unparseable declaration explicitly; zero writes on refusal. **Single shared identifier** for all apply-time/restore dependency refusals (frozen #4: R2-M3/MO2/R3-F01 resolve here, not split). Distinct from propose-time `VALIDATION_ERROR` (FR-003) and delete-protection `DEPENDENCY_REQUIRED` (FR-001/FR-002). | FR-004 L167; FR-013 L188; R3-F01 verbatim clause (§dependency-validation.md); SC-013/SC-014 |
| `RESTORE_REJECTED` | apply-time restore integrity failures other than the dependency family: archived frontmatter `name` ≠ storage-key slug (FR-012), missing/corrupt identity data, recorded content-digest mismatch (FR-015), or restore validator-rerun detecting unexpected target state | Raises and writes nothing; message states which check failed. Kept separate from `DEPENDENCY_UNRESOLVED` so clients can discriminate fault families without parsing messages. | FR-012 L187; FR-015 L190; US5-s1/s2/s4 (code unspecified by spec ⇒ named under A9 general clause; OQ-010 ★) |

### 1.2 Existing codes — frozen, unchanged semantics (A8 inventory verified at plan time by grep over src/)

`VALIDATION_ERROR`, `DEPENDENCY_REQUIRED`, `CAP_REACHED` (active-skill), `INTERNAL_ERROR`, `INVALID_ACTION`, `INVALID_SCOPE`, `INVALID_SLUG`, `NO_CHANGE`, `PROPOSAL_EXPIRED`, `PROPOSAL_NOT_FOUND`, `PROPOSAL_NOT_PENDING`, `PROPOSAL_STALE`, `SCOPE_DISABLED`, `SKILL_NOT_FOUND`, `VERSION_NOT_FOUND`. No collisions with §1.1 names (verified: none of the three new strings exists anywhere in src/).

Code-usage clarifications pinned by this feature (no rewording, only placement rules):
- propose-time dangling/id problems → `VALIDATION_ERROR` listing offending ids, nothing stored (FR-003).
- apply-time dependency problems on create/update(/rollback) and all restore dependency refusals (incl. parse-failure fail-closed) → `DEPENDENCY_UNRESOLVED`.
- delete-protection refusals — ordinary scan AND forced-delete companion coverage, including the fail-closed unparseable-dependent cases on both paths → `DEPENDENCY_REQUIRED` naming dependents/unparseable candidates (FR-001/FR-002; SC-011).
- restore identity/digest/state faults → `RESTORE_REJECTED`.
- Structural dependency-parse defects at **propose time on the rollback re-ingestion path** (D-08: archived-version content whose `depends_on` fails `parse_depends_on_value` when a rollback is proposed) ⇒ `VALIDATION_ERROR` naming the structural defect; no proposal stored. Rationale: the propose-time blocking family is `VALIDATION_ERROR` throughout (FR-003 precedent; A8 frozen usage), while `DEPENDENCY_UNRESOLVED` stays scoped to apply-time failures in this catalog — the code choice for this path is pinned, not discretionary.

## 2. Tool-boundary contracts (F9)

### 2.1 Required-parameter validation errors (FR-021 / D-10)

Any write tool call that omits a required parameter, or passes an explicit JSON null where a value is required, returns at the **tool boundary** (before service-layer logic runs):

```json
{"ok": false, "error": "VALIDATION_ERROR",
 "message": "required parameter '<name>' was not provided"}
```
or for explicit-null: `... "message": "parameter '<name>' must not be null"}`. Wording distinguishes the two cases (spec Edge L154 delegates wording to plan; behavior class identical — named-parameter validation error, same code). Hard guarantees: sentinel/placeholder tokens (`...`) never propagate into service logic and never appear in any user-visible message (SC-009); applies to every tool parameter declared required via the `...` default convention today (action, scope, reason, proposal_id, …).

### 2.2 Internal-error containment (FR-022 / D-09)

Unexpected internal failures return:

```json
{"ok": false, "error": "INTERNAL_ERROR",
 "message": "<ExceptionTypeName> (internal details suppressed; see server logs)"}
```

Guarantees: at most a short exception-type token + truncated/genericized detail — no original exception message, no traceback, no internal paths/vars in any caller-visible field; the full traceback and original exception are recorded **server-side only** (logs) for every forced-fault case (SC-009 recoverability). The code string `INTERNAL_ERROR` itself is unchanged (A8: clients that parsed detailed text lose that — accepted contract change A8).

## 3. Configuration knobs (env-only; no new persisted state)

### 3.1 New knobs

| Knob | Type / parse | Default | Semantics | Spec anchor |
|---|---|---|---|---|
| `MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE` | int via `_get_int(..., lo=0)` (config.py L17–37) — negatives clamp to 0, garbage falls back to default | **500** | Maximum unresolved (pending + expired-marked-unpruned) proposals per scope; `0` = unlimited **only as explicit operator choice**; enforcement at propose time inside the serialization boundary as a fail-before-store atomic unit incl. companion sets; rejection = `PENDING_CAP_REACHED`. Naming parallel to active-skill knob (constitution §V convention). | FR-010; A3 L279; OQ-002 |
| `MCP_SKILLS_HTTP_HOST` | string, strict address validation at startup (`ipaddress`-based; either IP family valid) | **unset ⇒ loopback default** covering both `127.0.0.1` and `::1` (dual-stack where available; IPv6 listener skipped when the platform provides none) | Unset = bind loopback only (non-loopback clients unreachable). Set to a valid address = bind there (explicit operator decision ⇒ FR-020 limitations apply in full). Invalid value = **startup fails with a clear error** — no silent fallback. Sole bind override this batch; no per-interface allowlists/proxy awareness. | FR-019 L200; A7 L283; SC-008 |

### 3.2 Defaults changed by this feature (knob preserved, semantics for positive values unchanged)

| Knob | Old default | New default | `0` meaning |
|---|---|---|---|
| `MCP_SKILLS_AUDIT_KEEP_DAYS` | 30 | **0** | audit records never pruned regardless of age (FR-005) |
| `MCP_SKILLS_PROPOSAL_KEEP_DAYS` | 14 | **0** | terminal proposals never pruned (FR-006); expired-marked pendings become pruning-eligible only under positive retention after GC marks them (FR-009) |

### 3.3 Frozen knobs (explicitly unchanged by this feature)

`MCP_SKILLS_STORE`, `MCP_SKILLS_HOME`, `MCP_SKILLS_PROJECT`, `MCP_SKILLS_PROJECT_SLUG`, `MCP_SKILLS_DATA`, `MCP_SKILLS_HISTORY_LIMIT`, `MCP_SKILLS_PROPOSAL_TTL_HOURS`, `MCP_SKILLS_RUNS_LIMIT`, `MCP_SKILLS_MAX_SKILLS_PER_SCOPE`, `MCP_SKILLS_STALE_DAYS`, `MCP_SKILLS_ARCHIVE_KEEP_DAYS`, `MCP_SKILLS_HTTP_PORT`, `MCP_SKILLS_HTTP_TOKEN`, `MCP_SKILLS_ALLOW_NO_AUTH` (auth semantics frozen per FR-019/US7; unauthenticated `/health` preserved for the container HEALTHCHECK).

## 4. Documentation duties attached to these contracts (FR-007 / FR-020)

Surfaces that must ship accurate statements **in the same change** (doc-drift turns the gate red — see plan Testing strategy §6):

1. **Retention truth (FR-007)**: every product surface describing audit/proposal retention states knob-controlled semantics defaulting to unlimited; enumerated surfaces at HEAD: `service.py` comments claiming "never pruned" (L31–34 region, L92–98 docstring), README.md env table (~L123/L127) + retention prose, docs/design.md §8 tables (~L543–547), lazy-expiry paragraph (~L168 — align to shipped GC-marking semantics per FR-009), review-log B5 row (~L742); tasks must re-grep `"never pruned|30 days|14 days"` to complete the inventory.
2. **Deviation declaration (FR-007 / M3)**: operator-facing retention docs + module docstrings declare that setting a positive retention value knowingly deviates from Constitution Principle II's permanent-retention guarantee and constitutes an explicit operator decision; ships with the knob documentation itself.
3. **Governance limitations (FR-020)**: README/design state both — (a) apply-time user consent is a client-side convention the server cannot verify over shared-token HTTP; (b) a shared bearer token provides no per-client attribution (audit session/reason fields are caller-self-reported).
4. **Upgrade note (FR-019)**: previous network-exposed deployments (incl. container center-mode via port mapping / `make run`) require explicit `MCP_SKILLS_HTTP_HOST` after this change; Makefile `run` target comment ("binds 0.0.0.0") aligned to new reality.
5. **Fail-closed dependent-scan behavior (FR-001)**: operator-facing documentation states that delete-protection recomputation fails closed naming unparseable stored skills (documentation duty attached to the fail-closed path, not an exemption). The same delivery documents the surface split: `unresolved_legacy_dependencies` lists extractable declared ids only; skills failing the strict parse probe are named by delete-side refusals, not surfaced.
