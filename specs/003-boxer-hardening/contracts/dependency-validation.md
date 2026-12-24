# Contract: Dependency Validation (FR-001–FR-004, FR-013, FR-023 + R3-F01 extension)

Sole normative statement of dependency-checking behavior for 003-boxer-hardening. Applies to BOTH backends with identical observable semantics (NFR-004). Error identifiers per `error-and-config-contracts.md` §1 (binding names; do not re-derive).

## 1. Checkpoint matrix

| # | Checkpoint | When / where it executes | Rule | Failure code & write discipline |
|---|---|---|---|---|
| C1 | propose-time existence validation — create/update(/rollback*) | inside `propose()`, before any proposal record is stored | every declared `depends_on` id must name an **existing active skill in the same scope**, except entries exempt under §3 (stored-base legacy preservation) | `VALIDATION_ERROR` listing offending ids; nothing stored (FR-003, US1-s4). *rollback wiring per D-08/OQ-007 — grounded in FR-023 absolutism L210 ("by any path"); no spec change required. |
| C2 | apply-time revalidation — create/update(/rollback*) | inside the serialization boundary (lock + transaction) of `_do_apply`, **before** any `put_skill`/history/audit write | same existence rule as C1, recomputed against current store state; base entries exempt per §3 | `DEPENDENCY_UNRESOLVED` naming each missing id; zero writes — no partial skill creation, no silent dropping of stale entries (FR-004/A2 whole-proposal refusal). SC-013 anchor: dependency existed at propose but deleted before apply ⇒ refused. |
| C3 | delete-protection recomputation — ordinary path | inside the boundary of `_do_apply` ACTION_DELETE, after base check, before archive/write | recompute active dependents of the target; if any exist and proposal lacks recorded `forced` marker ⇒ refuse | `DEPENDENCY_REQUIRED` listing dependents; zero writes (FR-001/US1-s1–s2). Fail-closed clause per §4. |
| C4 | forced-delete companion coverage | same boundary, after C3's dependent recomputation succeeds with `forced` recorded | every currently-active dependent must be covered by an **already-applied** companion dependent-removal update or a **live-pending** (recorded status exactly `pending`) companion from this propose flow (`companion_proposal_ids` linkage); coverage evaluated per dependent id | `DEPENDENCY_REQUIRED` naming each uncovered dependent; zero writes — no apply may leave a dangling edge without user consent (FR-002/US1-s3 + mid-flight discard variant). Fail-closed clause per §4 applies identically here. SC-011 path B. |
| C5 | restore ingestion validation | inside the boundary of `_do_apply` ACTION_RESTORE, before any write; single shared service-layer prepare step (D-05) feeding both backends | archive `depends_on` is **newly declared by definition** (restore requires target absent ⇒ no stored base exists — Key Entities L237): every entry must resolve to an existing same-scope active skill at apply time; the field must also parse structurally (§5 verbatim clause). The prepare step additionally re-checks, inside the serialization boundary and before any write: **(i-a) target presence/state** — restore requires its target to be absent; unexpected presence or state ⇒ `RESTORE_REJECTED`, zero writes (FR-013 first sentence / US5-sc2); **(i-b) create-side validator-family re-run on the prepared canonical payload** — failure of any stored-content validation gate ⇒ `RESTORE_REJECTED`, zero writes ('a corrupted/degraded skill cannot pass as mere existence.') | `DEPENDENCY_UNRESOLVED` naming each unresolvable id / the structural defect; zero writes (no active file written, archive kept intact, no version/history row). Applies **regardless of digest presence** — A6's proceed-with-warning path for byte verification never exempts this check (FR-013/US5-s5 triple-pinned L94/L188/L258; SC-014 both variants). |
| C6 | legacy survivor surfacing | read time (`search_skills` computation), no writes ever | surviving base-carried dangling edges are surfaced, not blocked (§6) | n/a — warning + surface obligations (FR-023/SC-012). |

## 2. Comparison semantics (UV-O2b pin — the sole canonical口径)

**Entry-level byte identity.** For every exemption decision under C1/C2/C5:

1. Parse both sides' `depends_on` through the existing normalization (`extract_depends_on` → `parse_depends_on_value`, skill.py L144–167): an ordered, deduped list of valid-slug strings (dedup preserves first occurrence).
2. A proposed entry is **exempt** iff its exact string value occurs in the stored base version's parsed list — per-entry equality, nothing more.
3. Explicitly NOT the comparison口径: whole-document byte equality; serialized-YAML/list-representation equality of the full field; any fuzzy/case/whitespace normalization beyond YAML parse itself.

Consequences (falsifiable): representation changes smuggle nothing — reordering, dedup, flow/block-style or quoting differences affect only per-entry value lookups; an entry that is not in the base list and does not resolve ⇒ refusal; duplicate entries collapse identically on both sides via parse-time dedup. **Fail-closed edge**: if the stored base's frontmatter fails strict parsing (§4 probe), the exemption set is empty — strict validation applies (identical-semantics rule of FR-001/FR-002, R2-M1 binding).

## 3. FR-023 grandfathering triple obligation (pre-feature legacy dangling edges)

For a skill whose current stored base carries unresolvable `depends_on` entries (created under the superseded 002-era allowance — specs/002-delete-dependency L67/L115):

1. **Exemption**: update proposals preserving such an entry per §2 are not rejected for it (C1/C2); new dangling entries never exempt (§2).
2. **Warning obligation**: propose emits a non-blocking warning listing **each** unresolved legacy id, shown with the diff under existing warning semantics; skill remains functional after apply via the exemption (US1-s6).
3. **Surface obligation**: see §6 — machine-readable repair surface on both backends.

No data-migration script: reconciliation is lazy at update/repair time (FR-023). Creating a *new* dangling edge by any path remains hard refusal — absolutism explicitly includes restore ingestion (C5) and, per D-08 wiring, rollback re-ingestion (C1/C2 with base-relative exemption).

**MOVE carryover qualification (triage-r4 pin; consistent with OQ-009 follow-up routing / plan §Observations #2)**: Move is explicitly NOT wired in this batch — `_propose_move` carries frontmatter `depends_on` unchanged into the target scope (pre-existing 002-era semantics, outside F1–F9). Pinned consequences so the absolutism reading stays honest rather than silent: edges carried by a moved skill are (a) surfaced via §6's derived-on-read surface — origin-neutral by construction — and (b) exempt under §2's entry-level comparison on later preservation updates, with the same non-blocking warning obligation as legacy survivors. FR-023 absolutism, as operationalized in this feature, applies to paths that **declare or re-ingest content**: create/update(/rollback) propose+apply (C1/C2) and restore ingestion (C5). Shipped operator-facing documentation carrying the absolutism claim inherits this qualification. Real validation of move-carried edges is follow-up work under OQ-009 — no code change, no spec change in this batch.

**Rejected-alternative memo (triage-r4 FP-P3)**: move-borne edge 之 update-preservation refusal alternative rejected（H2-family soft-lock＋範圍擴張）。

## 4. Fail-closed unparseable-dependent rule (FR-001/FR-002 identical semantics; SC-011 both paths)

Dependent recomputation feeding C3/C4 **MUST NOT silently skip stored skills whose content fails to parse**. Detection may not rely on exceptions alone: `split_markdown` degrades corrupt YAML / non-mapping frontmatter to an empty dict silently (skill.py L96–103), so a fully unparseable skill would read as "no dependencies" without raising. Required behavior:

- A strict parse probe of the raw stored content (frontmatter block parseability + structural `depends_on` extraction) runs per candidate in scope;
- probe failure **or** extraction raise ⇒ the skill is treated as *potentially dependent*;
- a delete whose scope contains such candidates fails closed with an actionable error naming them — on **both** the ordinary scan (C3/SC-011 path A) and the forced-delete companion-coverage computation (C4/SC-011 path B), which share identical semantics per FR-002's binding clause;
- this behavior is stated in operator-facing documentation in the same delivery (FR-001 doc duty — an obligation attached to the fail-closed path, not an exemption permitting exclusion).

## 5. Restore ingestion — R3-F01 binding extension (verbatim)

Design requirement **DR-R3F01** (frozen register #10; triage r3: boxer original text is binding, only identifiers may be named per A9 — semantics must not be rewritten):

> "If an archived version's `depends_on` field fails to parse at apply time, the apply MUST fail closed with the same dependency-family error rather than dropping or ignoring the declarations — the identical-semantics rule of FR-001/FR-002 applies to restore ingestion as well."

Operationalization (D-05): "the same dependency-family error" = `DEPENDENCY_UNRESOLVED` (single shared identifier, §1). The prepare step parses strictly before any write; parse failure ⇒ refusal naming the structural defect (non-list / non-str entry / invalid slug per `parse_depends_on_value` raise conditions), zero writes, both backends observable-identical. This eliminates local's current silent-drop (`local.py` L469–474 catch → declarations evaporate) and closes the raw-copy divergence class (#12 parity falls out structurally when both backends write the shared prepared payload). The shared prepared-payload write path MUST NOT silently coerce degraded archive fields: today's local restore repairs (`description=str(fm.get(\"description\") or \"\")`, `tags=list(raw_tags) if isinstance(raw_tags, list) else []` — local.py restore region at HEAD) are removed from the D-05 prepare path; a degraded value fails step 7 instead of being repaired into clean payload (R3-F01 silent-drop family, adjacent fields). The prepare step reads archive content **and its recorded digest together** inside the serialization boundary — mechanism (`get_archive` extension vs additive side-read) is implement discretion per frozen #12's reserved alternative; observable contract unchanged (HEAD `get_archive` returns `{key, scope, content}` both backends).

**Fault precedence (pinned)**: when multiple faults coexist, D-05's enumerated order governs and the first failure wins. Enumeration (normative): 1. strict archive fetch (absent ⇒ existing PROPOSAL_NOT_FOUND path — code unchanged); 2. target presence/state re-check (§C5 i-a; unexpected state ⇒ `RESTORE_REJECTED`); 3. FR-012 in-archive `name` == storage-key slug (`RESTORE_REJECTED` on mismatch/missing/corrupt identity); 4. recorded-digest verification when present (mismatch ⇒ `RESTORE_REJECTED`; missing ⇒ A6 proceed-with-warning — never a refusal source); 5. strict structural parse of the archived `depends_on` (failure ⇒ `DEPENDENCY_UNRESOLVED` naming the structural defect — DR-R3F01 verbatim clause unchanged); 6. in-scope existence resolution of every entry (unresolvable id ⇒ `DEPENDENCY_UNRESOLVED` naming it); 7. create-side validator-family re-run on the prepared canonical payload (§C5 i-b). Every refusal: zero writes, both backends observable-identical.

**Reachability context (frozen #11 conclusion, recorded for implement visibility)**: structurally broken `depends_on` is **not reachable via legitimate MCP ingest** — structural validation gated create/update since 002 delivery (`_validate_depends_on` → `parse_depends_on_value`, wired at skill.py L264/L317; pinned by existing tests), and archives only snapshot validated bytes. Residual entry = out-of-band corruption only (excluded attacker model, NFR-005). The clause still lands at full binding strength as defense-in-depth: parity + fail-closed posture are required regardless, and the SC-014 unparseable-archive variant seed guarantees identical refusal if a corrupted archive ever surfaces.

## 6. Named machine-readable surface (frozen #4 item 5 / #13 alignment — FR-023 "named at plan stage" resolved)

**Canonical surface**: the `search_skills` tool response. Per-skill record gains field:

| Field | Type | Presence rule | Content |
|---|---|---|---|
| `unresolved_legacy_dependencies` | list[str] | key present **iff** non-empty (conditional presence keeps records lean; tests assert presence+content for seeded legacy bases) | each declared id of that skill's current stored content that does not resolve to an existing same-scope active skill — i.e., surviving legacy dangling edges an operator should repair |

Guarantees: computed service-side at read time from parsed stored content (derived-on-read; no new persisted state, Constitution III safe) ⇒ **identical information on both backends** per NFR-004 for free. SC-012 acceptance targets this surface ("a queried machine-readable surface exposes the surviving legacy edge"); spec US1-s6 L28 and Key Entities L237 were aligned to this name at plan stage (frozen #13; FR-023 itself untouched as normative baseline). Surface boundary pin: this surface lists **extractable declared ids only**. A stored skill whose content fails the strict parse probe (§4 / D-14) contributes no entry here — it is named by delete-side fail-closed errors, never surfaced as a dependency edge (surface ≠ detection boundary; this split is documented operator-facing in the same delivery).

## 7. Zero-write discipline (cross-cutting)

Every refusal in §1 performs all reads/validations **before** the first mutation and writes nothing on failure — no partial skill creation, no dropped stale entries, no archive removal, no status churn, no history row. Local: parse/validate face precedes writes within `restore_skill`'s flow (premise verified at triage r3 closure note ②) and the D-05 prepare step fronts it; sqlite: whole apply runs in one transaction, so a raise rolls back everything. Refused applies leave sibling proposals untouched per FR-011/D-02 batch rules.

## 8. Secret-scanning adjacency (FR-016–FR-018 — behavioral contract; regex text is implement discretion within these family definitions)

- New warning-triggering families (additive to existing `SECRET_RE`, skill.py L29–46; warning semantics unchanged — non-blocking, user confirms at apply): JWT-shaped strings (`eyJ…` two-segment form); AWS secret access keys via credential-context pairing with the 40-char value shape; generic `token`/`secret`/`credential` assignments of sufficient length.
- Negative fixtures: every new family ships curated benign-content fixtures proving zero false positives (FR-017/SC-007) — fixtures are test deliverables, not optional.
- Raw-frontmatter coverage: when a frontmatter block fails YAML parsing, the **raw block text** is included in the scan surface (current `_scan_text` reconstructs from the parsed dict only — skill.py L199–212 — which loses unparseable blocks); wiring point = propose-time scan call sites where raw content is in hand. Existing required-frontmatter validation behavior remains unchanged and order-independent: a proposal failing name-required validation stays rejected regardless of scan outcome (FR-018/US6-s3/Edge L155).
