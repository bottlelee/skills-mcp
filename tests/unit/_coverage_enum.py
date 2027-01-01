"""Shared coverage-set enumeration — the ONE implementation of
layout-consistency-contract.md §2 (``specs/005-architecture-context/contracts/
layout-consistency-contract.md`` §2 "Coverage set + canonical key").

Provenance
----------
Extracted in r050 (finding source: r046 F3) because
``tests/unit/test_architecture_map.py`` and
``tests/unit/test_layout_consistency.py`` each carried their own copy of the
§2 enumeration algorithm, and their exclusion rules had drifted apart — the
map-side copy pruned only ``__pycache__/``, the layout-side copy also pruned
dot-directories. Today both copies yield the identical set (the orchestrator
cross-verified with a third independent implementation), but a hidden directory
under ``src/`` would fork them: same tree, two checks, two coverage sets. This
module is now the single implementation both consume; the exclusion rule
follows the contract, whose wording is the common truth of both prior
behaviors.

Algorithm (contract §2, implemented exactly):

* include: every ``*.py`` at any depth under ``src/mcp_skills/`` EXCEPT
  basename ``__init__.py`` → canonical key = the repo-relative path as
  spelled, NO trailing slash;
* include: every directory at any depth THAT CONTAINS ``__init__.py`` →
  canonical key = the directory path + exactly ONE trailing ``/``; a directory
  WITHOUT ``__init__.py`` is NOT a package and yields NO entry; the root
  ``src/mcp_skills/`` itself is the enumeration anchor, not an entry;
* exclude: ``__pycache__/``, ``*.pyc``, fixtures/caches of any kind —
  dot-directories are excluded as fixtures/caches of any kind (the layout-side
  reading of the clause, adopted here as the single implementation; it cannot
  change today's output, since ``src/`` carries no hidden directories);
* no recursion outside the root.

Underscore-prefixed module name: pytest does not collect it (no ``test_``
prefix), so the shared code cannot itself become a test case.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

# Repo root (container: /app; host: worktree root). Same convention as the
# consuming test modules (test_architecture_map.py, test_layout_consistency.py).
REPO = Path(__file__).resolve().parents[2]

# Enumeration anchor (contract §2), bare form — the root itself is the
# anchor, never an entry.
SRC_ROOT_REL = "src/mcp_skills"


def prune_excluded(dirnames: list[str]) -> None:
    """In-place prune of excluded directories (contract §2 exclusion clause:
    ``__pycache__/``, ``*.pyc``, fixtures/caches of any kind).

    Dot-directories count as fixtures/caches of any kind (the layout-side
    reading of the clause, adopted as the single implementation — see module
    docstring, r046 F3). ``*.pyc`` never matches the ``*.py`` entry filter
    anyway. Sorted for deterministic walk order.
    """
    dirnames[:] = sorted(
        d for d in dirnames if d != "__pycache__" and not d.startswith(".")
    )


def enumerate_coverage_set() -> set[str]:
    """The pinned coverage set, canonical keys (contract §2; data-model §1.4).

    Fail-closed (names the reason) if the anchor is missing — never skips
    (contract §1/§6).
    """
    root = REPO / SRC_ROOT_REL
    if not root.is_dir():
        pytest.fail(
            f"coverage-set anchor missing: {SRC_ROOT_REL}/ is not a directory "
            f"under {REPO} — the layout check cannot run (fail closed)"
        )
    keys: set[str] = set()
    for dirpath, dirnames, filenames in os.walk(root):
        prune_excluded(dirnames)
        cur = Path(dirpath)
        rel = cur.relative_to(REPO).as_posix()
        # Package entry: directory containing __init__.py (root anchor excluded).
        if rel != SRC_ROOT_REL and (cur / "__init__.py").is_file():
            keys.add(rel + "/")
        for name in sorted(filenames):
            if name.endswith(".py") and name != "__init__.py":
                keys.add((cur / name).relative_to(REPO).as_posix())
    return keys
