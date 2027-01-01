# Contract — Dispatch Injection & Audit (constitution + architecture map)

Feature 005-architecture-context. Normative for FR-010, SC-004, and the F1/OQ-001 path-(a) audit design.
Rework r010 (triage-log r009) revised §1 (content preconditions — F5), §2 (anchored token grammar — F3),
and §3 (landing-boundary audit population — F2); §4 carries the one-proposal ruling.
Landing surface: the `speckit-hyperdrive` **rule 1** text (live global skill via two-phase write, FR-011) + the repo-root `skills/speckit-hyperdrive.md` mirror (ordinary git commit). **Zero server changes** — no `contract.py`, no tool surface, no storage edits.

## 1. Injection (FR-010)

On **every** subagent dispatch, the orchestrator assembles a DispatchContextBundle (data-model §1.5):

1. **Constitution** — unchanged from rule 1: `.specify/memory/constitution.md`, full text for
   design/impl/acceptance tasks, Core-Principles excerpt for mechanical tasks.
2. **Architecture map** — `ARCHITECTURE.md` **full text**, for **every** dispatch regardless of task
   type. No gradation (research R5): the document is bounded by SC-006, so a single rule makes
   SC-004's "100% of dispatches" unambiguous and self-checkable.

### 1.1 Content preconditions (r010 F5 fix — readable ≠ injectable)

A file that exists and is readable but is **empty or garbage** would pass the unreadable branch and
yield a well-formed hash of the wrong content — a **silent degraded dispatch**. Before injection the
orchestrator therefore evaluates **one bytes snapshot** — a single read of `ARCHITECTURE.md`;
validation, hashing, and injection all consume that **same snapshot** (no re-read of the file at any
later step — TOCTOU-safe; a file that changes on disk afterwards is irrelevant to this dispatch and
gets picked up by the next one's fresh read):

1. **Non-empty** — snapshot length > 0.
2. **All four required sections present**, in fixed order (map contract §2): `## Overview`,
   `## Components`, `## Reusable infrastructure`, `## Boundary rules`.
3. **Components table parseable** — well-formed Markdown table: header row, separator row, and at
   least one data row. This is a format-level floor only; full coverage set equality is Check B's
   job at gate time, not an injection precondition.

**Scope note (r011 N3)**: these preconditions are a **presence floor** — non-empty, the four
required sections present in fixed order, Components table parseable. They do not enforce
"exactly four": an additional `##` heading still passes injection. The **exactly-four** cap (any
additional `##` heading fails) is the SC-006 caps' job (quickstart Q9 / map contract §3 rule 5),
not the injection precondition — the two specs differ; the direction is safe (Q9 is the stricter
superset).

**Any failure ⇒ the same fail-closed branch as unreadable**: abort the dispatch, return control to
the user, and the failure message **names the failed precondition** (e.g. `map content precondition
failed: missing section "## Boundary rules"`). No hash is computed, nothing is injected, no dispatch
occurs.

**Fail-closed (FR-010, US3-AS3)**: if `ARCHITECTURE.md` is unreadable or missing at dispatch time,
or fails any §1.1 precondition, the dispatch **aborts and control returns to the user** —
mirroring rule 1's existing constitution fail-closed ("讀不到即中止並交還用戶") verbatim in behavior.
There is no degraded silent dispatch.

## 2. Hash & token (F1 path (a) — zero server change; r010 F3 fix — anchored grammar)

- **Snapshot**: the bytes snapshot of §1.1 is the single source — the hash is computed over it and
  the validated text is what gets injected (same bytes; no second read between validation, hashing,
  and injection).
- **Hash**: `sha256(<snapshot bytes>)`, **first 12 lowercase hex chars** — identical derivation to
  the existing `constitution_hash` convention (research E6/E8).
- **Token**: `archmap=<12-hex>` appended to the `run_dispatched` payload's
  **`anchor.summary`** free text.
- **Writer placement convention**: the token is the **last element** of `anchor.summary` —
  `<existing summary> archmap=<12-hex>`, separated by exactly one space when the summary is
  non-empty, with **nothing following** the token. Exactly **one** token per summary: if a token is
  already present (e.g. a retry after a partial write), replace it in place — never append a second.
- **Canonical grammar (word-boundary anchored — the unanchored form accepted >12-hex runs; triage r009)**:
  - **Detection regex** (jq `test()`; `\\b` in jq source = regex word boundary):
    `\\barchmap=[0-9a-f]{12}\\b`
    — the token's leading `a` and trailing hex char must both sit on a word boundary. A 13th hex
    digit (no trailing boundary), a glued prefix (`xarchmap=…`, `_archmap=…` — word chars, no
    boundary), or uppercase hex cannot match. Verified behavior: a token followed by non-word
    punctuation (e.g. a trailing `.`) still matches — the token is intact; the writer-placement
    convention (below) is what forbids anything after it.
  - **Extraction + length assertion** (belt-and-suspenders, normative): capture
    `\\barchmap=(?<h>[0-9a-f]{12})\\b`, then assert `h | length == 12`.
    The assertion is mandated even though the fixed-width regex implies it, so a future regex
    loosening cannot silently widen the accepted length.
  - **All-tokens variant (freshness)**: `match("\\barchmap=(?<h>[0-9a-f]{12})\\b"; "g")` — the
    same anchored regex with the hex group named — emits **every** token of a summary; a
    double-token writer defect becomes visible instead of being masked by first-match-only
    extraction. (Whitespace-delimited variants were rejected: the delimiter gets consumed by the
    preceding match, hiding subsequent tokens.)
  - **Case**: canonical form is **lowercase** hex only; an uppercase-hex token is malformed and
    does not match (the writer must emit lowercase).
- **Token grammar test matrix (mandatory at implement — run the shipped jq expressions against
  every row; any deviation blocks landing)**:

  | # | `anchor.summary` input | Expected |
  |---|---|---|
  | 1 | `覆盤材料核對 archmap=3f2a9c1d0e4b` | matches; captured hex `length == 12` |
  | 2 | `archmap=3f2a9c1d0e4b` (bare) | matches |
  | 3 | `archmap=3f2a9c1d0e4` (**11** hex) | **no match** |
  | 4 | `archmap=3f2a9c1d0e4b7` (**13** hex) | **no match** (no trailing-hex leakage — no trailing word boundary) |
  | 5 | `archmap=3F2A9C1D0E4B` (**uppercase** hex) | **no match** (lowercase canonical) |
  | 6 | `xarchmap=3f2a9c1d0e4b` (glued prefix) | **no match** (no word boundary between `x` and `a`) |
  | 7 | `archmap=3f2a9c1d0e4b archmap=0a1b2c3d4e5f` (**two tokens**, one event) | detection matches (presence); the all-tokens variant emits **both** — the input is a **writer defect** per the one-token rule; the dispatcher investigates — the writer must never produce this |
  | 8 | `archmap=3f2a9c1d0e4b.` (trailing non-word char) | matches (token intact); writer-placement violation to note, not a token defect |
  | 9 | `_archmap=3f2a9c1d0e4b` (underscore prefix) | **no match** (`_` is a word char — no boundary) |

- **Closed-schema compliance** (research E5): no new top-level payload key; `anchor` keeps its
  exact `{artifacts, summary}` shape (no new subkeys); `anchor.artifacts` is untouched; summary
  stays within `META_MAX_BYTES` = 2048 bytes (the token ≈ 25 bytes). `contract.py` is **not**
  edited — the token is a convention the writer honors, validated nowhere server-side by design
  (the ledger skill carries format, not policy — research E7).
- **Recorded where**: only in `anchor.summary`. Rationale (research R5): artifacts lists *produced*
  outputs; the map is consumed context; one canonical location keeps the audit query trivial.

## 3. Audit queries (SC-004 — landing-boundary population; r010 F2 fix)

Shipped in the skill rule text (mechanism) and the quickstart (concrete numbers) so dispatchers can
self-audit. Consume `events.jsonl` (the sole authoritative ledger, rule 5) — dispatch prompts are
not persisted, so the ledger is the only auditable record.

**The defect being fixed**: scanning the whole file mixes in pre-landing history — every
`run_dispatched` recorded before rule 1 landed carries no token, so unfiltered counts can never be
equal and "100% after landing" is unverifiable. The audit population is therefore **pinned by a
machine-readable landing boundary**, and **both counts apply the same filter**.

**Landing boundary (pinned)**: `skill_version` is a **required** field of every `run_dispatched`
(closed schema — research E5) and records the orchestrating workflow's version; live practice is
`speckit-hyperdrive@N` (E8). Define:

- **N_land** := the numeric version suffix returned by the `apply_skill_change` response that
  landed rule 1. Expected **25** at authoring time (current version 24 — E6/mirror); the implement
  stage verifies the **actual** returned value and writes it into the shipped commands (contract +
  quickstart). The live rule text carries the **mechanism**; the concrete number lives in the repo
  artifacts, which the implement stage finalizes after apply.
  Verified: N_land = 25 (apply response actual; mirror frontmatter version: 25).
- **Population** := `run_dispatched` events whose `skill_version` parses as
  `speckit-hyperdrive@N` with `N ≥ N_land` — **numeric** comparison of the `@`-suffix (robust to
  digit-width growth; never compare version strings lexicographically).

Why `skill_version` over the other candidates in the triage note: it is **self-recorded on every
event** (no manually recorded boundary marker to drift or forget), semantically exact ("dispatched
under the post-landing rule"), and needs no new event type. A first-eligible-`run_id` boundary
would require an externally recorded marker plus lexicographic comparison that breaks at digit-width
growth; an event-sequence boundary would require a new boundary-marker event — both rejected as
more moving parts. This choice is recorded here so it stays inspectable.

**Intrinsic residual of the self-recorded boundary (r011 N2; accepted as residual, not a defect)**:
a `run_dispatched` event whose `skill_version` does not parse as `speckit-hyperdrive@<digits>`
silently drops out of the pinned population — the Population filter above defines this exclusion
explicitly, so such events sit outside both counts by construction and can never surface as a
coverage violation. This is the accepted residual of a self-recorded landing boundary, not an
audit defect. An **OPTIONAL residual detector** (not part of the pinned audit) may be run ad hoc:
a sentinel query over population-external events whose `at` timestamp post-dates the landing
(`at` is fixed-width `%Y-%m-%dT%H:%M:%SZ` UTC — lexicographic comparison is safe):

```bash
# sentinel: population-external run_dispatched events after the landing timestamp
# (substitute the verified landing time — N_land is pinned in §3):
jq -r 'select(.type=="run_dispatched"
            and (((.skill_version // "") | test("^speckit-hyperdrive@[0-9]+$")) | not))
        | select((.at // "") >= "<landing-timestamp>")
        | [.event_id, .at, (.skill_version // "?")] | @tsv' events.jsonl
```

— any hit is a boundary-integrity question to route via triage, never an automatic coverage
violation.

**Coverage (SC-004 = 100%)** — the two counts must be equal, same boundary filter:

```bash
# denominator — post-landing dispatches (N_land = 25; replace with the verified value):
jq -r 'select(.type=="run_dispatched"
            and ((.skill_version // "") | test("^speckit-hyperdrive@[0-9]+$"))
            and (((.skill_version // "") | split("@")[1] | tonumber) >= 25))
       | .event_id' events.jsonl | wc -l
# numerator — same population, carrying a valid anchored token (§2 grammar):
jq -r 'select(.type=="run_dispatched"
            and ((.skill_version // "") | test("^speckit-hyperdrive@[0-9]+$"))
            and (((.skill_version // "") | split("@")[1] | tonumber) >= 25)
            and (.payload.anchor.summary | test("\\barchmap=[0-9a-f]{12}\\b")))
       | .event_id' events.jsonl | wc -l
```

**Vacuous case**: denominator = 0 (no dispatch recorded since landing) ⇒ the audit reports
"population empty" and makes **no** coverage claim — it is not a pass.

**Freshness** — every token in the population equals the map's current hash prefix (unless the map
legitimately changed between dispatches; re-audit against the then-current hash in that case):

```bash
sha256sum ARCHITECTURE.md | cut -c1-12        # expected 12-hex value
# all tokens of the population (§2 all-tokens variant; `match(...; "g")` emits every
# token, so a double-token writer defect is visible; token-less events emit nothing —
# they surface as coverage violations in the query pair above, not as a jq crash):
jq -r 'select(.type=="run_dispatched"
            and ((.skill_version // "") | test("^speckit-hyperdrive@[0-9]+$"))
            and (((.skill_version // "") | split("@")[1] | tonumber) >= 25))
       | .payload.anchor.summary
       | match("\\barchmap=(?<h>[0-9a-f]{12})\\b"; "g")
       | .captures | map(select(.name == "h") | .string) | .[]
       | select(length == 12)' events.jsonl
```

**No backfill (explicit)**: pre-landing lines stay token-less forever. The boundary filter is the
**only** legitimate mechanism for excluding them; inserting tokens into historical lines is
forbidden (append-only, rule 5 — and a rewrite would falsify each line's provenance). Restated in
the anti-contract (§5).

## 4. Landing path (FR-011, Constitution Principle II)

1. The rule-1 extension is authored as an update to the **live global skill** `speckit-hyperdrive`
   through `propose_skill_change` → full-diff shown to user → explicit consent →
   `apply_skill_change`. Direct edits to the live store are forbidden.
2. **One proposal carries both rules (r010 orchestrator ruling)**: the rule-1 and rule-7 edits land
   as a **single** `speckit-hyperdrive` update proposal. README (two-phase flow): "Applying one
   pending proposal for a skill invalidates the others for that skill" — two parallel proposals
   against the same skill would invalidate each other, so the mechanism permits exactly one
   proposal carrying both rule texts. (See also commit-discipline-contract.md §4.)
3. After apply, the repo-root `skills/speckit-hyperdrive.md` **mirror** is synchronized by an
   ordinary git commit (research R6; AGENTS.md gotcha — the mirror is repo content, the live store
   is the MCP-managed authority).
4. **No change to `speckit-hyperdrive-ledger`**: the anchor shape is untouched, and per the ledger
   skill's own split ("only format & mechanism", research E7) the token convention is policy that
   belongs in the hyperdrive rule text. (If a future feature changes the anchor *shape*, that is a
   separate two-phase ledger-skill change + a `contract.py` change — both out of this feature's scope.)

## 5. Anti-contract

- No new `run_dispatched` payload key, no `contract.py` edit, no storage change (guardrail: "no runtime change").
- No injection of the map via prompt-only means with no ledger record (SC-004 must be auditable).
- No degraded dispatch when the map is unreadable **or fails any §1.1 content precondition** (fail
  closed, return to user, message names the failed precondition).
- No unanchored token matching: an accepted token is exactly `archmap=` + 12 lowercase hex,
  **word-boundary delimited** on both sides (`\b…\b`), with the §2 capture + `length == 12`
  assertion; first-match-only extraction is forbidden for freshness (use the all-tokens variant —
  duplicate tokens must stay visible).
- No retroactive rewrite of historical ledger lines to insert tokens — **no backfill, period**
  (append-only, rule 5); pre-landing exclusion happens **only** via the §3 boundary filter.
- No audit population computed without the landing boundary (whole-file scans are the F2 defect).