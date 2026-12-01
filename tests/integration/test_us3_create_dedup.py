"""US3 integration tests (T026–T028): create a new skill with dedup / merge guidance.

Dual-backend. Covers: create-with-no-overlap succeeds and is discoverable (T026);
a duplicate/subcase surfaces merge guidance advising update-the-existing (FR-008,
T027); an existing slug is `PROPOSAL_STALE` and an invalid slug is `INVALID_SLUG`
(`data-model.md` `Skill.skill_id`, T028).
"""
from __future__ import annotations

import pytest

from mcp_skills.service import ServiceError

from tests.helpers import build_skill_content, valid_skill_body


def _seed(service, scope, slug, description, tags, body=None):
    content = build_skill_content(slug, description, tags, body, scope=scope)
    p = service.propose(action="create", scope=scope, skill_id=slug, content=content, reason="seed")
    assert p["ok"], p
    return service.apply(p["proposal_id"], session="seed")


def test_create_with_no_overlap_succeeds_and_is_discoverable(backend):
    """T026: creating with no similar existing skill succeeds; it appears in the
    index and in search."""
    _, service, _ = backend
    content = build_skill_content("brand-new", "A unique capability here", ["novelty"],
                                  valid_skill_body(), scope="global")
    p = service.propose(action="create", scope="global", skill_id="brand-new",
                        content=content, reason="new")
    assert p["ok"], p
    assert p["merge_candidates"] == []  # no overlap

    applied = service.apply(p["proposal_id"], session="s")
    assert applied["ok"] is True and applied["version"] == 1

    idx = service.index_markdown()
    assert "brand-new" in idx

    assert any(r["name"] == "brand-new"
               for r in service.search_skills(query="novelty"))


def test_create_duplicate_surfaces_merge_guidance(backend):
    """T027: creating when a duplicate already exists surfaces merge guidance
    (warnings + merge_candidates) advising update-the-existing (FR-008)."""
    _, service, _ = backend
    _seed(service, "global", "code-review", "Code review and bug finding",
          ["review", "security", "code"])

    content = build_skill_content("code-review-tool", "Code review and bug finding",
                                  ["review", "security", "code"], valid_skill_body(),
                                  scope="global")
    p = service.propose(action="create", scope="global", skill_id="code-review-tool",
                        content=content, reason="similar")
    assert p["ok"], p

    dup = next((c for c in p["merge_candidates"] if c["relation"] == "duplicate"), None)
    assert dup is not None
    assert dup["name"] == "code-review"
    # guidance surfaces both as a warning and in the candidate suggestion
    assert any("update" in w.lower() for w in p["warnings"])
    assert "update" in dup["suggestion"]


def test_create_existing_slug_is_stale(backend):
    """T028a: creating a slug that already exists in scope fails PROPOSAL_STALE."""
    _, service, _ = backend
    _seed(service, "global", "svc", "A service skill", ["ops"])
    content = build_skill_content("svc", "A service skill", ["ops"], valid_skill_body(),
                                  scope="global")
    with pytest.raises(ServiceError) as ei:
        service.propose(action="create", scope="global", skill_id="svc",
                        content=content, reason="dup")
    assert ei.value.code == "PROPOSAL_STALE"


@pytest.mark.parametrize("bad_slug", ["Bad-Slug", "bad slug", "-lead", "trailing-", "under_score"])
def test_create_invalid_slug_rejected(backend, bad_slug):
    """T028b: an invalid slug fails INVALID_SLUG."""
    _, service, _ = backend
    content = build_skill_content("x", "a description", ["t"], valid_skill_body(), scope="global")
    with pytest.raises(ServiceError) as ei:
        service.propose(action="create", scope="global", skill_id=bad_slug,
                        content=content, reason="bad")
    assert ei.value.code == "INVALID_SLUG"
