"""T002 (feature 005-architecture-context) — 段 A blind acceptance tests for
the living architecture map ``ARCHITECTURE.md`` (RED-first baseline).

Provenance
----------
Authored blind (hyperdrive rule 21 two-phase dispatch; rule 18 barrier —
materials: spec.md US1/FR-001..004/SC-001/SC-006, plan.md D1–D9, tasks.md T002
測面, design contracts, data-model.md; NO process history) as the acceptance
baseline for T002 段 B. At authoring time the artifact does not exist yet, so
this suite is EXPECTED RED — the red run is T002's rule-12a RED evidence.
段 B must drive it green WITHOUT weakening assertions (rule 10).

Test surfaces (tasks.md T002 段 A):

(a) Q9 executable caps (quickstart Q9; map contract §3 rule 5; SC-006/FR-013):

    * exactly ONE ``ARCHITECTURE*.md`` at the repo root
      (``ls ARCHITECTURE*.md | wc -l`` == 1);
    * ``wc -l`` ≤ 300;
    * ``wc -w`` ≤ 3000;
    * ``^## `` headings EXACTLY the four required sections, in order —
      Overview / Components / Reusable infrastructure / Boundary rules
      (any other ``##`` heading, e.g. a C4-style layer, fails).

(b) structural checks (map contract §2/§3; layout-consistency-contract §2/§5):

    * four sections present + ordered (covered by the Q9 heading check above,
      which is the pinned superset: exactly-four ⇒ four present + ordered);
    * Components table parseable (header + separator + ≥1 data row);
    * every coverage-set member (layout contract §2 enumeration algorithm —
      the tree-side fact source) has a corresponding table row;
    * no out-of-set rows (set equality, both directions);
    * every row's Responsibility + Owns/Does-NOT-own cells non-empty
      (FR-003 structural floor — layout contract §5: presence, not prose
      quality; prose quality is reviewer-owned, layout contract §8);
    * no ``workflow/`` → ``store/`` dependency listed (existing FR-024
      boundary; map contract §2 row 4 / data-model §1.2).

Normative sources (design references only — rule 18 barrier):

* specs/005-architecture-context/contracts/architecture-map-contract.md
  (§1 location/medium, §2 sections, §3 table format + pinned caps, §5 anti-contract);
* specs/005-architecture-context/contracts/layout-consistency-contract.md §2
  (coverage-set enumeration + canonical key rules — single source of truth);
* specs/005-architecture-context/data-model.md §1.1 (ArchitectureMap), §1.2
  (Component), §1.4 (CoverageSet — ship-time cardinality 21).

Fail-closed discipline (layout contract §1/§6, F5): a missing artifact,
unparseable section/table, or malformed cell is a RED FAIL naming the reason
— never a skip, never a silent partial pass, no downgrade to green.

Naming: deliberately NOT ``test_layout_consistency.py`` — that module is T004's
deliverable (Check A + Check B, the one canonical-key implementation); this
file is T002's independent acceptance baseline for the map artifact itself.
Runs inside the ``make test`` container gate automatically (repo-root file +
``src/`` tree both ship in the image — Dockerfile WORKDIR /app).
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

# Repo root (container: /app; host: worktree root). Same convention as the
# other repo-file tests (test_retention_doc_surfaces.py, test_governance_limitation_docs.py).
REPO = Path(__file__).resolve().parents[2]

# --- Q9 executable caps (map contract §3 rule 5; quickstart Q9; SC-006) ------

MAP_GLOB = "ARCHITECTURE*.md"
MAX_LINES = 300  # wc -l
MAX_WORDS = 3000  # wc -w
REQUIRED_SECTIONS = [
    "Overview",
    "Components",
    "Reusable infrastructure",
    "Boundary rules",
]

# --- tree-side facts (layout-consistency-contract §2; data-model §1.4) -------

SRC_ROOT_REL = "src/mcp_skills"
SHIP_CARDINALITY = 21  # research E4 — pinned; unchanged by the r010 F4 fix
WORKFLOW_PREFIX = "src/mcp_skills/workflow"


# ---------------------------------------------------------------------------
# Coverage-set enumeration (layout-consistency-contract §2 — single source of
# truth; data-model §1.4). Implemented here for T002's acceptance baseline;
# T004's check module owns the one canonical implementation for Check A/B.
# ---------------------------------------------------------------------------


def enumerate_coverage_set() -> set[str]:
    """Pinned coverage set, canonical keys (layout contract §2):

    * every ``*.py`` at any depth under ``src/mcp_skills/`` EXCEPT basename
      ``__init__.py`` → key = repo-relative path as spelled, NO trailing slash;
    * every directory at any depth THAT CONTAINS ``__init__.py`` → key =
      directory path + exactly ONE trailing ``/`` (the root ``src/mcp_skills/``
      itself is the enumeration anchor, not an entry);
    * ``__pycache__/``, ``*.pyc``, fixtures/caches excluded; no recursion
      outside the root.
    """
    root = REPO / SRC_ROOT_REL
    if not root.is_dir():
        pytest.fail(f"coverage-set anchor missing: {root} is not a directory")
    keys: set[str] = set()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
        cur = Path(dirpath)
        rel = cur.relative_to(REPO).as_posix()
        # Package entry: directory containing __init__.py (root anchor excluded).
        if rel != SRC_ROOT_REL and (cur / "__init__.py").is_file():
            keys.add(rel + "/")
        for name in sorted(filenames):
            if name.endswith(".py") and name != "__init__.py":
                keys.add((cur / name).relative_to(REPO).as_posix())
    return keys


# ---------------------------------------------------------------------------
# Map artifact access (fail-closed — layout contract §1: never skips)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def map_matches():
    """``ARCHITECTURE*.md`` files at the repo root (Q9 cap input)."""
    return sorted(REPO.glob(MAP_GLOB))


def _single_map(matches) -> Path:
    """Resolve the one-and-only map file; RED naming the defect (Q9 cap)."""
    if len(matches) != 1:
        pytest.fail(
            "Q9 cap violated: expected exactly ONE ARCHITECTURE*.md at the repo "
            f"root, found {len(matches)}: {[m.name for m in matches]!r} "
            "(map contract §3 rule 5)"
        )
    return matches[0]


def _load_text(path: Path) -> str:
    """Read the map as UTF-8 text; non-UTF-8 is a RED FAIL (map contract §1)."""
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        pytest.fail(f"{path.name} is not valid UTF-8 (map contract §1): {exc}")


def wc_lines(data: bytes) -> int:
    """``wc -l`` semantics: count of newline bytes."""
    return data.count(b"\n")


def wc_words(text: str) -> int:
    """``wc -w`` semantics: runs of non-whitespace."""
    return len(text.split())


# ---------------------------------------------------------------------------
# Markdown parsing (sections + Components table) — fail-closed
# ---------------------------------------------------------------------------

HEADING_RE = re.compile(r"^## (.+?)\s*$")
BACKTICK_RE = re.compile(r"`([^`]+)`")
SEPARATOR_CELL_RE = re.compile(r"^:?-+:?$")
PATH_TOKEN_RE = re.compile(r"[A-Za-z0-9_./-]+")


def map_headings(text: str) -> list[str]:
    """Titles of every ``^## `` heading, in document order (Q9 ``grep -n '^## '``
    semantics — line-based, fence-unaware, exactly as the pinned check)."""
    return [m.group(1) for ln in text.splitlines() if (m := HEADING_RE.match(ln))]


def section_lines(text: str, title: str) -> list[str]:
    """Lines under ``## <title>`` up to the next ``## `` heading or EOF.
    RED FAIL naming the section when it is absent (map contract §2)."""
    lines = text.splitlines()
    start = None
    for i, ln in enumerate(lines):
        m = HEADING_RE.match(ln)
        if m and m.group(1) == title:
            start = i + 1
            break
    if start is None:
        pytest.fail(f"required section missing: `## {title}` (map contract §2)")
    end = len(lines)
    for i in range(start, len(lines)):
        if HEADING_RE.match(lines[i]):
            end = i
            break
    return lines[start:end]


def split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_components_table(section: list[str]) -> tuple[list[str], list[tuple[str, list[str]]]]:
    """Parse the Components Markdown table.

    Mechanical floor (map contract §3; layout contract §5): the first
    contiguous pipe-block in the section must be a well-formed table —
    header row + separator row + ≥1 data row. Returns ``(header_cells,
    [(raw_line, cells), …])``. RED FAIL on any defect.
    """
    blocks: list[list[str]] = []
    cur: list[str] = []
    for ln in section:
        if ln.strip().startswith("|"):
            cur.append(ln.strip())
        elif cur:
            blocks.append(cur)
            cur = []
    if cur:
        blocks.append(cur)
    if not blocks:
        pytest.fail(
            "Components table missing: no Markdown table (pipe-block) found "
            "in the `## Components` section (map contract §3)"
        )
    block = blocks[0]
    if len(block) < 3:
        pytest.fail(
            "Components table unparseable: needs header + separator + ≥1 data "
            f"row, found {len(block)} row(s): {block!r}"
        )
    header = split_row(block[0])
    separator = split_row(block[1])
    if not all(SEPARATOR_CELL_RE.match(c) for c in separator):
        pytest.fail(f"Components table unparseable: row 2 is not a separator row: {block[1]!r}")
    if len(separator) != len(header):
        pytest.fail(
            f"Components table unparseable: separator has {len(separator)} cells, "
            f"header has {len(header)}"
        )
    return header, [(raw, split_row(raw)) for raw in block[2:]]


def _norm_header(cell: str) -> str:
    return re.sub(r"[_\-]+", " ", cell.lower())


def _find_column(header: list[str], needle: str) -> int:
    for i, cell in enumerate(header):
        if needle in _norm_header(cell):
            return i
    return -1


def column_indices(header: list[str]) -> tuple[int, int, int]:
    """Locate the Responsibility / Owns-Does-NOT-own / Depends-on columns by
    header markers (map contract §3 column layout — ``Responsibility``,
    ``Owns / Does NOT own``, ``Depends on (allowed)``). Markers are matched on
    normalized (case/underscore/dash-insensitive) header text. RED FAIL naming
    the missing column(s) — a table without them cannot satisfy FR-003."""
    resp = _find_column(header, "responsibility")
    boundary = _find_column(header, "not own")
    depends = _find_column(header, "depend")
    missing = [
        name
        for name, idx in (
            ("Responsibility", resp),
            ("Owns/Does-NOT-own", boundary),
            ("Depends-on", depends),
        )
        if idx < 0
    ]
    if missing:
        pytest.fail(
            f"Components table header missing required column(s) {missing} "
            f"(map contract §3): header = {header!r}"
        )
    return resp, boundary, depends


def row_path_key(cell: str, raw_row: str) -> str | None:
    """First-cell backticked path → canonical key (layout contract §2 rules
    1–3: module = path as spelled, no trailing slash; directory-shaped token =
    package key, dir + exactly one trailing slash; ``__init__.py`` tokens are
    markers and are skipped — never entries). RED FAIL when the first cell
    carries no backticked path."""
    m = BACKTICK_RE.search(cell)
    if m is None:
        pytest.fail(
            f"map row without a backticked canonical path in its first cell "
            f"(map contract §3 rule 1): {raw_row!r}"
        )
    token = m.group(1).strip()
    if Path(token).name == "__init__.py":
        return None  # marker — skipped per layout contract §2 rule 3
    if token.endswith("/"):
        return token.rstrip("/") + "/"  # directory-shaped → package key
    if (REPO / token).is_dir():
        return token + "/"  # resolves to a directory → package candidate key
    return token  # module as spelled; unknown paths surface as out-of-set (honest drift)


def _cell(cells: list[str], idx: int) -> str:
    return cells[idx].strip() if idx < len(cells) else ""


def parse_map(matches) -> tuple[set[str], list[tuple[str, list[str]]], tuple[int, int, int]]:
    """Shared parse for the structural tests: ``(tree_set, entries,
    column_indices)`` where ``entries`` is ``[(canonical_key, cells), …]``
    (``__init__.py`` marker rows dropped)."""
    tree = enumerate_coverage_set()
    text = _load_text(_single_map(matches))
    header, rows = parse_components_table(section_lines(text, "Components"))
    col_idx = column_indices(header)
    entries: list[tuple[str, list[str]]] = []
    for raw, cells in rows:
        key = row_path_key(cells[0] if cells else "", raw)
        if key is not None:
            entries.append((key, cells))
    return tree, entries, col_idx


def _mentions_store(dep_cell: str) -> bool:
    """True when a Depends-on cell references the ``store/`` subtree in any
    path shape (``store``, ``store/``, ``src/mcp_skills/store/base.py`` …)."""
    for tok in PATH_TOKEN_RE.findall(dep_cell):
        if "store" in tok.rstrip("/").split("/"):
            return True
    return False


# ---------------------------------------------------------------------------
# (a) Q9 executable caps
# ---------------------------------------------------------------------------


def test_q9_exactly_one_map_file_at_root(map_matches):
    """Q9: ``ls ARCHITECTURE*.md | wc -l`` == 1 (map contract §3 rule 5)."""
    found = [m.name for m in map_matches]
    assert len(map_matches) == 1, (
        f"Q9 cap: exactly ONE ARCHITECTURE*.md at the repo root; found "
        f"{len(map_matches)}: {found!r} (map contract §3 rule 5)"
    )


def test_q9_line_cap(map_matches):
    """Q9: ``wc -l`` ≤ 300 (SC-006 read budget; map contract §3 rule 5)."""
    data = _single_map(map_matches).read_bytes()
    n = wc_lines(data)
    assert n <= MAX_LINES, (
        f"Q9 cap: wc -l = {n} > {MAX_LINES} lines (SC-006 — the map must stay "
        "a single document readable in <10 minutes)"
    )


def test_q9_word_cap(map_matches):
    """Q9: ``wc -w`` ≤ 3000 (SC-006; map contract §3 rule 5)."""
    text = _load_text(_single_map(map_matches))
    n = wc_words(text)
    assert n <= MAX_WORDS, (
        f"Q9 cap: wc -w = {n} > {MAX_WORDS} words (SC-006 read budget — "
        "any bloat past it fails the cap)"
    )


def test_q9_sections_exactly_four_in_order(map_matches):
    """Q9: ``^## `` headings are EXACTLY the four required sections, in order
    (map contract §2/§3 rule 5). Any other ``##`` heading — e.g. a C4-style
    layer — fails (FR-013); this is also the (b) 'four sections present +
    ordered' check in its pinned superset form."""
    text = _load_text(_single_map(map_matches))
    headings = map_headings(text)
    assert headings == REQUIRED_SECTIONS, (
        "Q9 cap: `##` headings must be exactly the four required sections in "
        f"order {REQUIRED_SECTIONS}; found {headings!r} (map contract §2/§3 "
        "rule 5 — any other ## heading, e.g. a C4-style layer, fails FR-013)"
    )


# ---------------------------------------------------------------------------
# (b) structural checks
# ---------------------------------------------------------------------------


def test_components_table_parseable(map_matches):
    """(b): the Components table is a well-formed Markdown table —
    header + separator + ≥1 data row (map contract §3)."""
    text = _load_text(_single_map(map_matches))
    header, rows = parse_components_table(section_lines(text, "Components"))
    assert header, "Components table header row is empty"
    assert rows, (
        "Components table has no data rows — needs header + separator + ≥1 "
        "data row (map contract §3)"
    )


def test_every_coverage_member_has_a_row(map_matches):
    """(b)/SC-001: every coverage-set member (layout contract §2 enumeration)
    has a Components row — set equality, missing side named per entry."""
    tree, entries, _ = parse_map(map_matches)
    map_set = {key for key, _ in entries}
    missing = sorted(tree - map_set)
    assert not missing, (
        "SC-001: coverage-set members without a Components row "
        f"({len(missing)}): {missing}"
    )


def test_no_out_of_set_rows(map_matches):
    """(b)/map contract §3 rule 2: no table row outside the pinned coverage
    set (``tests/``/root files/``templates/``/``skills/``/``specs/`` are
    out of the set — prose may mention them, rows may not)."""
    tree, entries, _ = parse_map(map_matches)
    extra = sorted(key for key, _ in entries if key not in tree)
    assert not extra, (
        f"map contract §3 rule 2: {len(extra)} out-of-set row(s) — not members "
        f"of the pinned coverage set (layout contract §2): {extra}"
    )


def test_coverage_set_ship_cardinality():
    """Tree-side baseline fact: the pinned coverage set has cardinality 21 at
    ship time (data-model §1.4; research E4 — unchanged by the r010 F4 fix:
    ``store/`` and ``workflow/`` both contain ``__init__.py``). Independent of
    the map artifact — green during the RED phase by design."""
    tree = enumerate_coverage_set()
    assert len(tree) == SHIP_CARDINALITY, (
        f"coverage-set cardinality {len(tree)} != pinned {SHIP_CARDINALITY} "
        "(data-model §1.4 / research E4)"
    )


def test_responsibility_and_boundary_cells_non_empty(map_matches):
    """(b)/FR-003 structural floor (layout contract §5, failure class F-5):
    every row's Responsibility and Owns/Does-NOT-own cells are non-empty —
    the mechanical check verifies presence, not prose quality."""
    _, entries, (resp_i, bnd_i, _) = parse_map(map_matches)
    empty: list[str] = []
    for key, cells in entries:
        if not _cell(cells, resp_i):
            empty.append(f"{key} (Responsibility)")
        if not _cell(cells, bnd_i):
            empty.append(f"{key} (Owns/Does-NOT-own)")
    assert not empty, (
        f"FR-003 structural floor: {len(empty)} empty required cell(s) "
        f"(layout contract §5, F-5): {empty}"
    )


def test_no_workflow_to_store_dependency(map_matches):
    """(b)/FR-024 boundary (map contract §2 row 4; data-model §1.2): no
    ``workflow/`` row lists a ``store/`` dependency — the existing boundary
    ``workflow/`` never imports ``store/``."""
    _, entries, (_, _, dep_i) = parse_map(map_matches)
    violations: list[tuple[str, str]] = []
    for key, cells in entries:
        if not key.startswith(WORKFLOW_PREFIX):
            continue
        dep = _cell(cells, dep_i)
        if dep and _mentions_store(dep):
            violations.append((key, dep))
    assert not violations, (
        "FR-024 boundary violated: workflow/ row(s) listing a store/ "
        f"dependency ({len(violations)}): {violations!r}"
    )
