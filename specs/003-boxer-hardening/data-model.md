# Data Model — 003-boxer-hardening (Phase 1)

Entities extend the spec's Key Entities (spec.md L234–239 — vocabulary is authoritative; this file fixes plan-stage representations). Storage primitives stay dual (`local` = files under scope root, `sqlite` = one WAL db); every entity below exists **observably identical on both backends** (NFR-004). Validation rules cite FR anchors; machine-matchable statements live in `contracts/`.

## 1. Proposal

A pending change awaiting user consent. Record fields: existing set unchanged (`id`, `status`, `created`, `expires`, `action`, `scope`, `skill_id`, `reason`, `session`, `base_sha256`, `content_sha256`, `content`, `diff`, `warnings`, `applied_at`, `target_scope`) **plus this feature's additions**:

| Field | Type / representation | Persistence channel (both backends) | Written when | Authority |
|---|---|---|---|---|
| `forced` | bool (`true` only; absent ⇒ not forced) | sqlite: existing `extra_json` column (schema L40–45, extras merge at read L223–226); local: key in the proposal JSON file — **no migration needed** | `propose(action=delete, force=True)` only | FR-002 / Edge "Force consent persistence": marker absence means not-forced regardless of reason text; survives round-trips + restarts by construction |
| `companion_proposal_ids` | list[str] (proposal ids) | same extras channel | `_propose_delete`, alongside the companion update proposals it creates | FR-002 apply-time coverage check needs to know which companions belong to *this* propose flow ("live pending companion proposal from this propose flow") |
| `status == "expired"` | terminal status literal (see §2) | `proposals.status` column / JSON `"status"` key | lazy at apply (existing, service.py L647–649 — unchanged) **and** best-effort GC marking per FR-009 (§3) | Key Entities L236 vocabulary; D-06 arithmetic |

Unresolved-cap relevance: a proposal counts toward its scope's pending cap iff its status ∈ unresolved class (§4).

### 1.1 Status state machine (vocabulary = spec Key Entities L236, single source)

```
                 ┌──────────────┐
   propose ────▶ │    pending   │ ◀── sole non-terminal status ("live-pending")
                 └──────┬───────┘
        apply success ──┼──────────────┬─────────────┬────────────┐
                        ▼              ▼             ▼            ▼
                  ┌─────────┐    ┌───────────┐  ┌────────────┐ ┌─────────┐   GC marking (FR-009,
                  │ applied │    │ discarded │  │ invalidated│ │ expired │   now > expires + 7d) or
                  │(terminal)   │ (terminal) │  │ (terminal) │ │(terminal)│  lazy at apply (existing)
                  └────┬────┘    └─────┬─────┘  └─────┬──────┘ └────┬────┘
                       │               │              │             │
                       └───────────────┴──────┬───────┴─────────────┘
                                              ▼
                              retention pruning (physical delete; op=prune audit)
                              — a RETENTION EVENT, never a stored status
```

Transition rules pinned by this feature:
- `pending → invalidated` happens **only** as part of the post-success apply batch (D-02/FR-011): sibling invalidations + applied-status land together; failed applies leave every other proposal byte-identical (SC-006).
- `pending → expired` by GC when `now > expires + 7d` (both backends, D-06); within-validity and in-grace pendings are never marked or reclaimed early (US4-s3). Lazy apply-time marking of already-expired proposals is existing behavior, unchanged.
- Terminal states: `applied`, `discarded`, `invalidated` (decision-resolved) + `expired` (lifetime-exhausted; not actionable). "pruned" is deliberately **not** a status.
- Companion-liveness test used by FR-002/FR-010 checks is exactly: recorded `status == "pending"` (Key Entities L236 wording "precisely this test").

## 2. Declared dependency (`depends_on` entry)

Agent-owned frontmatter list of skill ids, scope-local (Constitution VI). Canonical normalized form = parse-time output of `parse_depends_on_value` (skill.py L144–167): ordered, deduped list of valid-slug strings; anything else raises (`ValueError`: non-list / non-str entry / invalid slug) — this raise set is also the reachability判据 for frozen #11.

| Lifecycle stage | Rule | Error surface | Authority |
|---|---|---|---|
| propose (create/update/rollback*) | every declared id must exist active in same scope, **except** entries byte-identically present in the stored base's parsed list (FR-023 exemption) | `VALIDATION_ERROR` listing offending ids; nothing stored | FR-003 (*rollback wiring per D-08/OQ-007) |
| apply revalidation (create/update/rollback*) | same existence rule re-checked inside serialization boundary; base entries exempt via entry-level comparison (§5 semantics in contracts/dependency-validation.md) | `DEPENDENCY_UNRESOLVED` naming missing ids; zero writes | FR-004 / SC-013 |
| restore ingestion | archive entries are **newly declared by definition** (restore requires target absent ⇒ no stored base); every entry must resolve at apply time inside boundary; parse failure of the whole `depends_on` field fails closed with the same family error (R3-F01 verbatim clause in contract) — never dropped/ignored | `DEPENDENCY_UNRESOLVED`; zero writes; both backends identical | FR-013 / SC-014 (+variant) / D-05 |
| delete protection input | active skills declaring the target are dependents; recomputation is **fail-closed**: stored skills whose frontmatter fails a strict parse probe (corrupt YAML, non-mapping fm, or structural `depends_on` break — note `split_markdown` degrades to `fm={}` silently, skill.py L96–103, so detection must not rely on exceptions alone) are treated as *potentially dependent* and named in the refusal | `DEPENDENCY_REQUIRED` (ordinary + forced companion-coverage paths share identical semantics) | FR-001 / FR-002 / SC-011 both paths / D-14 |
| legacy survivor (pre-feature base edge) | stays valid & functional; exempt byte-identically on update (non-blocking warning listing each unresolved id, shown with diff); surfaced via named machine-readable surface `search_skills` → per-skill field `unresolved_legacy_dependencies` (§5 of contracts/dependency-validation.md); lazy repair — no migration script | warnings only | FR-023 / SC-012 / D-03/D-04-item5 |
| new dangling edge by ANY path | hard refusal — absolutism explicitly covers restore ingestion and (per D-08) rollback re-ingestion | as per stage above | FR-023 L210 |

## 3. Audit record & retention entities

- **Audit record**: unchanged append-only JSONL/row shape (`ts`, `op`, `action`, `proposal_id`, `scope`, `skill_id`, `new_version`, `reason`, `session`, `invalidated`). Retention semantics change: defaults flip to `0` = never pruned (FR-005/006 — config.py L109–110 only; GC early-return on `keep_days==0` already exists both backends). Positive values keep existing semantics **plus** the FR-007 deviation declaration (positive retention knowingly deviates from Principle II permanent-retention guarantee; ships with knob docs). FR-008: local audit rewrite during GC either serializes appends deadlock-free (test-proven, preferred per A5/OQ-004) or declares the accepted-loss window in operator docs + module docstrings — exactly one shipped state (SC-005).
- **Proposal retention**: terminal proposals pruned under `MCP_SKILLS_PROPOSAL_KEEP_DAYS` (default now 0); expired-marked pendings become pruning-eligible only after GC marks them (§1.1) and only under positive retention; while unpruned they keep counting toward the pending cap (§4).

## 4. Pending-cap counting class (FR-010 / Key Entities L236)

| Stored status | Counts toward `MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE`? |
|---|---|
| `pending` (live-pending) | **yes** |
| `expired` but not yet pruned/discarded | **yes** (deliberate — self-inflicted blast radius accepted, Edge "Cap accounting") |
| `applied` / `discarded` / `invalidated` | no (resolved) |
| physically pruned record | gone (retention event; frees the slot) |

Atomic-unit rule (D-01): one propose call = count(existing unresolved in scope) + len(new proposals this call creates, companion set included as a unit); if > cap ⇒ reject whole call with `PENDING_CAP_REACHED`, store nothing. Count and inserts execute inside the serialization boundary (sqlite: single BEGIN IMMEDIATE via `scope_write_lock` + `transaction()`; local: scope flock across the critical section).

## 5. Archived version (+ FR-012/FR-015 additions)

Snapshot taken at delete time (`archive_skill`). Representation today: local = `<scope>/archive/<key>/{skill.md,_meta.json}` (local.py L389–410); sqlite = `archived` table row keyed `(scope,key)` with content/history/runs/versions blobs (sqlite.py L399–426). This feature adds **one additive field per backend**:

| Addition | local | sqlite | Notes |
|---|---|---|---|
| recorded content digest `content_sha256` of the archived skill.md bytes | new key in `_meta.json` (schema-free file) | additive nullable column `archived.content_sha256`, applied via guarded connect-time migration (`PRAGMA table_info` check → `ALTER TABLE ADD COLUMN`; `CREATE TABLE IF NOT EXISTS` will not retrofit existing dbs) | written at archive time from this feature onward; **legacy archives lack it** ⇒ A6 proceed-with-warning path on restore (warning shown, not refusal); strict verify+refuse-on-mismatch when present (FR-015/US5-s4) |

Restore identity rule (FR-012): the write target id is derived **only** from the archive storage key (local: `key.split("__")[0]`; sqlite: `archived.skill_id`) — in-archive frontmatter `name` is validated for equality, never trusted as the target (removes local.py L441–443 trust). Mismatch or missing/corrupt identity data ⇒ `RESTORE_REJECTED`, zero writes.

Restore lifecycle honesty (FR-014): after success both backends carry a history/versions row for the restored minted version and the rollback/version index agrees with files present — local gains the missing history append today absent at local.py L484–491 (parity with sqlite.py L457–462). Written content = the single service-prepared canonical payload from D-05 (prepared-content unification, OQ-010 ★): digest verified against archive-read bytes before writing.

## 6. Config surface additions/changes (data view; contracts own semantics)

| Knob | Change | Default |
|---|---|---|
| `MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE` | **new** (int, lo=0 clamp per config.py L17–37 convention) | 500 (`0`=unlimited explicit-operator-only) |
| `MCP_SKILLS_HTTP_HOST` | **new** (string; strict address validation at startup) | unset ⇒ loopback dual-stack default (`127.0.0.1` + `::1` where available) |
| `MCP_SKILLS_AUDIT_KEEP_DAYS` | default change only | 30 → **0** |
| `MCP_SKILLS_PROPOSAL_KEEP_DAYS` | default change only | 14 → **0** |

Frozen unchanged: `MCP_SKILLS_HTTP_TOKEN`, `MCP_SKILLS_ALLOW_NO_AUTH`, `MCP_SKILLS_HTTP_PORT`, all caps/TTL/limits knobs, storage roots. No new persisted configuration state — env-only like every existing knob (Constitution alignment; config.py docstring).

## 7. Validation-rule index (requirement → entity field)

- Slug/path rules: untouched (`SLUG_RE` skill.py L17; `_safe_child` local.py L47–65).
- Create/update body & frontmatter gates: untouched (skill.py validate_* — FR-018 keeps required-frontmatter behavior unchanged; scanning is additive warnings only, order-independent per Edge L155).
- Metadata caps: `META_MAX_BYTES` 2 KB (service.py L34) untouched.
- Force marker integrity: apply treats missing/false `forced` as not-forced — never inferred from free text (FR-002/Edge L148).
- Zero-write discipline: every refusal introduced by this feature performs all reads/validations before the first write and touches no record on failure (contract-enumerated per FR in contracts/dependency-validation.md + proposal-lifecycle-contracts.md).
