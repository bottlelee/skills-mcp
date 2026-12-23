# Feature Specification: Boxer Audit Hardening (F1–F9)

**Feature Branch**: `[003-boxer-hardening]`

**Created**: 2026-12-24

**Status**: Draft

**Input**: User description: "fix all your findings" — the nine adversarial audit findings (F1–F9) from the speckit-boxer review of the skills MCP server, with full reproducible evidence in `specs/003-boxer-hardening/boxer-findings.md`. All nine findings are in scope for this feature; per-finding remediation boundaries were fixed by orchestrator adoption decisions recorded in the findings file (notably F4 = align code to constitution without touching its text, and F8 = loopback-by-default bind + documented limitations, with per-proposal apply tokens deferred).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Delete protection that holds end-to-end (Priority: P1) [F1, F2]

As a user of the skills library, I rely on the constitution's unconditional promise that a skill required by another skill is never deleted. Today that promise only holds at propose time: between proposing a delete and applying it, new dependents can appear unnoticed, `force` consent is not remembered, and dependency declarations are never checked for existence — so the whole guard can be silently bypassed through entirely legitimate two-phase flows. After this feature, the protection is re-verified inside the serialization boundary at apply time: a delete with live dependents is refused unless that exact proposal carries recorded user-force consent; every declared `depends_on` entry must name an existing skill in the same scope both when proposing and when applying — dangling edges already carried byte-identically by an existing stored base version remain grandfathered as functional until repaired (FR-023).

**Why this priority**: This violates Principle VI's unconditional wording through the front door (legitimate propose→apply flows), and combined with unchecked dependency ids it makes the library's delete protection untrustworthy end-to-end. Two of three PoC-confirmed findings land here; nothing else can be trusted until this holds.

**Independent Test**: Reproduce the F1 attack sequence (propose delete → add a dependent while pending → apply delete) and the F2 typo sequence (create with `depends_on: ["typo-ed-nonexistent-id"]`), each in both backends: both must now fail closed with specified errors and zero unintended writes, while ordinary deletes of un-depended skills still succeed.

**Acceptance Scenarios**:

1. **Given** a pending delete proposal for skill `b` created when no dependents existed, **When** a create proposal for `c-skill` declaring `depends_on: [b]` is applied during the pending window, and then apply(delete b) runs, **Then** apply(delete b) fails with error code `DEPENDENCY_REQUIRED`, lists the dependent (`c-skill`), performs no deletion, and `b` remains active.
2. **Given** a delete proposal for skill `b` created **without** user insistence (no force consent recorded on the proposal), **When** live dependents exist at apply time, **Then** apply fails with `DEPENDENCY_REQUIRED` — textual insistence in chat or reason fields does not substitute for recorded consent.
3. **Given** a forced delete of skill `b` (`force: true` at propose, consent marker stored on the proposal) with its companion dependent-removal update proposals generated per the existing flow, **When** it is applied and every currently-active dependent is covered by an applied or live-pending companion removal, **Then** the deletion proceeds exactly as before hardening (002 behavior preserved), and the apply path confirms the companion removal updates exist for the proposal set. A mid-flight variant of this guarantee: **Given** a forced delete whose companion dependent-removal update was discarded or expired while pending (so it no longer covers an active dependent), **When** the delete is applied, **Then** apply fails with `DEPENDENCY_REQUIRED` naming each uncovered dependent and nothing is deleted — no apply may leave behind a dangling edge without user consent.
4. **Given** a create or update proposal whose `depends_on` contains an id that does not name an existing skill in the same scope, **When** the proposal is submitted, **Then** it fails with error code `VALIDATION_ERROR` listing the offending ids and no proposal is stored.
5. **Given** a pending create for `c-skill` whose dependency `b` existed at propose time but was deleted before apply (so `c-skill` never counted as a dependent), **When** the create proposal is applied, **Then** apply is rejected with an actionable dependency-family error and nothing is written; under this feature's contract no skill newly *introduces* a dangling declared dependency — surviving legacy dangling edges carried by existing stored bases remain functional per FR-023.

---

### User Story 2 - Audit evidence that survives by default (Priority: P1) [F4]

As an operator relying on the two-phase approval audit chain for compliance spot-checks, I expect proposal reasons and diffs and every apply/discard/prune record to be permanently retained — as the constitution states. Today the shipped defaults prune audit records after 30 days and terminal proposals after 14, silently evaporating that evidence while code comments claim it is "never pruned". After this feature, both retention knobs default to unlimited (0), pruning happens only when an operator explicitly opts in, all documentation describes the real semantics, and concurrent GC cannot silently drop audit lines.

**Why this priority**: Direct contradiction between shipped behavior and a constitutional guarantee (Principles II/III); compliance capability silently decays after 2–4 weeks of normal operation on any default deployment. Constitution text is NOT amended (adopted scope) — the code aligns to it instead.

**Independent Test**: With default configuration, simulate elapsed time beyond the previous defaults and run GC: zero audit records and zero terminal proposals are pruned; then set a positive retention value in a non-default deployment and confirm operator-opt-in pruning still works; verify concurrent append-vs-GC behavior is either provably loss-free or explicitly documented as an accepted window.

**Acceptance Scenarios**:

1. **Given** default configuration, audit history older than 30 days and terminal proposals older than 14 days, and GC has run many times since, **When** a compliance spot-check queries the oldest records, **Then** every record is present and retrievable — nothing was pruned automatically.
2. **Given** an operator explicitly sets the audit and/or proposal retention knobs to positive values, **When** GC runs, **Then** pruning resumes with the established semantics for that explicit choice (knobs preserved, defaults changed only).
3. **Given** any surface (code comments, README, design docs) describing audit/proposal retention, **When** reviewed against shipped behavior, **Then** it accurately states that retention is knob-controlled and defaults to unlimited — no "never pruned"/"pruned after N days" mismatch survives.
4. **Given** GC rewriting the local backend's audit file while another request appends an audit record concurrently, **When** the window closes, **Then** either zero records are lost (concurrency-safe rewrite demonstrable by test) or the residual accepted-loss window is explicitly declared in operator-facing documentation and module docstrings — silent loss in neither case.

---

### User Story 3 - A failed apply never destroys my other pending proposals (Priority: P1) [F5]

As a user reviewing several pending updates for one skill, I expect a failed apply attempt against a stale proposal to affect only that proposal. Today the local backend invalidates sibling proposals immediately — before the outcome of the applied proposal is known — and with no rollback on failure, so a single `PROPOSAL_STALE` rejection vaporizes another user's pending proposal awaiting review. After this feature, sibling invalidation happens only after a successful apply, atomically with the status transition, identically on both backends.

**Why this priority**: PoC-confirmed data-loss-of-intent bug in the default backend (local): any failed apply harms unrelated pending work and breaks local/sqlite parity. It also undermines trust in the two-phase queue itself.

**Independent Test**: Two pending updates `u1`, `u2` for one skill; invalidate `u1`'s base; apply(`u1`) → fails; then inspect: `u1` still pending, `u2` untouched (status and content) on both backends. Retry after rebasing succeeds with no collateral damage.

**Acceptance Scenarios**:

1. **Given** two pending update proposals for the same skill whose bases are stale, **When** apply of one fails (`PROPOSAL_STALE` or any other error), **Then** every other proposal's status is byte-identical to before the attempt, on both local and sqlite backends.
2. **Given** an apply that succeeds, **When** it commits, **Then** sibling invalidation and the applied-status transition land together as one all-or-nothing batch — no intermediate state where a sibling is invalidated but nothing was applied.

---

### User Story 4 - Proposal storage stays bounded under proposal spam (Priority: P2) [F3]

As an operator, I expect the skill store not to grow without bound from clients that propose forever and never apply. Today expired pending proposals are never reaped by GC (both backends skip them unconditionally), abandoned pendings live forever, there is no cap on the number of unresolved proposals per scope, and GC itself only runs after a successful apply — so a proposal-spamming agent can inflate storage monotonically at up to ~100 KB per proposal. After this feature, a configurable per-scope limit rejects further proposes with a capacity-family error once reached, and pendings past expiry plus a grace window are marked expired and become prunable under operator retention settings.

**Why this priority**: Slow disk-exhaustion DoS against the store from a semi-trusted agent (the exact threat model), on both backends. P2 rather than P1 because growth is slow, per-scope blast radius is mostly self-inflicted, and PoC status is theoretical (unlike F1/F2/F5).

**Independent Test**: Drive an adversarial propose loop that never applies: proposals are accepted until the configured unresolved-per-scope limit, then rejected with a capacity error; nothing beyond cap × max proposal size accumulates while pendings stay actionable. Separately, simulate a pending far past expiry + grace and confirm both backends report it expired under GC.

**Acceptance Scenarios**:

1. **Given** the per-scope unresolved-proposal limit is set to N (default 500, see Assumptions), **When** a client submits N+1 proposals without applying any, **Then** the first N are accepted and the (N+1)-th fails with a capacity-family rejection error in the same class as `CAP_REACHED`, no proposal stored.
2. **Given** a pending proposal whose expiry is older than TTL + 7 days grace, **When** GC runs, **Then** it is marked expired (terminal) on both backends and becomes eligible for retention-based pruning when an operator has configured positive retention; while within the grace window or before its expiry it remains fully actionable.
3. **Given** a pending proposal that was merely slow to be applied but is still within its validity, **When** GC runs for unrelated reasons, **Then** it is never marked expired, invalidated, or pruned (no premature reclamation).

---

### User Story 5 - Restore cannot overwrite the wrong skill and keeps history honest (Priority: P3) [F6]

As an operator using rollback/restore, I expect a restore to write exactly the archived version back to exactly the archived skill's id — nothing else. Today the local backend trusts the frontmatter name inside the archive file (so out-of-band tampering redirects the overwrite), overwrites without re-verifying the target exists under lock, and records no history row for the restored version (the sqlite backend does) — leaving the rollback index contradicting the files on disk. After this feature, restore asserts identity against its own storage key, re-validates target presence inside the serialization boundary, verifies a recorded content digest, and keeps both backends' histories equivalent.

**Why this priority**: LOW severity per findings: exploitation requires out-of-band archive tampering (the MCP surface cannot reach it — archives are canonically written by the server), but it is cheap to close and removes a backend-parity break plus a confusing rollback-index inconsistency on normal paths.

**Independent Test**: Apply a restore from an archive whose frontmatter name differs from its key slug → refused, zero writes; apply a legitimate restore → the restored version appears in both backends' version/rollback indexes consistently with the versions files present.

**Acceptance Scenarios**:

1. **Given** an archived version whose stored frontmatter `name` does not equal the slug recorded in its archive key, **When** propose(restore) is applied, **Then** apply raises and refuses; no active skill file is written or overwritten.
2. **Given** a restore of skill `e` where `e` no longer exists as expected at apply time (or existence changed under lock), **When** apply runs, **Then** the target's presence/state is re-validated inside the serialization boundary before any overwrite; an unexpected state fails the apply rather than blind-writing.
3. **Given** a successful restore, **When** inspected afterward on both backends, **Then** a history row exists for the restored version and the rollback index agrees with the versions files actually present (no `VERSION_NOT_FOUND` vs existing-file contradiction).
4. **Given** an archive recorded with a content digest, **When** restore reads it and bytes mismatch, **Then** apply refuses; given a legacy archive without a recorded digest, **Then** restore proceeds with a warning (see Assumptions).

---

### User Story 6 - Secret scanning catches the leak formats people actually paste (Priority: P3) [F7]

As a user shown a propose diff before consenting, I expect the secret scanner to warn me when content contains common credential material. Today it misses JWT-shaped strings (`eyJ…`), AWS secret access keys (40-char — only the `AKIA…` id form is covered), and generic `token=`/`secret:`-style assignments; a frontmatter block that fails YAML parsing also silently escapes scanning entirely. After this feature, these families are warning-triggering patterns with false-positive controls, and unparseable frontmatter text still feeds the scanner as raw text.

**Why this priority**: LOW severity — two-phase human review remains the backstop (constitution), and today's gap is masked by required-frontmatter validation for the YAML case; but leaked-credential ingest currently produces zero warnings on three of the most common formats, making manual review the only defense with no signal at all.

**Independent Test**: Propose content containing each new family's representative sample → warning shown alongside the diff; run a curated benign corpus through the scanner → zero warnings from the new patterns; propose an update whose frontmatter fails YAML parsing but whose raw block contains a secret pattern → warning emitted.

**Acceptance Scenarios**:

1. **Given** proposal content containing a JWT-shaped string, an AWS-secret-style 40-char value in credential context, or a generic token/secret/credential assignment of sufficient length, **When** the propose is validated, **Then** a secret-scan warning is produced and shown with the diff (non-blocking; user still confirms at apply per existing semantics).
2. **Given** a curated corpus of benign content that must not trigger the new patterns, **When** scanned, **Then** zero false-positive warnings — the fixtures ship as part of this feature's tests.
3. **Given** frontmatter text that fails YAML parsing, **When** secret scanning runs, **Then** the raw block text is included in the scan surface; existing required-frontmatter validation behavior is unchanged (scanning neither weakens nor replaces it).

---

### User Story 7 - HTTP deployment safe by default, honest about its limits (Priority: P3) [F8]

As an operator exposing the MCP server over HTTP, I expect a fresh default start not to be reachable from the network until I deliberately choose that. Today the default bind is `0.0.0.0` and nothing documents that the two governance cornerstones of this system are unverifiable by the server over shared-token HTTP: apply-time consent is purely a client-side convention, and a single bearer token gives no per-client attribution (audit session/reason fields are caller-self-reported). After this feature, default bind is loopback with an explicit configuration required for anything else, and operator documentation states those limitations plainly.

**Why this priority**: LOW/architectural per findings; the remediation was deliberately narrowed by adoption decision — per-proposal apply tokens (server-verifiable consent) are a large rework explicitly deferred to a future feature; only default-bind hardening + documented honesty land here, with auth semantics (`MCP_SKILLS_HTTP_TOKEN`, unauthenticated `/health`) frozen.

**Independent Test**: Start the server with no host configuration → confirm it is unreachable from a non-loopback client while loopback works and `GET /health` responds; start again with an explicit host setting → binds as configured; grep operator docs for the two limitation statements (FR-020).

**Acceptance Scenarios**:

1. **Given** default configuration, **When** the HTTP server starts and a client outside the loopback interface attempts to connect, **Then** the connection fails while local clients and `GET /health` behave exactly as before.
2. **Given** an operator explicitly configures a non-loopback bind host, **When** the server starts, **Then** it binds there and the documented governance limitations (FR-020) apply in full; an invalid host value fails startup with a clear error rather than silently falling back.
3. **Given** README/design documentation for operators, **When** reviewed after this feature, **Then** both limitations are stated explicitly: apply consent is a client-side convention the server cannot verify; shared bearer tokens provide no per-client attribution in audit records.

---

### User Story 8 - Tool-layer errors that name the problem, not the internals (Priority: P3) [F9]

As an agent developer calling the MCP tools, I expect clear validation errors when I omit a required parameter — today the `...` sentinel leaks through as an actual value and produces baffling messages like `INVALID_SCOPE: unknown scope Ellipsis`; unexpected internal failures additionally echo exception details back to callers. After this feature, missing/invalid required parameters produce named-parameter validation errors at the tool boundary (sentinels never reach the service layer), and unexpected internals return a stable generic error with full diagnostics confined to server logs.

**Why this priority**: LOW severity — no direct security consequence; purely error-quality plus minor information leakage. Cheapest fix in the batch, so it rides along once everything else is scheduled.

**Independent Test**: Call each write tool omitting one required parameter and again passing explicit null → both return validation errors naming the parameter; force an internal fault → response carries only the generic internal-error code with truncated/genericized detail while the server log holds the full traceback.

**Acceptance Scenarios**:

1. **Given** a tool call that omits a required parameter (or passes an explicit null where a value is required), **When** handled, **Then** the response is a validation error naming that exact parameter; no sentinel/placeholder token appears in any user-visible message and nothing placeholder-like reaches service-layer logic or downstream error paths.
2. **Given** an unexpected internal exception during any tool call, **When** the response is formed, **Then** it carries the stable generic internal-error code with at most a short type-name token and truncated/genericized detail; the full traceback and original message are recorded in server-side logs only.

---

### Edge Cases

- **TOCTOU windows everywhere**: every check introduced or hardened by this feature (delete-dependents, dependency existence, restore identity/presence/digest) MUST execute inside the per-operation serialization boundary — a check performed outside lock/transaction does not satisfy its requirement (this is precisely how F1/F2 were proven).
- **Force consent persistence**: the recorded force marker must survive store round-trips and server restarts; absence of the marker means "not forced" regardless of what reason text or chat messages claim.
- **Deliberate tightening vs 002-delete-dependency**: that spec allowed dangling `depends_on` entries at create time ("does not (yet) exist"). This feature intentionally reverses that allowance — FR-003/FR-004 make declared dependencies a verified graph edge, not an advisory annotation. Any later opt-out (e.g., an explicit allow-dangling flag) would be a future addition; it is deliberately NOT part of this batch. Scope-locality tests must adapt their seeding accordingly: `test_dependency_guard.py`'s cross-scope dangling seed either becomes a same-scope-target seed or is repurposed as a negative test asserting the new refusal (legacy dangling *base* edges themselves stay functional per FR-023).
- **Cap accounting under unlimited retention defaults**: expired-but-not-yet-pruned pendings keep counting toward the per-scope unresolved cap until pruned or discarded, so a spamming agent can exhaust its own scope's quota (self-inflicted blast radius — acceptable under the threat model); operator levers are discard and the retention knobs.
- **GC trigger cadence unchanged in this batch**: expired-marking rides existing best-effort GC invocation points; the immediate bound against never-applied proposal spam comes from the pending cap, not from more frequent GC (see Assumptions).
- **Partial sibling batches**: the status-transition batch that accompanies a successful apply (applied-status + sibling invalidations) must itself be all-or-nothing — no torn state where some siblings are invalidated and the applied status is not.
- **Legacy archives without content digest**: restore proceeds with a warning instead of refusing, so pre-existing installations keep working; strict verification applies to any archive recorded by this feature onward (see Assumptions).
- **Explicit null vs omitted parameter**: both produce named-parameter validation errors; whether the wording distinguishes "missing" from "explicitly empty" is left to plan, behavior class is identical.
- **Unparseable frontmatter + secrets**: raw-block scanning must not mask the existing required-frontmatter rejection — a proposal failing name-required validation stays rejected regardless of scan outcome; order-independent guarantees both hold.
- **Operator opts into external HTTP bind**: no per-client attribution or server-verifiable consent appears silently; the FR-020 documentation applies with full force and auth behavior (`MCP_SKILLS_HTTP_TOKEN`, `/health`) is frozen by this feature.

## Requirements *(mandatory)*

### Functional Requirements

**Delete-protection integrity (Story 1 / F1, F2)**

- **FR-001** [F1]: The system MUST recompute the set of active dependents of a skill targeted for deletion at apply time, inside the serialization boundary (lock/transaction), rather than relying solely on the propose-time check. If dependents exist and the proposal does not carry recorded user-force consent, applying the delete MUST fail with `DEPENDENCY_REQUIRED` and perform no writes; the error message MUST list the dependent skills. Dependent recomputation MUST NOT silently skip skills whose stored content fails to parse: such a skill is treated as *potentially dependent*, so a delete whose scope contains unparseable candidates MUST fail closed with an actionable error naming them — or exclude those candidates through explicitly documented behavior; silent skipping is incompatible with this feature's delete-protection guarantee.
- **FR-002** [F1]: When a delete is proposed with explicit user insistence (`force: true`), the force consent MUST be persisted as part of the proposal record (surviving store round-trips) so apply can distinguish it later; proposals without the recorded marker are never treated as forced. On applying a forced delete, the system MUST recompute the set of currently active dependents inside the serialization boundary: every such dependent MUST be covered by either an already-applied companion dependent-removal update or a live pending companion proposal from this propose flow — otherwise apply MUST fail with `DEPENDENCY_REQUIRED` naming each uncovered dependent. No apply may leave behind a dangling dependency edge that the user did not consent to; existing 002 forced-delete behavior is preserved otherwise unchanged.
- **FR-003** [F2]: Every entry in `depends_on` of a create or update proposal MUST name a skill that exists in the same scope at propose time, except for entries byte-identically carried over from the stored base per FR-023; a violation MUST fail validation with error code `VALIDATION_ERROR` listing the offending ids, and no proposal is stored. (This intentionally tightens the prior dangling-id allowance documented in 002-delete-dependency.)
- **FR-004** [F2]: At apply time of any create/update proposal declaring dependencies, existence of every declared dependency MUST be revalidated inside the serialization boundary; if any is missing, apply MUST fail with an actionable dependency-family error code (exact identifier resolved at plan stage per Assumption A9) naming the missing dependency and nothing may be written (no partial skill creation, no silent dropping of the stale entry). The FR-023 legacy exemption applies: entries identical to those already present in the stored base are exempt from this revalidation.

**Retention & audit durability (Story 2 / F4)** — scope fixed by adoption decision: align code to constitution, do NOT amend constitution text.

- **FR-005** [F4]: The default audit-retention setting (`MCP_SKILLS_AUDIT_KEEP_DAYS`) MUST change from 30 to 0; value `0` MUST mean audit records are never pruned regardless of age. Positive operator-set values retain their existing pruning semantics (knob preserved for explicit choice).
- **FR-006** [F4]: The default terminal-proposal retention setting (`MCP_SKILLS_PROPOSAL_KEEP_DAYS`) MUST change from 14 to 0 with identical `0` = never-prune semantics; positive values retain existing semantics.
- **FR-007** [F4]: Every product surface describing audit/proposal retention (code comments currently claiming "never pruned" or fixed-day pruning, README, design docs) MUST be corrected in the same change to state accurately: retention is controlled by operator-configurable knobs and defaults to unlimited. Operator-facing retention documentation MUST additionally declare that setting a positive retention value knowingly deviates from the Constitution's permanent-retention guarantee (Principle II) and constitutes an explicit operator decision; this deviation declaration ships with the knob documentation itself. This feature does not amend the constitution text nor change any default value (default `0` = unlimited is maintained).
- **FR-008** [F4]: The local backend's audit-file rewrite during GC MUST NOT silently drop concurrently appended audit records: either appends are serialized so zero records can be lost (demonstrable by a concurrency test), or the residual accepted-loss window is explicitly declared in operator-facing documentation and the relevant module docstrings. Silent loss without declaration is prohibited on both paths.

**Bounded proposal storage (Story 4 / F3)** — applies to BOTH backends with identical behavior.

- **FR-009** [F3]: A pending proposal whose expiry lies further in the past than a grace window of TTL + 7 days MUST be transitioned to an expired terminal state when best-effort GC next runs, on both backends; once expired it becomes eligible for retention-based pruning under operator-configured retention settings. Proposals still within validity or within the grace window remain fully actionable and are never reclaimed early.
- **FR-010** [F3]: The system MUST enforce a configurable maximum number of unresolved (pending) proposals per scope; when the limit is reached, further proposes MUST be rejected with a capacity-family error in the same class as `CAP_REACHED`, storing nothing. *Unresolved* means any proposal not in a terminal state — explicitly including expired-marked-but-not-yet-pruned pendings (see Edge Case "Cap accounting under unlimited retention defaults"). Cap counting comprises the scope's existing unresolved proposals plus the ones the current call would create, and each propose is a fail-before-store atomic unit: this includes a forced delete's companion update set, where if any part of that set would exceed the cap nothing in the set is stored — preserving the no-half-created-proposal-set invariant. The pending-cap rejection error MUST be distinguishable from the active-skill `CAP_REACHED`; its exact identifier (and the knob name) are resolved at plan stage per Assumption A9 and are stated here as a new machine-matchable contract attribute. Default value and knob naming per Assumptions; `0` semantics reserved for unlimited only as an explicit operator choice.

**Apply-failure safety (Story 3 / F5)**

- **FR-011** [F5]: Invalidation of sibling pending proposals for the same skill MUST occur only after the applied proposal has committed successfully, and must land atomically together with its applied-status transition as one all-or-nothing batch. Any apply failure (including `PROPOSAL_STALE`) MUST leave every other proposal's status byte-identical, on both local and sqlite backends; observable behavior across backends MUST be identical for this guarantee.

**Restore integrity (Story 5 / F6)**

- **FR-012** [F6]: Applying a restore MUST assert that the archived version's frontmatter `name` equals the slug recorded in its own archive storage key; on mismatch it MUST raise and write nothing.
- **FR-013** [F6]: Restore MUST revalidate the target skill's presence/state inside the lock/transaction before overwriting anything — this revalidation includes a validator re-run on the stored content, so a corrupted/degraded skill cannot pass as mere existence; an unexpected state fails the apply rather than performing a blind overwrite.
- **FR-014** [F6]: After a successful restore, both backends MUST have a history record for the restored version such that the rollback/version index agrees with the version files actually present (local backend aligned to existing sqlite behavior).
- **FR-015** [F6]: Archived versions MUST record a content digest at archive time; restore MUST verify stored bytes against it and refuse on mismatch. Legacy archives lacking a recorded digest follow the documented proceed-with-warning path (Assumptions).

**Secret-scanning coverage (Story 6 / F7)**

- **FR-016** [F7]: Secret scanning MUST additionally warn on: JWT-shaped strings (`eyJ…` two-segment form), AWS secret access keys detected via credential-context pairing with the value shape, and generic `token`/`secret`/`credential` assignments of sufficient length — surfaced as a warning shown with the diff under existing non-blocking semantics (user confirms at apply).
- **FR-017** [F7]: Every new scanning pattern MUST ship with negative fixtures demonstrating no false positives on benign content; those fixtures are part of this feature's test deliverables.
- **FR-018** [F7]: Frontmatter blocks that fail YAML parsing MUST still be fed to secret scanning as raw text; existing required-frontmatter validation behavior remains unchanged (defense-in-depth, not a validator replacement).

**HTTP deployment surface (Story 7 / F8)** — scope fixed by adoption decision: loopback default + documented limitations; per-proposal apply tokens are out of this batch.

- **FR-019** [F8]: The HTTP server MUST bind to the loopback address by default, covering both `127.0.0.1` and `::1` (dual-stack where available); binding any other address requires an explicit operator setting (`MCP_SKILLS_HTTP_HOST`, per Assumption A7), which MAY specify either IP family. An invalid explicit value MUST fail startup with a clear error rather than silently falling back. Upgrade documentation MUST state that previous network-exposed deployments require explicit configuration after this change. Auth semantics are frozen: bearer-token behavior unchanged, `GET /health` remains unauthenticated for the container healthcheck.
- **FR-020** [F8]: Operator-facing documentation (README/design docs) MUST explicitly state both governance limitations instead of implementing server-side enforcement this batch: (a) apply-time user consent is a client-side convention the server cannot verify; (b) a shared bearer token provides no per-client attribution — audit session/reason fields are caller-self-reported.

**Tool-boundary error quality (Story 8 / F9)**

- **FR-021** [F9]: A tool call omitting a required parameter, or passing an explicit null where a value is required, MUST produce at the tool boundary a validation error naming that exact parameter; sentinel/placeholder values MUST NOT propagate into service-layer logic or appear in any user-visible message.
- **FR-022** [F9]: Unexpected internal failures MUST return a stable generic internal-error response containing at most a short exception-type token and truncated/genericized detail; the full traceback and original exception details MUST be recorded server-side (logs) only, not returned to callers.

**Legacy dangling-edge reconciliation (Story 1 / F2 — added in revision round 2 per triage verdict H2)**

- **FR-023** [F2]: A skill that already exists in the store whose current active version carries a `depends_on` entry not resolvable in its scope (created under the prior allowance) remains valid and fully functional. Strict validation applies to newly declared entries only: an update proposal MUST NOT be rejected solely because it preserves, byte-identically, a dangling entry present in the skill's current base version; instead the propose emits a non-blocking warning listing each unresolved legacy id (shown with the diff per existing warning semantics). Apply-time revalidation (FR-004) likewise exempts entries identical to those already present in the stored base. The server MUST surface surviving legacy dangling edges (index output or list-skills response) so operators can repair them; creating a *new* dangling edge by any path remains a hard `VALIDATION_ERROR` refusal. No data-migration script is required — reconciliation is lazy, at update/repair time.

### Non-Functional Constraints & Regression Guards

- **NFR-001** *(Constitution Principle I — delivery gate)*: Every behavior hardened by this feature MUST ship with tests in the existing layered structure (unit / integration / e2e); `make test` — build image, run pytest inside the container, real uvicorn over real ports exercising `/mcp` and `/sse` with a real SDK client — all-green is the single delivery/CI verdict. Host-side-only runs do not count.
- **NFR-002** *(Verified defenses MUST NOT regress)*: The following audited protections are regression-guarded by this feature; breaking any of them fails delivery: `_safe_child` path-traversal guards; index/history cell escaping; HTTP fail-closed auth with constant-time comparison; sqlite `BEGIN IMMEDIATE` single-transaction apply + WAL/`busy_timeout`; uuid4 proposal ids; metadata 2 KB caps; py3.14 difflib shim.
- **NFR-003** *(Two-phase approval invariant)*: No requirement in this feature permits any write to the skills store outside propose → full-diff shown → explicit user consent → apply, and no hardening step may introduce server-side auto-archive or auto-update behavior (Principles II/IV).
- **NFR-004** *(Backend parity)*: Every hardened guarantee MUST be observably identical on both the local and sqlite backends; divergences introduced or left by this feature are defects.
- **NFR-005** *(Threat model carried over unchanged)*: Mitigations target a semi-trusted agent (possibly injected/buggy) acting through the MCP surface against operator-controlled FS/SQLite storage; OS-level malicious-user hardening is not assumed or required.

#### Finding → Requirement Traceability

| Finding | Severity | Requirements | Stories / SCs |
|---------|----------|--------------|---------------|
| F1 apply-delete skips dependency re-check (TOCTOU) | MEDIUM | FR-001, FR-002; NFR-003 | US1; SC-001, SC-002 |
| F2 `depends_on` entries not existence-checked | MEDIUM | FR-003, FR-004, FR-023; NFR-004 | US1 (scenarios 4–5; SC-001 covers the apply-time dependency-disappearance scenario 5) |
| F3 expired pendings never GC'd + no pending cap | MEDIUM | FR-009, FR-010 | US4; SC-004 |
| F4 retention defaults contradict "permanently retained" + GC loss window | MEDIUM | FR-005–FR-008 | US2; SC-003, SC-005 |
| F5 local backend has no transaction semantics for sibling invalidation | MEDIUM | FR-011 | US3; SC-006 |
| F6 restore trusts archive name, skips history/digest checks | LOW | FR-012–FR-015 | US5; SC-001 |
| F7 secret-scanning coverage gaps + YAML-fallback blind spot | LOW | FR-016–FR-018 | US6; SC-007 |
| F8 default bind 0.0.0.0, shared token, client-side-only consent | LOW | FR-019, FR-020 (tokens deferred) | US7; SC-008 |
| F9 sentinel leaks into service + INTERNAL_ERROR detail leakage | LOW | FR-021, FR-022 | US8; SC-009 |

### Key Entities *(include if feature involves data)*

- **Proposal**: A pending change to the skills library awaiting user consent (action, scope, skill id, reason, base/content digests, unified diff, optional extra fields). After this feature a proposal additionally carries: an optional recorded force-consent marker (delete actions), an expiry independent of GC cadence with an expired terminal state past TTL + grace, and it counts toward its scope's unresolved-proposal cap.
- **Declared dependency**: A `depends_on` entry — a skill id naming another active skill in the same scope; every *newly declared* edge is verified to resolve at both propose-time and apply-time and is a load-bearing input to delete protection, not an advisory annotation. Dangling edges surviving from pre-feature stored base versions remain valid and functional per FR-023's grandfathering until repaired: exempted byte-identically on update (non-blocking warning), surfaced for operator repair in index/list output.
- **Audit record**: An append-only compliance evidence line (apply/discard/prune, proposal reason + diff). From this feature it defaults to infinite retention; pruning occurs only on explicit operator configuration, and no GC path may silently drop records.
- **Archived version**: A stored snapshot of a skill superseded/deleted/restorable, with metadata that from this feature includes a content digest used to verify bytes at restore time.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** [F1–F7]: 9/9 documented attack triggers in `boxer-findings.md` fail closed — replaying each finding's trigger sequence yields the specified refusal/error and zero unintended state changes, demonstrated by regression tests added with this feature (executed under the container gate).
- **SC-002** [F1/F5 guard]: Zero false rejections on legitimate flows: existing dependency-guard happy paths (unforced delete of un-depended skill; forced delete with companion removals) and previously passing suites except tests that encode the superseded dangling-id allowance (identified by name at plan time, e.g. the scope-local seed in `test_dependency_guard.py`) remain green unchanged; any modified legacy test MUST be listed with the reversal rationale in the tasks deliverables.
- **SC-003** [F4]: On a default-configuration store, simulated elapsed time beyond the former defaults (> 30 days for audit records, > 14 days for terminal proposals) results in exactly 0 records pruned; every historical record remains retrievable for spot-checks.
- **SC-004** [F3]: An adversarial propose-loop that never applies is stopped at the configured unresolved-per-scope limit with a pending-cap rejection error (in the `CAP_REACHED` class but distinguishable from active-skill caps; exact identifier per Assumption A9) on proposal N+1, and no unbounded storage growth beyond cap × max-proposal-size occurs within the grace window; pendings older than TTL + 7 days are reported expired by both backends after GC.
- **SC-005** [F4]: The audit-vs-GC concurrency outcome is in exactly one of two shipped states — provably zero loss under a concurrency test, or an explicitly documented accepted-loss window (operator docs + module docstrings); the undocumented middle state ships 0 times.
- **SC-006** [F5]: After any failed apply with sibling pendings present, 100% of other proposals' stored state is byte-identical to before the attempt on both backends; a corrected retry then succeeds cleanly.
- **SC-007** [F7]: The three new pattern families flag 100% of their representative leak fixtures AND produce 0 false positives across the curated benign corpus (both fixture sets ship with tests).
- **SC-008** [F8]: With default settings, a non-loopback client's connection attempt to the HTTP server fails 100% of trials while loopback clients — including an IPv6 `::1` connectivity trial wherever the platform provides one — and `GET /health` are unaffected; external exposure requires explicit configuration (the override covers either IP family); auth/health regression suites stay green.
- **SC-009** [F9]: Every required-parameter omission/null case returns, in one round trip, an error naming the offending parameter with no placeholder tokens visible to callers; internal-failure responses contain no exception detail beyond the truncated type token, and 100% of forced-fault cases yield a full traceback recoverable from server logs.
- **SC-010** *(Delivery gate, Principle I)*: `make test` (container build + in-container pytest incl. real uvicorn `/mcp` + `/sse` e2e) is all-green on the delivered branch — this is the sole delivery/CI verdict for the feature.

## Scope & Out-of-Scope

**In scope (explicitly, to prevent under-reading)**: every F1–F9 remediation as bounded by the adoption decisions above — apply-time dependent revalidation + persisted force consent; dependency existence validation at propose and apply with FR-023 grandfathering of pre-existing legacy dangling edges; expired-pending marking + per-scope pending cap; retention defaults moved to unlimited with documentation/comment alignment, deviation declaration, and audit-loss-window resolution; sibling-invalidation ordering fix on both backends; restore identity/presence/history/digest hardening; secret-pattern expansion with false-positive fixtures + raw-frontmatter scanning; loopback-default HTTP bind (IPv4 + IPv6) + governance-limitation documentation; tool-boundary parameter validation + internal-error detail containment. New tests are mandatory for all of the above (NFR-001), and both backends are always in play (NFR-004).

**Explicitly out of scope**:

- Per-proposal apply tokens / server-verifiable user consent at apply time (F8 deferred by adoption decision) — replaced this batch by the documentation requirement FR-020.
- Any amendment to `.specify/memory/constitution.md` or its principles; code aligns to the constitution, never the reverse (F4 adopted direction).
- Changes to the two-phase approval flow itself, audit-chain schema beyond what findings require, storage-layout redesign, new transports/endpoints, and auth-model changes — bearer-token semantics (`MCP_SKILLS_HTTP_TOKEN`) and unauthenticated `/health` are frozen by this feature.
- Host-side-only verification as delivery evidence (Principle I is unchanged) and any performance tuning beyond the bounded-storage guarantees stated above.
- Fixes for defects outside F1–F9 discovered during implementation: record them for a follow-up batch instead of expanding this feature's surface.

## Assumptions

Defaults adopted under HYPERDRIVE ON (no user questions asked); each is a binding default contract for planning/implementation unless the orchestrator ledger overrides it.

- **A1 — *New* dangling dependencies are rejected, with no escape hatch this batch; pre-existing ones follow FR-023** [F2]: Newly declared `depends_on` entries must resolve to existing same-scope skills at propose time; validation fails with `VALIDATION_ERROR`. The findings' alternative (an explicit allow-dangling opt-in + warning) is deliberately NOT included now — adding it later is backward-compatible, the reverse tightening would not be. Dangling edges already carried by stored base versions from before this feature are neither migrated nor purged: they stay valid and functional under FR-023's grandfathering (byte-identical exemption on update, non-blocking warning, surfaced for repair), so no data-migration script is required. *(Open question Q1 — resolved by triage r1 verdict H2; see `triage-log.md`.)*
- **A2 — Apply-time dependency failures refuse whole proposals**: when FR-004 fails at apply, the entire proposal is rejected with an actionable error; there is no partial write and no automatic removal of stale entries from proposed content (the user re-propose after fixing). *(Design point for plan.)*
- **A3 — Pending-proposal cap defaults to 500 unresolved per scope**: rationale — active-skill caps default to 50, so a single scope with > 500 outstanding un-applied proposals is pathological even under burst; at ~100 KB max per proposal this bounds worst-case growth to roughly 50 MB/scope. The knob accepts any positive value; `0` = unlimited only as an explicit operator choice (mirroring the active-skill cap convention). Knob naming, and the pending-cap rejection's error identifier — a new machine-matchable contract distinguishable from active-skill `CAP_REACHED`, resolved at plan stage per A9 without altering the behavioral contract. *(Open question Q2 — default value was unspecified by findings; triage r1 verdict M1(b) confirmed the naming deferral.)*
- **A4 — GC trigger cadence is NOT changed in this batch**: expired-marking (FR-009) rides existing best-effort GC invocation points; the immediate bound against never-applied spam comes from the pending cap (FR-010). Adding propose-time or list-time GC triggers would widen the change surface for marginal gain given the cap. *(Open question Q3.)*
- **A5 — Audit-loss resolution decision rule** [F4]: prefer serializing appends against the scope lock during local GC rewrite ONLY IF a concurrency test at implementation time demonstrates it is deadlock-free; otherwise take the findings' fallback and declare the accepted-loss window in operator docs + module docstrings (FR-008 makes exactly one of these mandatory — never neither). *(Open question Q4.)*
- **A6 — Legacy archives restore with warning**: archives created before this feature carry no recorded content digest; restore skips verification for them (with a warning) instead of refusing, keeping existing installations functional; strict verification applies from the first archive written by this feature onward.
- **A7 — `MCP_SKILLS_HTTP_HOST` is the sole bind override in this batch**: unset → loopback default covering both `127.0.0.1` and `::1` (dual-stack where available); set to any valid address → bind there, with the explicit value MAY specifying either IP family; set to an invalid value → startup fails with a clear error (no silent fallback). No per-interface allowlists or proxy awareness this batch. Upgrade documentation states that previous network-exposed deployments require explicit configuration after this change (FR-019).
- **A8 — INTERNAL_ERROR contract change is accepted** [F9]: clients that parsed detailed exception text from responses lose that; operators diagnose via server logs. The stable error code identifiers themselves (`VALIDATION_ERROR`, `DEPENDENCY_REQUIRED`, `CAP_REACHED`-class, internal-error code) remain machine-matchable contracts and are not reworded by this feature.
- **A9 — Error codes and configuration knobs named in this spec are product-level observable contracts**, consistent with project precedent (002's spec names `DEPENDENCY_REQUIRED`; the constitution itself names environment knobs). Final naming of brand-new identifiers (pending-cap knob, expired-state representation) is resolved at plan stage without altering the behavioral contract stated here.
- **A10 — Threat model carried over verbatim from the findings preamble**: semi-trusted agent via the MCP surface against operator-controlled storage; no OS-level malicious user assumed; PoC evidence in `boxer-findings.md` (incl. `/tmp/opencode/boxer-poc.py`) is reproducible acceptance material for SC-001.