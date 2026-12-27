# Contract: Proposal Lifecycle & Bounded Storage (FR-005–FR-011)

Normative statements for proposal statuses, expiry/grace, GC marking, the pending cap, sibling-invalidation ordering, and retention/audit durability. Both backends identical in observable behavior (NFR-004). Vocabulary source of truth: spec Key Entities L236; entity representations in `../data-model.md`.

## 1. Status vocabulary & transitions (frozen)

Recorded statuses are exactly: `pending`, `applied`, `discarded`, `invalidated`, `expired`. Terminal = all but `pending`. "pruned" is a retention event (physical delete + `op=prune` audit), never a stored status. **Live-pending** ≡ recorded status exactly `"pending"` — the sole test used by FR-002 companion-liveness and every actionable-proposal check. No sixth status string may be introduced (grep-audited consistent at HEAD; state machine in `../data-model.md` §1.1).

## 2. Expiry & grace arithmetic (FR-009 — OQ-008 ★ resolution pinned)

Notation: `expires = created + MCP_SKILLS_PROPOSAL_TTL_HOURS` (existing, service.py L249); grace window G = 7 days; `now` evaluated at GC run.

| Rule | Formula / statement | Authority |
|---|---|---|
| GC expired-marking condition | mark a `pending` proposal `expired` ⟺ `now > expires + G` (equivalently: age-from-created > TTL + 7d) — best-effort GC, existing invocation points only (A4: cadence NOT widened this batch) | FR-009 L178; SC-004 ("older than TTL + 7 days"); Edge "GC trigger cadence" L151（Tension honestly recorded per research.md R9 triage-r4 note: FR-009 first sentence / US4-s2 literally admit the double-counted TTL reading; SC-004 verbatim ＋ Edge cap-accounting prompt counting break the tie toward this formula — binding, not to be re-litigated.） |
| Never reclaim early | proposals within validity (`now ≤ expires`) or inside grace (`expires < now ≤ expires + G`) are never marked, invalidated, or pruned by GC | FR-009; US4-s3 |
| Apply-time behavior unchanged | lazy expiry refusal of past-expiry pendings at apply (existing `PROPOSAL_EXPIRED` path, service.py L647–651) stays exactly as shipped — FR-009 governs GC marking + pruning eligibility, not this pre-existing refusal; "actionable" in FR-009 means never *reclaimed*, within-validity proposals remain fully applicable | D-06 / research.md R9 |
| Pruning eligibility after marking | an `expired` record becomes retention-prunable under **positive** proposal-retention settings only (default 0 ⇒ never); until pruned/discarded it keeps counting toward the pending cap (§3) | FR-009; Edge "Cap accounting" L150; Key Entities L236 |

Marking is persisted identically on both backends (sqlite `proposals.status`; local proposal JSON `"status"`), written by GC inside each backend's own write discipline.

## 3. Pending cap — counting class & atomic unit (FR-010 / UV-a conclusion D-01)

**Counting class ("unresolved")**: live-pending records **plus** expired-marked-but-not-yet-pruned pendings; applied/discarded/invalidated are resolved and never count (Key Entities L236 verbatim intent).

**Atomic unit rule**: one propose call computes `existing_unresolved(scope) + len(new_records_this_call)` inside the serialization boundary — sqlite: single `BEGIN IMMEDIATE` transaction formed by `scope_write_lock(scope)` + `backend.transaction()` (count and inserts share the transaction; autocommit connections prevent implicit-txn races); local: scope flock held across count+writes. If the sum exceeds the cap ⇒ reject the **whole call** with `PENDING_CAP_REACHED` (error-and-config contract §1.1), storing nothing. Forced-delete companion sets are one unit: any part exceeding ⇒ nothing of delete-proposal + companions is stored (FR-010 fail-before-store; preserves the no-half-created-set invariant).

**Guard obligation (frozen #1 acceptance)**: because HEAD contains no cap logic to test, tasks ship racing-propose guard tests on both backends — with cap N and concurrent propose attempts pushing past N: exactly N accepted, remainder rejected `PENDING_CAP_REACHED`, zero extra records stored; pairs with spec Edge Case L147 serialization-boundary enumeration (which now explicitly lists pending-cap counting).

**Cap accounting under defaults**: expired-but-unpruned pendings keep consuming quota until pruned or discarded — self-inflicted blast radius accepted (Edge L150); operator levers = discard + retention knobs. Cap `0` = unlimited only as explicit operator choice; negatives clamp via `_get_int(lo=0)`.

## 4. Sibling invalidation & apply status batch (FR-011 / UV-b conclusion D-02)

| Guarantee | Statement | Backends |
|---|---|---|
| Ordering | sibling pending proposals for the same skill are invalidated **only after** the applied proposal has committed successfully inside `_do_apply` — never before, regardless of action type (all six actions: create/update/rollback/delete/move/restore keep the unconditional trigger; empty list = triggered no-op) | identical observable ordering both backends |
| Atomic batch | invalidations + the `applied` status transition land together as one all-or-nothing batch — sqlite: single transaction (BEGIN IMMEDIATE); local: staged-commit proposal-record mutations buffered for the block duration, flushed under held locks at clean exit, zero writes on any in-block failure (per-file temp+rename retained per Constitution III; flush-phase prefix window is FS-inherent residual, documented — OQ-006) | SC-006 acceptance surface = API-level byte-identity assertions + fault injection; no torn state observable where some siblings are invalidated but applied status not written (Edge L152) |
| Failure isolation | any apply failure (`PROPOSAL_STALE` or otherwise) leaves **every other proposal's stored state byte-identical** to before the attempt | both backends, 100% (SC-006); corrected retry then succeeds cleanly |
| Audit coupling | the apply audit record carries the actual `invalidated` list computed post-success (audit write hoisted accordingly; shape unchanged). The hoisted apply-audit append is itself part of this atomic batch, never an independent immediate write: sqlite writes it inside the same single BEGIN IMMEDIATE transaction (a failure rolls the audit record back with everything else); LocalFS stages the audit append in the staged-commit buffer alongside the proposal-status mutations and flushes it under held locks at clean exit, in the pinned order **status-batch-then-audit**. The residual crash window between status-flush and audit-append is covered by the OQ-006 documented prefix-window disclosure (worst case: an apply landed without its audit row — recoverable from history/runs records; a recorded-but-not-landed commit can never occur). SC-006 fault-injection tests MUST assert end state including the audit store on both backends. | both |

Companion-liveness independence: FR-002's coverage check never relies on this ordering — it recomputes dependents and companion statuses explicitly at apply time (dependency-validation.md C4); UV-b confirmation is recorded in plan §D-02/research.md R2 so that work is unblocked.

## 5. Retention defaults & deviation declaration (FR-005–FR-008)

| Item | Contract statement |
|---|---|
| Defaults | `MCP_SKILLS_AUDIT_KEEP_DAYS` = 0, `MCP_SKILLS_PROPOSAL_KEEP_DAYS` = 0 ⇒ never pruned regardless of age; positive values retain existing pruning semantics unchanged (knobs preserved; only defaults flip). GC `keep_days==0` early-return already exists both backends — no GC logic change for the default path; the early return gates retention-based pruning only; the FR-009 expired-marking duty (§2/§6) applies regardless of retention knobs. |
| Deviation declaration (ships with knob docs) | operator-facing retention documentation states: setting a positive retention value knowingly deviates from Constitution Principle II's permanent-retention guarantee and constitutes an explicit operator decision. Constitution text itself is NOT amended; code aligns to it |
| Doc/comment truth duty | every product surface describing retention corrected in the same change (enumerated surfaces + re-grep obligation in error-and-config-contracts.md §4.1); no "never pruned"-vs-fixed-day mismatch survives (SC-003-s3 / US2-s3 audit test) |
| Audit-loss window — exactly one shipped state (FR-008/SC-005/A5) | **State A**: appends serialized against the GC rewrite such that zero records can be lost, demonstrable by a concurrency test (preferred path; adoption conditional on the test proving deadlock-free). **State B**: residual accepted-loss window explicitly declared in operator docs + relevant module docstrings (local `gc_expired_audit` docstring already documents today's window — L551–563). Undocumented middle state ships 0 times. With defaults now 0, any loss window is opt-in-only |
| Zero-prune default proof | SC-003: simulated elapsed time beyond former defaults (audit >30d, terminal proposals >14d) with GC run many times ⇒ exactly 0 records pruned, all historical records retrievable (both backends; time-simulation via record-timestamp manipulation in tests, no clock mocking of the store layer) |

## 6. Interaction notes for implement (no new contracts — placement guidance)

- GC marking rides `_gc_best_effort`'s existing post-apply invocation (service.py L838–845); do NOT add propose-time/list-time triggers (A4).
- The pending-cap check wraps the whole propose critical section, including `_propose_delete`'s companion loop (which already computes companions before writing the delete proposal — service.py L472–499 — making whole-unit accounting natural there).
- Lazy apply-side expiry marking remains outside the new cap logic; an expired-on-read record still refuses apply with `PROPOSAL_EXPIRED` exactly as today.
- **GC write discipline (triage-r4 FP-P5 pin)**: LocalFSBackend GC expired-marking and pruning of proposal records MUST acquire the same `scope_write_lock(scope)` held by the D-01 propose critical section and the apply batch boundary; deadlock-free because `_gc_best_effort` runs only after those locks are released (single call site, service.py L676 verified at HEAD). SQLite marking/pruning remains covered by its existing transaction discipline (`BEGIN IMMEDIATE`). Rationale: unsynchronized local GC races D-01 count+insert (stale counts / false rejections — NFR-004 parity divergence) and can delete a record between `_invalidate_siblings`'s list and set passes ⇒ `KeyError` blows the whole apply batch. **Marking runs independently of retention knobs** — a `keep_days==0` early return gates pruning only, never FR-009 expired-marking (provenance: triage-r4 clarification derived from the existing contract separation between marking duty and positive-retention-only pruning eligibility; not a boxer finding). Implementation note (non-normative, defense-in-depth): sibling-invalidation may treat vanished records as no-ops; verification = injected-GC-race fault test routed to implement (unverified-area #1).
