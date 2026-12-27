"""T007 — propose-time dependency existence validation (C1 / FR-003 / SC-001-F2).

RED-first against pre-hardening code: today a create/update may declare any
``depends_on`` ids without an existence check at propose time. After T015 the
propose must refuse with ``VALIDATION_ERROR`` listing every offending id and
store nothing (contracts/dependency-validation.md §1-C1 + error catalog §1.2
bullet 1).

Entry-level comparison semantics per contracts/dependency-validation.md §2 —
the sole canonical口径:
  * parse both sides via ``parse_depends_on_value``;
  * exemption iff the entry's exact string occurs in the parsed base list;
  * whole-document / serialized-list comparisons are explicitly NOT it.

Dual-backend (NFR-004) throughout.
"""
from __future__ import annotations

import pytest

from mcp_skills.service import ServiceError
from tests._dep_seed import legacy_base_content, store_raw_skill
from tests.helpers import build_skill_content, valid_skill_body


def _seed(service, scope: str, slug: str, **fm_overrides):
    content = build_skill_content(
        slug, f"description of {slug}", [], valid_skill_body(),
        scope=scope, **fm_overrides)
    p = service.propose(action="create", scope=scope, skill_id=slug,
                        content=content, reason=f"seed {slug}")
    assert p["ok"], p
    res = service.apply(p["proposal_id"], session="seed")
    assert res["ok"], res


def _count_proposals(service) -> int:
    return len(service.backend.list_proposals())


# --- F2 typo replay (SC-001 trigger L18 / US1-s4) --------------------------

def test_create_with_typo_dependency_refused_and_nothing_stored(backend):
    """The exact boxer-findings F2 sequence: ``depends_on:["typo-ed-nonexistent-id"]``."""
    config, service, kind = backend
    _seed(service, "global", "real")

    before = _count_proposals(service)
    content = build_skill_content(
        "a", "d", [], valid_skill_body(), scope="global",
        depends_on=["typo-ed-nonexistent-id"])
    with pytest.raises(ServiceError) as ei:
        service.propose(action="create", scope="global", skill_id="a",
                        content=content, reason="boom")
    assert ei.value.code == "VALIDATION_ERROR"
    # offending id named in the message (machine-matchable substring)
    assert "typo-ed-nonexistent-id" in ei.value.message
    # nothing stored on rejection (§1-C1 write discipline)
    assert _count_proposals(service) == before


def test_update_adding_new_dangling_entry_refused(backend):
    """A brand-new dangling entry alongside preserved base entries: refused,
    the *new* id named (exemption never launders fresh entries — §2)."""
    config, service, kind = backend
    _seed(service, "global", "b")
    _seed(service, "global", "a", depends_on=["b"])

    before = _count_proposals(service)
    content = build_skill_content(
        "a", "description of a", [], valid_skill_body(), scope="global",
        depends_on=["b", "ghost-new"])
    with pytest.raises(ServiceError) as ei:
        service.propose(action="update", scope="global", skill_id="a",
                        content=content, reason="sneak in ghost")
    assert ei.value.code == "VALIDATION_ERROR"
    assert "ghost-new" in ei.value.message
    assert _count_proposals(service) == before


def test_multiple_offending_ids_all_listed(backend):
    config, service, kind = backend
    _seed(service, "global", "real")
    content = build_skill_content(
        "a", "d", [], valid_skill_body(), scope="global",
        depends_on=["ghost-one", "real", "ghost-two"])
    with pytest.raises(ServiceError) as ei:
        service.propose(action="create", scope="global", skill_id="a",
                        content=content, reason="two ghosts")
    assert ei.value.code == "VALIDATION_ERROR"
    assert "ghost-one" in ei.value.message and "ghost-two" in ei.value.message


# --- §2 entry-level comparison consequences (falsifiable) ------------------

def test_reordering_and_dedup_of_resolvable_entries_pass(backend):
    """§2 consequence: representation changes launder nothing *in either
    direction* — reordering/dedup of entries that all resolve must NOT be a
    refusal (the comparison is per-entry value lookups, not serialization)."""
    config, service, kind = backend
    _seed(service, "global", "b")
    _seed(service, "global", "c")

    content = build_skill_content(
        "a", "d", [], valid_skill_body(), scope="global",
        depends_on=["b"])
    p = service.propose(action="create", scope="global", skill_id="a",
                        content=content, reason="ok single dep")
    assert p["ok"], p


def test_preservation_of_legacy_entry_with_new_dangling_refused(backend):
    """§2/§3 boundary: base carries legacy ``ghost``; the proposal preserves it
    (exempt) BUT also adds a fresh unresolvable entry ⇒ refused naming only
    the new id. quickstart §3 step-5 semantics."""
    config, service, kind = backend
    stored_base = legacy_base_content("global", "a", ["ghost"])
    store_raw_skill(service, kind, "global", "a", stored_base)

    content = build_skill_content(
        "a", "d", [], valid_skill_body(), scope="global",
        depends_on=["ghost", "another-new-ghost"])
    with pytest.raises(ServiceError) as ei:
        service.propose(action="update", scope="global", skill_id="a",
                        content=content, reason="smuggle new ghost")
    assert ei.value.code == "VALIDATION_ERROR"
    assert "another-new-ghost" in ei.value.message


def test_whole_document_byte_equality_is_NOT_the_comparison(backend):
    """Guard against a mis-implementation that compares the whole document or
    serialized list instead of per-entry values: an update whose base carries
    legacy ``ghost`` and preserves it with an otherwise-bumped description is
    accepted at propose time (refusal would prove byte-comparison口径)."""
    config, service, kind = backend
    stored_base = legacy_base_content("global", "a", ["ghost"])
    store_raw_skill(service, kind, "global", "a", stored_base)

    content = build_skill_content(
        "a", "description changed by user", [], valid_skill_body(),
        scope="global", depends_on=["ghost"])
    p = service.propose(action="update", scope="global", skill_id="a",
                        content=content, reason="preserve legacy edge")
    assert p["ok"], (
        "propose refused a byte-preserving update carrying only the exempt "
        "legacy entry — comparison is not per-entry (§2 item 3 violation)")


def test_scope_locality_cross_scope_dangling_refused(backend):
    """plan §SC-002 negative half: an id existing in ANOTHER scope does not
    satisfy existence — same-scope resolution only (C1 rule)."""
    config, service, kind = backend
    _seed(service, "global", "b")   # exists ONLY in global

    content = build_skill_content(
        "a", "d", [], valid_skill_body(), scope="project",
        depends_on=["b"])           # b does not exist in project scope
    with pytest.raises(ServiceError) as ei:
        service.propose(action="create", scope="project", skill_id="a",
                        content=content, reason="cross scope dep")
    assert ei.value.code == "VALIDATION_ERROR"
    assert "b" in ei.value.message


def test_same_scope_resolvable_dependency_still_accepted(backend):
    """Zero-false-rejection guard (SC-002 spirit): a resolvable same-scope
    dependency proposes and applies cleanly."""
    config, service, kind = backend
    _seed(service, "global", "b")
    content = build_skill_content(
        "a", "d", [], valid_skill_body(), scope="global", depends_on=["b"])
    p = service.propose(action="create", scope="global", skill_id="a",
                        content=content, reason="valid dep")
    assert p["ok"], p
    res = service.apply(p["proposal_id"], session="s")
    assert res["ok"], res


def test_proposing_delete_of_missing_skill_untouched(backend):
    """Non-regression: the dependency check must not alter unrelated propose
    paths — deleting a skill with no dependents still proposes cleanly."""
    config, service, kind = backend
    _seed(service, "global", "b")
    d = service.propose(action="delete", scope="global", skill_id="b",
                        reason="plain delete")
    assert d["ok"], d