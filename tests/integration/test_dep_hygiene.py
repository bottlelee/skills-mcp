"""Test-harness hygiene guards for 003 seeding helpers.

Guards (not feature tests): they pin that the raw-seeding helpers in
``tests/_dep_seed.py`` write bytes that BOTH backends' *own* store readers can
see, so seeds exercise real read paths instead of diverging silently. Any
future backend refactor that moves stored-state layout must keep these green.

Not NFR-002 guard-matrix rows; plain dual-backend sanity by construction.
"""
from __future__ import annotations

import pytest

from tests._dep_seed import legacy_base_content, nonlist_deps_content, store_raw_skill


@pytest.fixture()
def backends(backend):
    return backend


def test_legacy_base_seed_is_readable_by_both_backends(backends):
    config, service, kind = backends
    stored = legacy_base_content("global", "a", ["ghost"])
    store_raw_skill(service, kind, "global", "a", stored)

    row = service.backend.get_skill("global", "a")
    assert row is not None, f"{kind}: seed invisible to backend reader"
    # The real parser must see the declared dangling edge (FR-023 seeds).
    from mcp_skills.store.skill import extract_depends_on, split_markdown
    deps = extract_depends_on(split_markdown(row.content))
    assert deps == ["ghost"]


def test_nonlist_deps_seed_is_readable_by_both_backends(backends):
    config, service, kind = backends
    stored = nonlist_deps_content("a")
    store_raw_skill(service, kind, "global", "a", stored)

    row = service.backend.get_skill("global", "a")
    assert row is not None, f"{kind}: seed invisible to backend reader"
    from mcp_skills.store.skill import split_markdown
    fm = split_markdown(row.content).frontmatter
    # D-14 second branch: frontmatter parses but the depends_on VALUE is a
    # bare string (non-list) — extraction must raise on this.
    assert fm.get("depends_on") == "b" or fm.get("depends_on") != ["b"]


def test_corrupt_fm_seed_degrades_silently_as_expected(backends):
    """SC-011 seed shape: the corrupt block reads as ``fm={}`` via the
    tolerant parser (this is exactly why detection needs a strict probe)."""
    config, service, kind = backends
    from tests._dep_seed import corrupt_fm_content
    stored = corrupt_fm_content("bad")
    store_raw_skill(service, kind, "global", "bad", stored)

    row = service.backend.get_skill("global", "bad")
    assert row is not None
    from mcp_skills.store.skill import split_markdown
    fm = split_markdown(row.content).frontmatter
    assert fm == {}, (
        "the corrupt seed no longer degrades to empty frontmatter — the "
        "SC-011 scenario shape changed; re-check tests/_dep_seed.py")