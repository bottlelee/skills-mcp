# Contract — Commit Discipline (same-commit map update)

Feature 005-architecture-context. Normative for FR-009, SC-005, and the F4 audit split.
Landing surface: the `speckit-hyperdrive` **rule 7** text (commit contract) + the repo-root mirror.
Enforcement is a **workflow clause audited via git history** — explicitly **not** a mechanical git hook (spec Scope Boundaries).

## 1. The clause (FR-009)

Any commit that changes `src/` **structure** — adding or removing a module/package, or reversing a
dependency direction — **must update `ARCHITECTURE.md` within the same commit.** "Structure" is
read at the pinned coverage-set granularity (layout-consistency-contract §2): a new top-level
module or a new package is a structural change; so is an intra-package module add/remove (each is
a coverage-set member).

This extends the existing rule-7 commit contract without altering its five-step timing or the
`commit_landed` verification — the clause adds a **content precondition** to step ④ (the commit
itself must carry the map update when the change is structural).

## 2. SC-005 audit — two classes (F4 split)

SC-005's audit claim is split so it states honestly what git can and cannot prove mechanically
(research R7; spec Edge Case: a dependency-direction reversal keeps the same tree and is invisible
to tree-level diffs):

### 2.1 Add/remove class — mechanically auditable via git diff (r010 F1 fix: ADR + name-status)

`--diff-filter=AR` alone is **unsound**: `R` (rename) does not include deletion, so a commit that
merely *removes* a module is silently absent from the audit — the exact hole triage r009 flagged.
The pinned query uses `ADR` (add/delete/rename) with `--name-status` (per-entry status visible;
both sides of a rename preserved) and `-M` (rename detection so moves are legible):

```bash
git log -M --diff-filter=ADR --name-status --format='COMMIT %H %s' -- 'src/mcp_skills' \
| awk '
  /^COMMIT /   { commit = $0; next }
  /^[AD]\t/    { if ($2 ~ /\.py$/) print commit " || " $0; next }
  /^R[0-9]+\t/ { if ($2 ~ /\.py$/ || $3 ~ /\.py$/) print commit " || " $0 }
'
# for each listed commit SHA, the map must be in the same commit:
# (`--format=` strips the commit-message header — message-insensitive verdict; r043 fix)
git show --stat --format= <sha> | grep -q 'ARCHITECTURE.md'
```

**Coverage-set filter (normative)**: the pathspec confines output to `src/mcp_skills/`; within it,
every `A`/`D` of a `.py` file is a coverage-set event — a `.py` other than `__init__.py` is a
module member (added/removed), and an `__init__.py` is a package marker whose add/remove flips a
package entry (package = directory containing `__init__.py`, layout-consistency-contract §2). An
`R` line qualifies when **either** the old or the new path qualifies (a rename into/out of the
set, or between set members). The predicate is deliberately conservative — it may over-include a
hypothetical non-member file (e.g. a fixture `.py` under `src/`, which R2 keeps out of the set);
over-inclusion is safe because the flagged commit is then judged against the clause (the §2.2
review step owns that judgment), while **under-inclusion would miss SC-005 violations — the F1
defect class**.

A structural add/remove commit that does **not** touch `ARCHITECTURE.md` is an SC-005 violation,
detectable by this query alone.

**Known limit — merge commits (r011 N1; user ruling: record, LOW)**: deletions introduced by
merge-commit conflict resolution are invisible to the default query above — without `-m`, merge
commits are not diffed per parent, so a conflict-resolved deletion does not surface as a `D`
line. The backstop is the dual defense (§3): Check B (map↔tree coverage) goes red at the next
container-gate run. The widened variant `git log -m --diff-filter=ADR --name-status …` is
recorded as an **OPTIONAL supplement** only — the default query stays pinned as above (T007
bounded additive note).

**Synthetic verification — mandatory at landing**: before SC-005 is declared landed, the implement
stage must prove the query catches *deletions* (the hole `AR` left):

1. On a scratch branch: add a probe module `src/mcp_skills/_audit_probe.py` **and** its map row in
   commit C1 (a compliant pair), then delete the probe module in commit C2 **without** touching
   `ARCHITECTURE.md`.
2. Run the §2.1 query: C2 **must** appear in the structural listing (a `D` line), and
   `git show --stat --format= C2 | grep ARCHITECTURE.md` **must fail** ⇒ flagged as a violation.
3. Positive control: repeat the deletion with the map row removed in the same commit ⇒ commit is
   listed and the grep passes.
4. Delete the scratch branch. If step 2 fails to flag, the audit is broken — stop, do not land.

(quickstart.md Q8 walks this scenario end-to-end.)

### 2.2 Dependency-direction class — reviewer judges against the clause

A change that keeps the same tree but **reverses a dependency direction** (or shifts a component's
responsibility/boundary) is **not** mechanically visible: the file set is unchanged, so §2.1's
diff-filter finds nothing. For this class the **reviewer compares the map's dependency-direction
entries (and responsibility/boundary cells) against the clause during retrospective review** —
inspecting `git log -p` over the affected import lines and confirming the map's `Depends on` /
`Owns / Does NOT own` cells were updated in the same commit. Compliance is judged by clause, and a
violation is recorded as a finding (routed through the normal gate/triage flow), not by a script.

## 3. Interaction with the automated defense line

- The **layout check** (layout-consistency-contract) is the automated defense: it catches README↔tree
  drift and map↔tree coverage drift on every container-gate run.
- The **clause** is the human/agent defense: it catches the structural-and-semantic changes the
  tree-level check cannot see (dependency reversals, responsibility shifts).
- When both defenses apply, both fire (spec Edge Case): a module add/remove trips the clause
  (§2.1) *and*, if the README/map are not updated, the layout check (Check A/B) goes red at the
  next gate run.

## 4. Landing path (FR-011)

Same two-phase path as the injection clause: live global `speckit-hyperdrive` via
`propose_skill_change` → user consent → `apply_skill_change`; repo-root mirror synced by ordinary
git commit. **One proposal carries both rules (r010 orchestrator ruling, gate-decided)**: the
rule-1 and rule-7 edits land as a **single** `speckit-hyperdrive` update proposal. Basis — README
(two-phase flow section): "Applying one pending proposal for a skill invalidates the others for
that skill"; two parallel proposals against the same skill would invalidate each other, so the
mechanism permits exactly one proposal carrying both rule texts. (This closes the former open
discretionary item; FR-011 is satisfied by the same flow either way.)

## 5. Anti-contract

- No mechanical git hook (pre-commit / post-commit) — out of scope (spec Scope Boundaries).
- No grandfathering: the clause applies from its landing commit onward; SC-005 is forward-looking.
- No claim that the dependency-direction class is machine-auditable — it is a reviewer clause (F4).
- No change to rule 7's timing, `commit_landed` semantics, or the ledger schema.