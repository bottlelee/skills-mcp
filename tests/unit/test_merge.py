"""Unit tests for ``store/merge.py`` (T017).

``compute_merge_candidates`` classifies an existing skill against a proposed one
as ``duplicate`` / ``subcase`` / ``related`` at the pinned threshold constants
(``REL_DUP_MIN`` / ``REL_SUBCASE_NAME_MIN`` / ``REL_RELATED_MIN``).
"""
from __future__ import annotations

from mcp_skills.store.merge import (
    MAX_CANDIDATES, compute_merge_candidates,
    REL_DUP_MIN, REL_RELATED_MIN, REL_SUBCASE_NAME_MIN,
)
from mcp_skills.store.skill import ParsedSkill
from tests.helpers import valid_skill_body

_BODY = valid_skill_body()


def _existing(scope, name, description, tags, body=_BODY):
    return {"scope": scope, "name": name, "description": description,
            "tags": list(tags), "body": body}


def _proposed(name, description, tags, body=_BODY):
    return ParsedSkill(frontmatter={"name": name, "description": description,
                                    "tags": list(tags)}, body=body)


def test_identical_is_duplicate():
    """Near-identical tags + description + sections (different name — the exact
    name case is caught by slug/PROPOSAL_STALE) → duplicate."""
    proposed = _proposed("code-review-tool", "Code review and bug finding",
                         ["review", "security", "code"])
    existing = [_existing("global", "code-review", "Code review and bug finding",
                          ["review", "security", "code"])]
    cands = compute_merge_candidates(proposed, existing)
    assert cands and cands[0].relation == "duplicate"
    assert cands[0].name == "code-review"
    # evidence carries the weighted breakdown
    assert "tags" in cands[0].evidence and "name" in cands[0].evidence
    assert "改 update" in cands[0].suggestion


def test_name_containment_is_subcase():
    """A narrower name that contains the existing name as a prefix + decent
    overlap (score < duplicate threshold) → subcase."""
    proposed = _proposed("code-review-security", "Security-focused code review",
                         ["review", "security"])
    existing = [_existing("global", "code-review", "Code review and bug finding",
                          ["review", "security", "code"])]
    cands = compute_merge_candidates(proposed, existing)
    assert cands and cands[0].relation == "subcase"
    assert "細分支" in cands[0].suggestion


def test_partial_overlap_is_related():
    """Moderate overlap (shared tags + similar name) but below subcase → related."""
    proposed = _proposed("log-rotation", "Rotate and manage log files",
                         ["logging", "ops", "monitoring"])
    existing = [_existing("global", "log-analysis", "Analyze and inspect log files",
                          ["logging", "ops", "security"])]
    cands = compute_merge_candidates(proposed, existing)
    assert cands and cands[0].relation == "related"
    assert "邊界" in cands[0].suggestion


def test_no_overlap_returns_empty():
    """Completely unrelated skill → no candidate."""
    proposed = _proposed("invoice-pdf", "Generate invoice PDFs",
                         ["finance", "pdf"])
    existing = [_existing("global", "code-review", "Code review and bug finding",
                          ["review", "security", "code"])]
    assert compute_merge_candidates(proposed, existing) == []


def test_skipped_when_names_identical():
    """A proposed skill sharing the exact name is skipped (create would fail
    PROPOSAL_STALE), so it never surfaces as its own candidate."""
    proposed = _proposed("dupe", "brand new distinct description", ["x"])
    existing = [_existing("global", "dupe", "the existing one", ["y"])]
    assert compute_merge_candidates(proposed, existing) == []


def test_capped_at_max_candidates():
    """Results are capped at MAX_CANDIDATES and ranked by score desc."""
    proposed = _proposed("shared", "overlapping", ["alpha", "beta", "gamma"])
    existing = []
    for i in range(MAX_CANDIDATES + 5):
        existing.append(_existing("global", f"name-{i}", "overlapping",
                                  ["alpha", "beta", "gamma"]))
    cands = compute_merge_candidates(proposed, existing)
    assert len(cands) == MAX_CANDIDATES
    # every retained candidate carries weighted evidence (ranked, non-empty)
    assert all(c.evidence for c in cands)


def test_relation_threshold_constants_are_pinned():
    """The thresholds are module constants tests can pin against."""
    assert REL_DUP_MIN == 0.75
    assert REL_SUBCASE_NAME_MIN == 0.6
    assert REL_RELATED_MIN == 0.40
