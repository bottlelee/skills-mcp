# Contract — Layout Consistency Check (README ↔ tree, map ↔ tree)

Feature 005-architecture-context. Normative for FR-006, FR-007, FR-008, SC-002, SC-003, SC-001, and Edge Cases (missing section, unparseable block, generated files, F5).
Enforcement surface: one pytest module `tests/unit/test_layout_consistency.py`, executed inside the `make test` container gate (research E1/R4).

## 1. Inputs (both must exist in the image)

| Artifact | Role | In image? |
|---|---|---|
| `README.md` `## Project layout` fenced ```` ```text ```` block | the documented structure | yes (`Dockerfile:25`) |
| `src/mcp_skills/` tree | the actual structure | yes (`Dockerfile:26`) |
| `ARCHITECTURE.md` `## Components` table | the map's component entries | **added by this feature** (Dockerfile COPY — §4) |

**Fail-closed precondition**: if `README.md` or `ARCHITECTURE.md` is absent from the working tree,
the check fails red naming the missing artifact. It never skips. (Deliberate divergence from the
004 doc-test skip-with-reason precedent — research E10 — because the spec requires "never passes
silently".)

## 2. Coverage set + canonical key (pinned — F3; r010 F4 fix — single canonical key spec)

Single enumeration algorithm shared by both checks (data-model §1.4), **and** the single
normalization spec shared by **every** consumer: Check A's `src_lines`, Check B's `map_set`, the
data-model definitions (§1.2/§1.4), and the one pytest implementation (which implements it exactly
once):

```text
enumerate(root = src/mcp_skills/):
  include: every *.py at any depth, EXCEPT basename == "__init__.py"
           → canonical key = the repo-relative path as spelled, NO trailing slash
  include: every directory at any depth THAT CONTAINS __init__.py
           → canonical key = the directory path + exactly ONE trailing "/"
           (a directory WITHOUT __init__.py is NOT a package and yields NO entry;
            the root src/mcp_skills/ itself is the enumeration anchor, not an entry)
  exclude: __pycache__/, *.pyc, fixtures/caches of any kind
  no recursion outside root
```

The previous wording "every directory at any depth → one package entry each" was the F4
contradiction (it disagreed with research E4/R2's "packages = directories with `__init__.py`" and
with the map contract's trailing-slash keys); it is removed here. E4's granularity is authoritative.

**Canonical key rules (normative — single source of truth)**:

1. **Module key**: `src/mcp_skills/<...>.py` with basename ≠ `__init__.py`, **no trailing slash**.
2. **Package key**: `src/mcp_skills/<pkg>/` — the directory path **with exactly one trailing
   slash**. Package = directory containing `__init__.py` (at any depth).
3. **External sources normalize into the same key space**: a README block token or an
   `ARCHITECTURE.md` table cell is classified against the tree — a `.py` token (≠`__init__.py`) is
   a module key as spelled; a directory-shaped token (trailing `/`, or resolves to a directory in
   the tree) is a package candidate key (dir + `/`); `__init__.py` tokens are skipped (markers,
   never entries). **Kind comes from the tree, never from the token's spelling** — `store/` and
   `store` normalize identically to `src/mcp_skills/store/`.
4. A documented path that is neither a tree member nor classifiable as one stays in `src_lines`
   under its candidate key and surfaces as an F-4 "documented but not in tree" mismatch — honest
   drift, never silently dropped.

Out of the set by decision (research R2): `tests/`, root files, `templates/`, `skills/`, `specs/` —
infrastructure, not source components. Ship-time cardinality: **21** (research E4 — unchanged by
the F4 fix: `store/` and `workflow/` both contain `__init__.py`, so both remain package entries).

## 3. Normalization (how a path is read from the README block)

1. Locate the `## Project layout` heading. Take the first fenced ```` ```text ```` block after it.
2. Walk lines in order, maintaining a directory stack driven by indentation.
3. For each line: strip leading tree glyphs (`├`, `└`, `│`, `─`, spaces) and any trailing `#`
   comment; the remainder is the path token. Emit its **canonical key per §2**: directory-shaped
   tokens → package key (dir + one `/`); `.py` tokens (≠`__init__.py`) → module key as spelled;
   kind is decided by the tree, not by the token's trailing slash (the §3 wording that used to
   "strip trailing `/`" was the F4 contradiction and is replaced).
4. A canonical key that resolves under `src/mcp_skills/` yields a **src entry**: module or package
   per §2. Tokens outside `src/` (root files, `tests/`, `templates/`, `skills/`) are **ignored by
   the comparison** (spec Assumption — drift target is the source tree) but their presence is not
   an error.
5. The `src/mcp_skills/` root line itself seeds the stack; it is not an entry (enumeration anchor).

## 4. Check A — README block ↔ tree (FR-006/SC-002/SC-003)

Compute `src_lines` (canonical keys of the normalized src entries from the README block, §2/§3)
and `tree_set` (§2). Assert **set equality on canonical keys**. Failure message must name **every**
mismatched entry in both directions:

- `in tree but not documented` (e.g. `src/mcp_skills/workflow/` and its modules — the FR-008 known drift);
- `documented but not in tree`.

**Ship condition (FR-008/SC-003)**: at the moment the check ships it is green against the current
tree — the README `## Project layout` block is updated in the same feature to add the `workflow/`
subtree (and any other currently-undocumented src entries). Pre-existing drift is resolved, not
grandfathered.

## 5. Check B — map components ↔ tree (FR-002/SC-001)

Extract the Component-table paths from `ARCHITECTURE.md` (backticked first cell of each row, §3 of
the map contract) and normalize each to its canonical key per §2 (module cells: no trailing slash;
package cells: exactly one trailing slash — the map contract's byte-identical requirement is now
consistent with this contract, the F4 contradiction removed). Compute `map_set`. Assert **set
equality** with `tree_set` (§2), naming every mismatch. Also assert each row's Responsibility and
Owns/Does-NOT-own cells are non-empty (FR-003 structural floor — the mechanical check verifies
presence, not prose quality).

## 6. Failure classes (all fail closed — F5)

| # | Condition | Red message must name |
|---|---|---|
| F-0 | `README.md` or `ARCHITECTURE.md` missing from tree | the missing artifact path |
| F-1 | `## Project layout` section absent/renamed | "layout section missing" |
| F-2 | Section present but no (or unclosed) fenced ```` ```text ```` block | "layout block missing/unparseable: …" |
| F-3 | A line inside the `src/mcp_skills/` subtree yields no normalizable path | the offending line number + content |
| F-4 | Resolvable set mismatch (Check A or B) | every mismatched entry, both directions |
| F-5 | A map row's Responsibility or boundary cell is empty | the row's path |

No failure class may be silently downgraded to a pass, a skip, or a partial comparison.

## 7. Gate integration (FR-007 / Constitution Principle I)

- The check is a plain pytest module under `tests/unit/`; `make test` (`podman build` +
  `podman run … -m pytest -q tests`) picks it up with **no Makefile change** (research E1).
- It is a pure repo-file test: no storage backend, no network, no server process — therefore not
  dual-backend parametrized (unlike store tests).
- Green delivery requires this check green alongside the rest of the suite.

## 8. Anti-contract

- No grandfathering of pre-existing drift (FR-008).
- No tolerance for unparseable blocks (F5) — "the block exists but is weird" is red, not skip.
- No comparison of non-src README lines against the tree (they are informational).
- No assertion on map prose quality beyond the §5 structural floor (human review owns that).