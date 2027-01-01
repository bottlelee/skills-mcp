# Quickstart — Validation Guide

Feature 005-architecture-context. Runnable scenarios proving the three deliverables work
end-to-end: the living map, the drift dual defense, and dispatch injection + audit.

References: [data-model.md](../data-model.md) (entities), [contracts/](../contracts/) (normative
rules), [research.md](../research.md) (evidence). Host-side pytest runs are **iteration only** —
the delivery verdict is `make test` (Constitution Principle I).

## Prerequisites

```bash
cd <repo root>
pip install -e ".[test]"      # into .venv (first time only)
podman --version              # container runtime for the delivery gate
```

## Q1 — Delivery gate green with the new check (FR-006/FR-007, SC-003)

```bash
make test
```

**Expected**: image builds; `pytest -q tests` inside the container is all-green, including
`tests/unit/test_layout_consistency.py`. This proves the check runs in the container gate with no
Makefile change and that README↔tree and map↔tree are consistent at ship state (the FR-008
workflow/ drift is resolved).

## Q2 — Fast host iteration (same check, faster loop)

```bash
.venv/bin/python -m pytest -q tests/unit/test_layout_consistency.py
```

**Expected**: green. (Iteration aid only — not a delivery verdict.)

## Q3 — Seed a README↔tree mismatch → red, names the entry (FR-006, SC-002)

```bash
touch src/mcp_skills/_drift_probe.py
.venv/bin/python -m pytest -q tests/unit/test_layout_consistency.py   # expect RED
rm src/mcp_skills/_drift_probe.py
.venv/bin/python -m pytest -q tests/unit/test_layout_consistency.py   # expect GREEN
```

**Expected (red run)**: failure message names `src/mcp_skills/_drift_probe.py` under
"in tree but not documented" (contract F-4). Reverting restores green.

## Q4 — Seed a map-coverage gap → red (FR-002, SC-001)

Temporarily delete one component row from `ARCHITECTURE.md`'s Components table (or add a module
to the tree without adding a map row), run Q2's pytest command, then restore.

**Expected**: Check B red, naming the missing/extra path (set equality, both directions).

## Q5 — Unparseable layout block → fail closed (F5 / Edge Case)

Temporarily corrupt the README layout block — e.g. delete the opening ```` ```text ```` fence, or
insert a garbage line inside the `src/mcp_skills/` subtree — run Q2's pytest command, restore.

**Expected**: red with a **named parse failure** ("layout block missing/unparseable: …" or the
offending line number + content) — never a silent partial comparison (contract §6 F-2/F-3).

## Q6 — Injection audit after the skill lands (FR-010, SC-004, F1 path (a); r010 F2/F3 fixes)

After the `speckit-hyperdrive` rule-1 update is applied (two-phase, FR-011, one proposal carrying
both rules) and at least one dispatch has been recorded. The audit population is pinned by the
**landing boundary** (dispatch-injection-contract §3): `run_dispatched` events whose
`skill_version` = `speckit-hyperdrive@N` with **N ≥ N_land**, where N_land is the version suffix
returned by the `apply_skill_change` response that landed the rule — **expected 25** at authoring
time; replace `25` below with the verified actual value before trusting a result:

Verified: N_land = 25 (apply response actual; mirror frontmatter version: 25).

```bash
# 1. coverage — denominator and numerator, SAME boundary filter (contract §3):
jq -r 'select(.type=="run_dispatched"
            and ((.skill_version // "") | test("^speckit-hyperdrive@[0-9]+$"))
            and (((.skill_version // "") | split("@")[1] | tonumber) >= 25))
       | .event_id' <feature-dir>/events.jsonl | wc -l
jq -r 'select(.type=="run_dispatched"
            and ((.skill_version // "") | test("^speckit-hyperdrive@[0-9]+$"))
            and (((.skill_version // "") | split("@")[1] | tonumber) >= 25)
            and (.payload.anchor.summary | test("\\barchmap=[0-9a-f]{12}\\b")))
       | .event_id' <feature-dir>/events.jsonl | wc -l

# 2. freshness — token(s) of the population equal the map's current hash prefix
# (all-tokens variant: a double-token writer defect emits both and is visible):
sha256sum ARCHITECTURE.md | cut -c1-12
jq -r 'select(.type=="run_dispatched"
            and ((.skill_version // "") | test("^speckit-hyperdrive@[0-9]+$"))
            and (((.skill_version // "") | split("@")[1] | tonumber) >= 25))
       | .payload.anchor.summary
       | match("\\barchmap=(?<h>[0-9a-f]{12})\\b"; "g")
       | .captures | map(select(.name == "h") | .string) | .[]
       | select(length == 12)' <feature-dir>/events.jsonl
```

**Expected**: counts equal (100% of post-landing dispatches carry the token); every token matches
`sha256sum`'s first 12 chars. Denominator 0 ⇒ "population empty" — no coverage claim, not a pass.
Pre-landing lines stay token-less forever; **no backfill** (contract §3/§5). Also inspect one
dispatch's material: it contains the constitution **and** the full architecture map (US3-AS1/AS2).
The token grammar test matrix (9 rows — 11-hex / 13-hex / uppercase / glued prefix / double token /
trailing punctuation / underscore prefix — contract §2) must pass against the shipped jq
expressions before landing.

## Q7 — Fail-closed injection (US3-AS3; r010 F5 fix — readable ≠ injectable)

Three cases, all must abort with control returned to the user — no silent degraded dispatch:

1. **Unreadable**: `ARCHITECTURE.md` temporarily moved away → dispatch aborts.
2. **Empty file**: `touch ARCHITECTURE.md` → dispatch aborts (non-empty precondition fails).
3. **Garbage/incomplete content**: write a file with only `# ARCHITECTURE` (no sections), or the
   four sections but a broken Components table → dispatch aborts, message **names the failed
   precondition** (contract §1.1).

**Expected**: each case aborts and control returns to the user (rule-1 mirror); restore the file
afterwards. This is a workflow-layer behavior: verify by the rule text in the applied skill + one
observed fail-closed dispatch per case, not by a unit test.

## Q8 — Commit-discipline audit (FR-009, SC-005; r010 F1 fix — ADR + synthetic deletion check)

After a structural commit lands:

```bash
git log -M --diff-filter=ADR --name-status --format='COMMIT %H %s' -- 'src/mcp_skills' \
| awk '
  /^COMMIT /   { commit = $0; next }
  /^[AD]\t/    { if ($2 ~ /\.py$/) print commit " || " $0; next }
  /^R[0-9]+\t/ { if ($2 ~ /\.py$/ || $3 ~ /\.py$/) print commit " || " $0 }
'
git show --stat --format= <sha> | grep ARCHITECTURE.md                      # same-commit map update
```

(`--diff-filter=AR` alone was the r009 finding: rename does not include deletion, so a delete-only
commit escaped the audit. `ADR` + `--name-status` covers adds, deletes, and both sides of renames;
the pathspec confines results to `src/mcp_skills`.)

**Expected (add/remove class)**: every listed commit also touches `ARCHITECTURE.md`. The
dependency-direction class is verified by reviewer inspection per
[contracts/commit-discipline-contract.md](../contracts/commit-discipline-contract.md) §2.2.

**Synthetic deletion verification (mandatory at landing — contract §2.1)**: on a scratch branch,
add a probe module + map row (commit C1, compliant pair), then delete the module **without** a map
update (commit C2). The audit query above must list C2 (a `D` line) and the `grep ARCHITECTURE.md`
must fail ⇒ flagged. Positive control: the same deletion with a map update ⇒ listed + grep passes.
Delete the scratch branch. If C2 is not flagged, the audit is broken — stop, do not land.

## Q9 — SC-006 lightweight guardrail (r010 F6 — single file, size caps, no C4)

SC-006 has no runtime enforcement; this scenario is its validation closure (caps pinned in
[contracts/architecture-map-contract.md](../contracts/architecture-map-contract.md) §3 rule 5).
Run at ship and after any map edit:

```bash
# 1. single document — exactly one architecture map at the repo root:
ls ARCHITECTURE*.md | wc -l                # expected: 1

# 2. size caps:
wc -l ARCHITECTURE.md                      # expected: ≤ 300 lines
wc -w ARCHITECTURE.md                      # expected: ≤ 3000 words

# 3. no C4 layering — the ## headings are exactly the four required sections, in order:
grep -n '^## ' ARCHITECTURE.md             # expected: exactly 4 lines:
#     ## Overview / ## Components / ## Reusable infrastructure / ## Boundary rules
```

**Caps rationale**: ship-time estimate ≈ 80–100 lines / ≈ 1500–1800 words (21 one-line component
rows + four sections); a 10-minute technical read at ~200 wpm ≈ 2000 words (tables scan faster), so
3000 words ≈ 1.5× the nominal read budget — headroom for legitimate component growth (~1 line per
new component) while any bloat past it fails the cap. 300 lines ≈ 3× the estimated ship size.

**Expected**: all three assertions pass at ship. Any other `##` heading (e.g. a C4-style `##
Context` / `## Container` level) fails assertion 3 (FR-013). Prose quality beyond these mechanical
caps stays reviewer-owned (map contract §5).

## Done-when checklist

- [x] Q1 green (`make test`) — gate ships the check.
  - r044：容器門 1283 passed/8 skipped/0 failed，EXIT=0（兩次獨立運行）
- [x] Q3/Q4/Q5 each produce a named red and recover to green — drift detection works, fail-closed.
  - r044：三樁具名紅→綠重跑（Q4 恢復後 map hash 4cec54348985）
- [x] Q6 counts equal under the landing-boundary filter (N_land verified against the apply
      response) + hash matches + token matrix passes — injection auditable (SC-004).
  - r043：分母 1/分子 1（N_land=25 經 apply 實回核驗），token matrix 9/9（r045 獨立重跑）
- [x] Q7 aborts fail-closed for all three cases (missing / empty / garbage content) — no degraded
      dispatch; precondition named.
  - r043：五樁 abort 實燒實錄（missing/empty/junk/壞分隔/無數據行），皆 fail-closed
- [x] Q8 same-commit map update observed on a structural commit — SC-005 add/remove class, ADR
      query; synthetic deletion scenario flags the un-updated delete commit.
  - r043 T011：合成刪除 C2 被標記（D 行＋grep FAIL→違規），positive control 通過
- [x] Q9 caps + heading assertion pass — SC-006 verified (single file, ≤300 lines, ≤3000 words,
      exactly the four `##` sections); re-run after any map edit.
  - r044＋r045/r046：1 檔/103 行/1431 詞/4 標題依序/無外部平台