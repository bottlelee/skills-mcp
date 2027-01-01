"""T004 (feature 005-architecture-context) — README ↔ tree and map ↔ tree
layout-consistency check, implemented exactly once (test-as-deliverable).

Provenance
----------
Authored blind (hyperdrive rule 21 two-phase dispatch, run r033, task T004,
anchor.phase=test-author; rule 18 barrier — materials: layout-consistency-
contract.md, data-model.md §1.3/§1.4, spec.md FR-006/FR-007/SC-001/SC-002,
tasks.md T004 + global rules; NO process history). The module IS the test:
it is T004's deliverable and the acceptance baseline for T004 段 B.

Expected state at authoring time (rule 12a RED evidence):

* **Check A RED** — the README ``## Project layout`` block carries the
  pre-existing ``workflow/`` drift (FR-008's known instance): ``src/mcp_skills/
  workflow/`` + its 6 modules are in the tree but undocumented. The red is
  F-4, naming EVERY mismatched entry in both directions. This red is the
  baseline 段 B verifies against; driving it green is T005's job (README edit)
  — assertions must NOT be weakened (rule 10).
* **Check B green** — iff T002's map is complete (hard dep T002; clean red
  attribution).
* **Cardinality green** — coverage-set enumeration yields exactly 21 keys
  (data-model §1.4, research E4).

Failure classes (layout-consistency-contract §6 — ALL fail closed; no class
may be downgraded to a pass, a skip, or a partial comparison — deliberate
divergence from the 004 doc-test skip-with-reason precedent, research E10:
the spec requires "never passes silently"):

* F-0 ``README.md`` / ``ARCHITECTURE.md`` missing from the tree → red naming
  the missing artifact path.
* F-1 ``## Project layout`` section absent/renamed → red "layout section
  missing". The same fail-closed reading is applied to the map's
  ``## Components`` section (section absent → red naming it).
* F-2 section present but no/unclosed fenced ```text block → red "layout
  block missing/unparseable: …". The same fail-closed reading is applied to a
  missing/unparseable Components table (no table, no separator, zero data
  rows, malformed row).
* F-3 a line inside the ``src/mcp_skills/`` subtree yields no normalizable
  path → red naming the offending line number + content.
* F-4 resolvable set mismatch (Check A or B) → red naming EVERY mismatched
  entry, both directions.
* F-5 a map row's Responsibility or boundary cell is empty → red naming the
  row's path.

Gate integration (contract §7; FR-007): plain pytest module under
``tests/unit/`` — joins ``pytest -q tests`` / ``make test`` with NO Makefile
change. Pure repo-file test: no storage backend, no network, no server
process — therefore NOT dual-backend parametrized (unlike store tests).

Normative sources (design references only — rule 18 barrier):

* contracts/layout-consistency-contract.md §2 (coverage set + canonical keys —
  the SINGLE normalization spec for every consumer), §3 (README
  normalization), §4 (Check A), §5 (Check B), §6 (F-0..F-5), §7 (gate).
* data-model.md §1.3 (LayoutContract: source/src_lines/tree_set/relation),
  §1.4 (CoverageSet — ship-time cardinality 21).
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

# Repo root (container: /app; host: worktree root). Same convention as the
# other repo-file tests (test_architecture_map.py, test_retention_doc_surfaces.py).
REPO = Path(__file__).resolve().parents[2]

SRC_ROOT_REL = "src/mcp_skills"  # enumeration anchor (contract §2) — not an entry
ANCHOR = SRC_ROOT_REL            # bare form (no trailing slash)
README_REL = "README.md"         # Check A source (contract §1)
MAP_REL = "ARCHITECTURE.md"      # Check B source (contract §1/§5)
SHIP_CARDINALITY = 21            # data-model §1.4 — research E4, pinned; unchanged by the r010 F4 fix

LAYOUT_HEADING_RE = re.compile(r"^##\s+Project layout\s*$")
MAP_SECTION_RE = re.compile(r"^##\s+Components\s*$")
ANY_H2_RE = re.compile(r"^##\s")
FENCE_TEXT_OPEN_RE = re.compile(r"^```text\s*$")
FENCE_CLOSE_RE = re.compile(r"^`{3,}\s*$")
TABLE_SEP_CELL_RE = re.compile(r"^:?-+:?$")

# Leading characters stripped as tree glyphs / whitespace (contract §3.3:
# strip ``├ └ │ ─`` and spaces). Indent = count of stripped leading chars:
# plain-space trees indent by spaces; glyph trees by glyph+space (tree output's
# uniform 4-chars-per-level keeps sibling/parent depth monotonic).
GLYPH_CHARS = frozenset(" \t├└│─")


# ---------------------------------------------------------------------------
# Tree-side facts (data-model §1.4; contract §2) — the ONE enumeration.
# ---------------------------------------------------------------------------


def _pruned(dirnames: list[str]) -> list[str]:
    """In-place prune of caches: ``__pycache__/`` and dot-directories
    (contract §2: exclude ``__pycache__/``, ``*.pyc``, fixtures/caches of any
    kind). ``*.pyc`` never matches the ``*.py`` filter anyway."""
    dirnames[:] = sorted(d for d in dirnames if d != "__pycache__" and not d.startswith("."))
    return dirnames


def enumerate_coverage_set() -> set[str]:
    """The pinned coverage set, canonical keys (data-model §1.4; contract §2).

    * every ``*.py`` at any depth under ``src/mcp_skills/`` EXCEPT basename
      ``__init__.py`` → canonical key = repo-relative path as spelled, NO
      trailing slash;
    * every directory at any depth THAT CONTAINS ``__init__.py`` → canonical
      key = directory path + exactly ONE trailing ``/`` (a directory WITHOUT
      ``__init__.py`` is not a package and yields no entry); the anchor
      ``src/mcp_skills/`` itself is the enumeration anchor, not an entry;
    * ``__pycache__/``, ``*.pyc``, caches excluded; no recursion outside root.

    Fails closed (names the reason) if the anchor is missing — never skips.
    """
    root = REPO / SRC_ROOT_REL
    if not root.is_dir():
        pytest.fail(
            f"coverage-set anchor missing: {SRC_ROOT_REL}/ is not a directory "
            f"under {REPO} — the layout check cannot run (fail closed)"
        )
    keys: set[str] = set()
    for dirpath, dirnames, filenames in os.walk(root):
        _pruned(dirnames)
        cur = Path(dirpath)
        rel = cur.relative_to(REPO).as_posix()
        # Package entry: directory containing __init__.py (root anchor excluded).
        if rel != SRC_ROOT_REL and (cur / "__init__.py").is_file():
            keys.add(rel + "/")
        for name in filenames:
            if name.endswith(".py") and name != "__init__.py":
                keys.add((cur / name).relative_to(REPO).as_posix())
    return keys


def _tree_facts() -> tuple[set[str], set[str]]:
    """(files, dirs) — repo-relative posix paths under the anchor.

    Kind is decided by the tree, never by the token's spelling (contract §2
    rule 3), so classification needs raw file/dir membership — not just the
    coverage set (a directory without ``__init__.py`` is a real directory but
    no coverage entry).
    """
    root = REPO / SRC_ROOT_REL
    if not root.is_dir():
        pytest.fail(
            f"coverage-set anchor missing: {SRC_ROOT_REL}/ is not a directory "
            f"under {REPO} — the layout check cannot run (fail closed)"
        )
    files: set[str] = set()
    dirs: set[str] = set()
    for dirpath, dirnames, filenames in os.walk(root):
        _pruned(dirnames)
        for name in filenames:
            files.add((Path(dirpath) / name).relative_to(REPO).as_posix())
        for d in dirnames:
            dirs.add((Path(dirpath) / d).relative_to(REPO).as_posix())
    return files, dirs


# ---------------------------------------------------------------------------
# Check A inputs — README block extraction (contract §3.1; F-0/F-1/F-2).
# ---------------------------------------------------------------------------


def _extract_layout_block() -> list[tuple[int, str]]:
    """The ``## Project layout`` first fenced ```text block (contract §3.1).

    Returns ``[(abs_lineno, text), ...]`` for the block's inner lines. Fails
    closed: F-0 README missing, F-1 heading absent/renamed, F-2 no/unclosed
    fenced block — never skips, never downgrades.
    """
    readme_path = REPO / README_REL
    if not readme_path.is_file():
        pytest.fail(
            f"F-0: {README_REL} missing from tree ({readme_path}) — "
            "layout check cannot run (fail closed)"
        )
    lines = readme_path.read_text(encoding="utf-8").splitlines()
    heading = next((i for i, ln in enumerate(lines) if LAYOUT_HEADING_RE.match(ln)), None)
    if heading is None:
        pytest.fail(
            f"F-1: layout section missing — no '## Project layout' heading in {README_REL}"
        )
    start = None
    for i in range(heading + 1, len(lines)):
        if ANY_H2_RE.match(lines[i]):
            break  # the section ends before any ```text block appears → F-2
        if FENCE_TEXT_OPEN_RE.match(lines[i].strip()):
            start = i + 1
            break
    if start is None:
        pytest.fail(
            f"F-2: layout block missing/unparseable: the '## Project layout' "
            f"section of {README_REL} contains no fenced ```text block"
        )
    for j in range(start, len(lines)):
        if FENCE_CLOSE_RE.match(lines[j].strip()):
            return [(k + 1, lines[k]) for k in range(start, j)]
    pytest.fail(
        f"F-2: layout block missing/unparseable: the ```text block after "
        f"'## Project layout' in {README_REL} is never closed"
    )


# ---------------------------------------------------------------------------
# Normalization (contract §2 rules 1–4 + §3.2–3.5; F-3) — ONE implementation.
# ---------------------------------------------------------------------------


def _strip_leading_glyphs(line: str) -> tuple[int, str]:
    """Split a block line into ``(indent, remainder)`` — strip leading tree
    glyphs (``├ └ │ ─``) and spaces (contract §3.3)."""
    n = 0
    while n < len(line) and line[n] in GLYPH_CHARS:
        n += 1
    return n, line[n:]


def _token_after_comment(remainder: str) -> str:
    """Strip the trailing ``#`` comment and trailing whitespace (contract
    §3.3); the remainder is the path token."""
    return remainder.split("#", 1)[0].rstrip()


def _inside_src(path: str) -> bool:
    return path == ANCHOR or path.startswith(ANCHOR + "/")


def normalize_layout_block(
    block: list[tuple[int, str]],
    tree_files: set[str],
    tree_dirs: set[str],
) -> tuple[set[str], list[tuple[int, str]]]:
    """Normalize the README block to canonical src keys (contract §2/§3).

    Indentation-stack walk (contract §3.2/§3.5): the ``src/mcp_skills/`` root
    line seeds the stack and is NOT an entry; directory-shaped tokens push;
    children resolve under the stack top.

    Returns ``(src_lines, f3_errors)``:

    * ``src_lines`` — canonical keys of every block entry resolving under
      ``src/mcp_skills/`` (LayoutContract.src_lines, data-model §1.3 — the
      only compared subset). Tokens outside ``src/`` (root files, ``tests/``,
      ``templates/``, ``skills/``) are IGNORED by the comparison, not errors
      (contract §3.4). ``__init__.py`` tokens are markers — skipped, never
      entries (contract §2 rule 3). A documented path that resolves to
      nothing in the tree stays under its candidate key and surfaces later as
      an F-4 "documented but not in tree" mismatch — honest drift, never
      silently dropped (contract §2 rule 4).
    * ``f3_errors`` — ``(lineno, content)`` for every line inside the
      ``src/mcp_skills/`` subtree that yields no normalizable path (contract
      §6 F-3). Blank/comment-only lines outside the subtree are informational.
    """
    stack: list[tuple[int, str]] = []  # (indent, dir path) — indentation stack
    src_lines: set[str] = set()
    f3_errors: list[tuple[int, str]] = []
    for lineno, raw in block:
        indent, remainder = _strip_leading_glyphs(raw)
        token = _token_after_comment(remainder)
        if not token:
            # No normalizable path. An empty line denotes no tree node, so the
            # stack is untouched; subtree membership = current stack top.
            # F-3 applies INSIDE the src subtree only (contract §3.4/§6).
            parent = stack[-1][1] if stack else ""
            if _inside_src(parent):
                f3_errors.append((lineno, raw))
            continue
        while stack and stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1] if stack else ""
        candidate = f"{parent}/{token.rstrip('/')}" if parent else token.rstrip("/")
        if candidate == ANCHOR:
            # The enumeration anchor line seeds the stack; not an entry
            # (contract §2/§3.5).
            stack.append((indent, candidate))
            continue
        if not _inside_src(candidate):
            # Outside src/ — ignored for the comparison, not an error
            # (contract §3.4); still tracked when directory-shaped so the
            # stack stays correct for whatever follows.
            if token.endswith("/") or candidate in tree_dirs:
                stack.append((indent, candidate))
            continue
        # Inside the src subtree — normalize to a canonical key (contract §2).
        base = candidate.rsplit("/", 1)[-1]
        if base == "__init__.py":
            # Marker, never an entry (contract §2 rule 3).
            continue
        if token.endswith("/") or candidate in tree_dirs:
            # Package candidate: directory + exactly ONE trailing slash. Kind
            # comes from the tree, so ``store`` and ``store/`` normalize
            # identically (contract §2 rule 3).
            src_lines.add(candidate + "/")
            stack.append((indent, candidate))
        else:
            # Module (``.py``) and unclassifiable remainders alike stay under
            # their candidate key — a non-tree path surfaces as F-4 "documented
            # but not in tree" (contract §2 rule 4: honest drift, never
            # silently dropped).
            src_lines.add(candidate)
    return src_lines, f3_errors


# ---------------------------------------------------------------------------
# Check B inputs — ARCHITECTURE.md Components table (contract §5; F-0/F-1/F-2).
# ---------------------------------------------------------------------------


def _parse_components_table() -> list[tuple[int, str, list[str]]]:
    """Components-table data rows of ``ARCHITECTURE.md`` (contract §5).

    Returns ``[(abs_lineno, path_cell, cells), ...]`` where ``path_cell`` is
    the backtick-stripped first cell and ``cells`` the stripped row cells.
    Fails closed: F-0 map missing, F-1-class ``## Components`` section
    absent/renamed, F-2-class missing/unparseable table (no table, missing
    separator, zero data rows, malformed row, un-backticked path cell) —
    never skips, never downgrades.
    """
    map_path = REPO / MAP_REL
    if not map_path.is_file():
        pytest.fail(
            f"F-0: {MAP_REL} missing from tree ({map_path}) — "
            "Check B cannot run (fail closed)"
        )
    lines = map_path.read_text(encoding="utf-8").splitlines()
    heading = next((i for i, ln in enumerate(lines) if MAP_SECTION_RE.match(ln)), None)
    if heading is None:
        pytest.fail(
            f"F-1: layout section missing — no '## Components' heading in {MAP_REL}"
        )
    end = len(lines)
    for i in range(heading + 1, len(lines)):
        if ANY_H2_RE.match(lines[i]):
            end = i
            break
    section = lines[heading + 1 : end]
    t = next((i for i, ln in enumerate(section) if ln.lstrip().startswith("|")), None)
    if t is None:
        pytest.fail(
            f"F-2: layout block missing/unparseable: the '## Components' "
            f"section of {MAP_REL} contains no table"
        )
    if t + 1 >= len(section) or not section[t + 1].lstrip().startswith("|"):
        pytest.fail(
            f"F-2: layout block missing/unparseable: Components table header at "
            f"{MAP_REL} line {heading + t + 2} has no separator row"
        )
    sep_cells = [c.strip() for c in section[t + 1].strip().strip("|").split("|")]
    if not sep_cells or not all(TABLE_SEP_CELL_RE.match(c) for c in sep_cells):
        pytest.fail(
            f"F-2: layout block missing/unparseable: row after the Components "
            f"table header is not a separator row: {section[t + 1]!r}"
        )
    rows: list[tuple[int, str, list[str]]] = []
    for i in range(t + 2, len(section)):
        ln = section[i]
        if not ln.lstrip().startswith("|"):
            break  # end of the table
        lineno = heading + i + 2  # 1-based line number in the file
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if len(cells) < 3:
            pytest.fail(
                f"F-2: layout block missing/unparseable: Components table row at "
                f"{MAP_REL} line {lineno} has fewer than 3 cells "
                f"(Component / Responsibility / Owns-Does-NOT-own): {ln!r}"
            )
        path_cell = cells[0]
        if not (path_cell.startswith("`") and path_cell.endswith("`") and len(path_cell) >= 2):
            pytest.fail(
                f"F-2: layout block missing/unparseable: Components table row at "
                f"{MAP_REL} line {lineno} first cell is not backticked: {path_cell!r}"
            )
        rows.append((lineno, path_cell.strip("`").strip(), cells))
    return rows


def _normalize_map_cell(
    path: str, tree_files: set[str], tree_dirs: set[str]
) -> str | None:
    """Map-cell path → canonical key (contract §2 rules 1–4; §5).

    Same key space as Check A: module = path as spelled, no trailing slash;
    package = directory + exactly ONE trailing slash; kind decided by the
    tree, never by the cell's spelling. Returns ``None`` for ``__init__.py``
    markers (never entries, contract §2 rule 3).
    """
    candidate = path.rstrip("/")
    base = candidate.rsplit("/", 1)[-1]
    if base == "__init__.py":
        return None
    if candidate in tree_dirs or path.endswith("/"):
        return candidate + "/"
    return candidate


# ---------------------------------------------------------------------------
# Check A — README layout block ≡ tree (contract §4; FR-006/SC-002).
# ---------------------------------------------------------------------------


def test_check_a_readme_layout_matches_tree():
    """``src_lines`` ≡ ``tree_set`` on canonical keys (LayoutContract.relation,
    data-model §1.3): set equality, both directions; every mismatch named."""
    tree_set = enumerate_coverage_set()
    tree_files, tree_dirs = _tree_facts()
    block = _extract_layout_block()
    src_lines, f3_errors = normalize_layout_block(block, tree_files, tree_dirs)
    if f3_errors:
        named = "; ".join(f"line {ln}: {content!r}" for ln, content in f3_errors)
        pytest.fail(
            f"F-3: unnormalizable line(s) inside the {SRC_ROOT_REL}/ subtree: {named}"
        )
    undocumented = sorted(tree_set - src_lines)  # in tree but not documented
    phantom = sorted(src_lines - tree_set)       # documented but not in tree
    if undocumented or phantom:
        parts = [
            "F-4: Check A mismatch — README '## Project layout' block ≢ src tree "
            f"(canonical keys, contract §2/§4):",
            f"in tree but not documented ({len(undocumented)}):",
            *(f"  - {k}" for k in undocumented),
            f"documented but not in tree ({len(phantom)}):",
            *(f"  - {k}" for k in phantom),
        ]
        pytest.fail("\n".join(parts))
    # Green path: set equality holds (LayoutContract.relation).
    assert src_lines == tree_set


# ---------------------------------------------------------------------------
# Check B — map components ≡ tree + structural floor (contract §5; SC-001).
# ---------------------------------------------------------------------------


def test_check_b_map_components_match_tree():
    """``map_set`` ≡ ``tree_set`` (set equality, both directions, every
    mismatch named) + FR-003 structural floor: every row's Responsibility and
    Owns/Does-NOT-own cells non-empty (presence, not prose quality — contract
    §8: prose quality is reviewer-owned)."""
    tree_set = enumerate_coverage_set()
    tree_files, tree_dirs = _tree_facts()
    rows = _parse_components_table()
    if not rows:
        pytest.fail(
            f"F-2: layout block missing/unparseable: Components table in "
            f"{MAP_REL} has header + separator but ZERO data rows"
        )
    map_set: set[str] = set()
    empty_floor: list[str] = []
    for lineno, path, cells in rows:
        responsibility, boundary = cells[1], cells[2]
        if not responsibility or not boundary:
            empty_floor.append(
                f"line {lineno}: `{path}` — "
                + ", ".join(
                    label
                    for label, cell in (
                        ("empty Responsibility cell", responsibility),
                        ("empty boundary (Owns/Does-NOT-own) cell", boundary),
                    )
                    if not cell
                )
            )
        key = _normalize_map_cell(path, tree_files, tree_dirs)
        if key is not None:  # __init__.py markers never entries
            map_set.add(key)
    if empty_floor:
        pytest.fail(
            "F-5: map row(s) missing a structural-floor cell (FR-003; "
            f"contract §6): {'; '.join(empty_floor)}"
        )
    missing = sorted(tree_set - map_set)  # in tree but not in map
    extra = sorted(map_set - tree_set)    # in map but not in tree
    if missing or extra:
        parts = [
            "F-4: Check B mismatch — ARCHITECTURE.md Components table ≢ src "
            f"tree (canonical keys, contract §2/§5):",
            f"in tree but not in map ({len(missing)}):",
            *(f"  - {k}" for k in missing),
            f"in map but not in tree ({len(extra)}):",
            *(f"  - {k}" for k in extra),
        ]
        pytest.fail("\n".join(parts))
    # Green path: set equality holds (SC-001 coverage).
    assert map_set == tree_set


# ---------------------------------------------------------------------------
# Coverage-set cardinality (data-model §1.4 — pinned; assert it).
# ---------------------------------------------------------------------------


def test_coverage_set_cardinality_at_ship_time():
    """Ship-time cardinality 21 (data-model §1.4; research E4 — unchanged by
    the r010 F4 fix: ``store/`` and ``workflow/`` both contain
    ``__init__.py``, so both remain package entries)."""
    tree_set = enumerate_coverage_set()
    assert len(tree_set) == SHIP_CARDINALITY, (
        f"coverage-set cardinality drifted: expected {SHIP_CARDINALITY} "
        f"(data-model §1.4), found {len(tree_set)}: {sorted(tree_set)}"
    )


# ---------------------------------------------------------------------------
# Parser self-tests (synthetic block, real tree facts) — prove the RED above
# is attributable to documentation drift, not to a parser bug (段 B mandate:
# collection errors / parser bugs must be fixed until runnable). Pure: no
# repo-file mutation.
# ---------------------------------------------------------------------------


def test_normalizer_canonical_keys_glyphs_and_markers():
    """Glyph/comment stripping, ``__init__.py`` marker skip, outside-src
    tokens ignored (not errors), anchor seeds the stack without becoming an
    entry, and kind decided by the tree: ``workflow`` (no trailing slash)
    normalizes to the package key ``src/mcp_skills/workflow/`` exactly like
    ``workflow/`` (contract §2 rule 3 / §3)."""
    tree_files, tree_dirs = _tree_facts()
    block = [
        (1, "pyproject.toml"),                          # outside src → ignored
        (2, "tests/"),                                  # outside src → ignored (dir)
        (3, "  unit/"),                                 # outside src → ignored
        (4, "src/mcp_skills/"),                         # anchor → stack seed, no entry
        (5, "├── __init__.py"),                         # marker → skipped
        (6, "├── __main__.py   # CLI: stdio | http"),   # module key
        (7, "├── store/"),                              # package key
        (8, "│   ├── base.py"),                         # module under store/
        (9, "├── workflow"),                            # NO trailing slash — kind from tree
        (10, "    └── contract.py  # ledger schema"),   # module under workflow/
    ]
    src_lines, f3_errors = normalize_layout_block(block, tree_files, tree_dirs)
    assert f3_errors == []
    assert src_lines == {
        "src/mcp_skills/__main__.py",
        "src/mcp_skills/store/",
        "src/mcp_skills/store/base.py",
        "src/mcp_skills/workflow/",
        "src/mcp_skills/workflow/contract.py",
    }


def test_normalizer_f3_names_unnormalizable_lines_in_src_subtree():
    """F-3: a line inside the src subtree yielding no normalizable path is
    named (line no. + content); the same blank line OUTSIDE src is ignored
    (contract §3.4/§6)."""
    tree_files, tree_dirs = _tree_facts()
    block = [
        (1, "README.md"),                # outside → ignored
        (2, ""),                         # blank outside src → ignored, NOT F-3
        (3, "src/mcp_skills/"),          # anchor
        (4, "  store/"),                 # package
        (5, ""),                         # blank INSIDE src subtree → F-3
        (6, "    # only a comment"),     # comment-only INSIDE src subtree → F-3
        (7, "    base.py"),              # fine
    ]
    src_lines, f3_errors = normalize_layout_block(block, tree_files, tree_dirs)
    assert f3_errors == [(5, ""), (6, "    # only a comment")]
    assert src_lines == {"src/mcp_skills/store/", "src/mcp_skills/store/base.py"}


def test_normalizer_keeps_phantom_candidates_for_f4():
    """Contract §2 rule 4: a documented path that resolves to nothing in the
    tree stays in ``src_lines`` under its candidate key (module and
    directory-shaped alike) — honest drift, surfaces as F-4, never dropped."""
    tree_files, tree_dirs = _tree_facts()
    block = [
        (1, "src/mcp_skills/"),
        (2, "  ghost.py"),   # .py, absent from tree → candidate module key
        (3, "  tools/"),     # dir-shaped, absent from tree → candidate package key
    ]
    src_lines, f3_errors = normalize_layout_block(block, tree_files, tree_dirs)
    assert f3_errors == []
    assert "src/mcp_skills/ghost.py" in src_lines
    assert "src/mcp_skills/tools/" in src_lines