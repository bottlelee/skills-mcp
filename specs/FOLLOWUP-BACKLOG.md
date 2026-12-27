# Follow-up Backlog — candidate scope for the next feature batch

Provenance: 003-boxer-hardening completed with boxer-accept `GATE: PASS` (run r080, branch HEAD dafefce lineage; final gate = `make test` exit 0 + 640P/0F/7S double-verified @ 2bf8914). Every item below was evidence-checked at HEAD by the final adversarial review and adjudicated **accepted-as-registered** — none is a hidden blocker. User directive (2026-12-27): organize only, pipeline NOT started; when launched it runs **HYPERDRIVE ON**.

Scope classes: `code` = src change · `test` = new/updated tests · `docs` = doc-surface fix · `adjudication` = contract/design decision needed first · `investigation` = research only.

---

## Priority sketch (proposed ordering, not binding)

### Tier 1 — cheap and adjacent to trust surfaces
| # | Item | Source | Essence / verified state at HEAD | Proposed remediation | Class |
|---|------|--------|----------------------------------|----------------------|-------|
| ⑩ | Dead-code `_dependents_of` | boxer-accept r080 MEDIUM registration | `service.py` L892–918 keeps the tolerant `except ValueError: continue` (M5-shaped semantics), ZERO callers anywhere, docstring points at nonexistent `_dependent_scan`. Proven no live escape hatch — but a loaded gun next to the real fail-closed `_dependents_blocking`. | Delete the method OR fix reference; add guard test that protection paths never call it. | code+test |
| ⑦ | Stale bind claim in `docs/project-intro.html:610` | T053-routed carry-over | Still present at HEAD; outside FR surfaces and outside image COPY set; the one genuinely-stale operator-doc statement remaining (README/design.md corrected + gate-tested). | One-line fix. | docs |
| ④ | T029 comment-drift ×2 | early routed follow-up | Current text at/near anchors reads aligned (`base.py` gc docstring "(0 = keep forever)"; `apply()` comments accurate per r080 check). Residual is cosmetic polish. | Verify-and-close or micro-polish. | docs |
| ⑨ | spec.md L245 SC-001 header tag "[F1–F7]" vs body "ALL 9" | T057-routed, r080 note-only | Cosmetic under-specification of a scope tag; Trigger Map carries all nine, spot-checks confirm. Post-gate spec edit is churn without value unless batch touches spec anyway. | Fix tag if the next batch legitimately edits spec.md; otherwise close. | docs/adjudication |

### Tier 2 — delivery-image composition
| # | Item | Source | Essence / verified state at HEAD | Proposed remediation | Class |
|---|------|--------|----------------------------------|----------------------|-------|
| ⑥ | Dockerfile COPY set omits `docs/` | T022-routed, re-confirmed r080 | Constant 7-skip composition (retention-docs ×4 + governance-design ×3); skip-with-reason everywhere, zero silent-pass; README (the FR-020-mandated surface) DOES ship in-image and is gated. Adding `docs/` activates the remaining audit legs in-container. | Extend COPY set; expected side effect: skip count drops 7→≤4 and design.md doc-audit legs become gate-active (update expected-skip arithmetic in affected records' baseline notes). | code(docs-composition)+test-expectations |

### Tier 3 — adjudication-first items (decide wording/contract before touching code)
| # | Item | Source | Essence / verified state at HEAD | Proposed remediation | Class |
|---|------|--------|----------------------------------|----------------------|-------|
| ⑤ | Expired-marked-unpruned quota-release levers asymmetry | T031-routed, code-verified r080 | `discard()` raises PROPOSAL_NOT_PENDING for non-pending (service.py L1577+), so under default retention no lever releases expired-marked records; shipped PENDING_CAP_REACHED "next" message honestly names the REAL levers; Edge L150 accepts self-inflicted exhaustion. No security boundary crossed. | Either extend discard to expired records OR correct Edge L150's lever wording — pick one in specify/clarify. | adjudication→code/docs |
| ① | Post-restore replay asymmetry (sqlite materializes archived content vs local replays ledger row) | r042/r052 disclosed, r080 accepted | Pre-existing; FR-014 pins only one-way index-vs-files direction; both directions tested within pinned contract. NFR-004's "left by this feature" wording is strict — next batch should decide materialization parity EXPLICITLY rather than leave it implied. | Parity decision + tests or documented carve-out. | adjudication→code/test |
| ② | local `get_skill` row.version fm-derived vs sqlite column derivation split | r052 disclosed, r080 accepted | Pre-existing split; 9 call-site assertions verified not to pin it; no frozen artifact names the surface. Same class as ①. | Unify or document divergence. | adjudication→code/docs |

### Tier 4 — recorded decisions / investigation-only
| # | Item | Source | Essence | Proposed disposition | Class |
|---|------|--------|---------|----------------------|-------|
| ③ | Option-C lock-primitive scaffold investigation (OQ-012 candidate) | triage/OQ routed, r080 accepted | Investigation-only; shipped lock discipline unchanged (`lock.py`/`merge.py` untouched branch-wide); T025 documented the flock re-entrancy wall honestly. | Keep as investigation ticket; no time-box pressure. | investigation |
| ⑧ | `make run` HOST-forwarding intentionally not done | T053 design decision, r080 accepted | Naive passthrough would forward empty value when unset ⇒ loud startup refusal; workaround documented in Makefile comment + record. | Close as designed choice unless user wants forwarding with proper empty-value handling. | adjudication/closure |
| — | Retention-GC prune writes no `op=prune` audit rows | T059-routed observation, r080 accepted (correct process behavior) | Pre-existing semantics identical base-vs-HEAD; disclosed-not-fixed per spec's out-of-F1–F9 rule. | Fold into ⑤'s adjudication or close explicitly. | adjudication |

---

## Process observations (not feature scope — prompt/harness improvements for the next hyperdrive run)
1. **Metrics backfill gap**: subagent sessions systematically `session_not_found` in local opencode.db ⇒ rule-5 batch metrics backfill recorded null+notes on every affected row this run. Candidate fix: investigate where sub-agent session rows live (or accept the gap and stop dispatching metrics queries).
   - **RESOLVED 2026-12-28**: root cause found — OpenCode migrated session storage from `session` to `session_v2`; measured against this repo's ledger, v1 holds **0/79** recorded ids while `session_v2` holds **74/79** (the skill queried the dead v1 table every time; even the then-current live session was absent from v1). Fix landed as `opencode-session-metrics` **v2** via two-phase propose→apply (`prop-20261227-173800-c099df1a80b7`): schema self-discovery over `session`/`session_v*` tables (column-filtered, version-descending PK probes), `source_table` provenance in output, self-diagnosing not-found errors (`probed_tables` + `schema_skipped.missing_columns`) so a future v3/v4 migration or column rename is diagnosable from ledger notes alone. End-to-end verified: r080 id and current session resolve with full token/time data; nonexistent id yields the diagnostic shape. Repo mirror synced in the same commit.
2. **`make test` double-quiet quirk**: ini `-q` × Makefile CLI `-q` suppresses pytest's trailing summary; gate verdicts had to anchor on exit code + progress-marker census (+ supplementary direct run). Candidate fix: drop one `-q` in the Makefile or add `-ra` so the delivery gate always prints a summary line.
3. **SC-002 standing-rule-1 scoping** (boxer LOW): "ANY modified legacy test joins the register" vs practice — three non-acceptance collateral repairs (harness kwarg extension, disclosed knob-pinning repair, additive-only extension) live outside the single-entry register; all disclosure-complete and strengthening. Next batch: scope rule 1 to acceptance-reversal tests or add a secondary "collateral test repairs" list.

## Unverified-hypothesis carry-overs from r080 (explicitly NOT adjudicated as findings)
- T058's six probe mutations were not individually re-executed by the final reviewer — relied on structural attestation (`git log 98107c8..HEAD -- src/ tests/` empty) + recorded diffs; any row is verbatim re-executable per its evidence block if a future batch wants belt-and-braces.
- Wire-level caplog/surface claims rest on the double-verified gate lineage rather than reviewer-scoped re-runs (uvicorn startup cost); they are inside the 640P green set.
