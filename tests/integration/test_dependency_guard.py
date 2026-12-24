"""Dependency guard integration tests (FR-001..FR-007, US1-US3).

Dual-backend. Covers: proposing a delete of a skill that another skill
depends on fails with ``DEPENDENCY_REQUIRED`` (no proposal is stored);
with ``force=True`` the delete proposal is created as usual and, for every
dependent, an update proposal is created whose content removes only the
target from that skill's ``depends_on``; dependencies are scope-local.
"""
from __future__ import annotations

import pytest

from mcp_skills.service import ServiceError, SkillsService
from mcp_skills.store.skill import split_markdown

from tests.helpers import build_skill_content, valid_skill_body


def _seed(service: SkillsService, scope: str, slug: str, **fm_overrides):
    content = build_skill_content(
        slug, f"description of {slug}", [], valid_skill_body(),
        scope=scope, **fm_overrides)
    p = service.propose(action="create", scope=scope, skill_id=slug,
                        content=content, reason=f"seed {slug}")
    assert p["ok"], p
    return service.apply(p["proposal_id"], session="seed")


def _current(service: SkillsService, scope: str, skill_id: str) -> str:
    return service._read_skill(scope, skill_id)


def test_delete_blocked_when_required_by_dependent(backend):
    """US1: delete of a depended-on skill raises DEPENDENCY_REQUIRED and
    stores no delete proposal."""
    _, service, _ = backend
    _seed(service, "global", "b")
    _seed(service, "global", "a", depends_on=["b"])

    with pytest.raises(ServiceError) as ei:
        service.propose(action="delete", scope="global", skill_id="b",
                        reason="del")
    assert ei.value.code == "DEPENDENCY_REQUIRED"
    assert "a" in ei.value.message
    # no delete proposal was stored
    proposals = service.list_proposals("global")
    assert not any(p["skill_id"] == "b" and p["action"] == "delete"
                   for p in proposals)


def test_delete_allowed_when_no_dependent(backend):
    """US1: without dependents, the delete flow is unchanged."""
    _, service, _ = backend
    _seed(service, "global", "b")
    d = service.propose(action="delete", scope="global", skill_id="b",
                        reason="del")
    assert d["ok"], d
    res = service.apply(d["proposal_id"], session="s")
    assert res["ok"], res
    assert service._read_skill("global", "b") is None


def test_force_delete_creates_dependent_updates(backend):
    """US2: force delete of b returns the delete proposal plus one update
    proposal per dependent, removing only b from the dependent."""
    _, service, _ = backend
    _seed(service, "global", "b")
    _seed(service, "global", "a", depends_on=["b"])

    res = service.propose(action="delete", scope="global", skill_id="b",
                          reason="del", force=True)
    assert res["ok"], res
    assert res["proposal_id"]
    dus = res.get("dependent_updates") or []
    assert len(dus) == 1, dus
    upd = dus[0]
    assert upd["skill_id"] == "a"
    assert upd["action"] == "update"
    assert upd["scope"] == "global"

    # apply the dependent update first: a loses the dependency on b
    applied = service.apply(upd["proposal_id"], session="s")
    assert applied["ok"], applied
    assert applied["version"] == 2
    parsed = split_markdown(_current(service, "global", "a"))
    assert "depends_on" not in parsed.frontmatter

    # then apply the delete of b
    dres = service.apply(res["proposal_id"], session="s")
    assert dres["ok"], dres
    assert service._read_skill("global", "b") is None


def test_force_delete_multiple_dependents_keeps_other_deps(backend):
    """US2: two dependents; the one with [b, c] keeps c."""
    _, service, _ = backend
    _seed(service, "global", "b")
    _seed(service, "global", "c")
    _seed(service, "global", "a", depends_on=["b", "c"])
    _seed(service, "global", "d", depends_on=["b"])

    res = service.propose(action="delete", scope="global", skill_id="b",
                          reason="del", force=True)
    assert res["ok"], res
    dus = res.get("dependent_updates") or []
    assert sorted(u["skill_id"] for u in dus) == ["a", "d"]

    by_id = {u["skill_id"]: u for u in dus}
    # a keeps c
    applied_a = service.apply(by_id["a"]["proposal_id"], session="s")
    assert applied_a["ok"], applied_a
    parsed_a = split_markdown(_current(service, "global", "a"))
    assert parsed_a.frontmatter.get("depends_on") == ["c"]
    # d loses the only dependency (key dropped)
    applied_d = service.apply(by_id["d"]["proposal_id"], session="s")
    assert applied_d["ok"], applied_d
    parsed_d = split_markdown(_current(service, "global", "d"))
    assert "depends_on" not in parsed_d.frontmatter

    # the update diff for a only removes b; c stays (YAML block style)
    diff_a = by_id["a"]["diff"]
    assert "- b" in diff_a
    assert " - c" in diff_a
    # the update diff for d removes the whole key
    diff_d = by_id["d"]["diff"]
    assert "- b" in diff_d

    # apply the delete of b
    dres = service.apply(res["proposal_id"], session="s")
    assert dres["ok"], dres


def test_dependencies_are_scope_local(backend):
    """FR-006: dependencies only count within the same scope.

    Rewritten under 003-boxer-hardening FR-003 (T014 / plan §SC-002 register):
    the 002-era dangling allowance this test relied on ("dangling but allowed")
    is intentionally reversed — propose-time existence validation now refuses
    unresolvable same-scope declarations. Scope-locality coverage is PRESERVED,
    not relaxed: the positive half seeds ``b`` in BOTH scopes so project-skill
    ``a`` depends on a resolvable project-local ``b``, and deleting GLOBAL
    ``b`` stays unblocked (the dependent scan is scope-local); the negative
    half asserts the cross-scope dangling create is now refused.
    """
    _, service, _ = backend
    # b exists in BOTH scopes: each scope's dependents resolve locally.
    _seed(service, "global", "b")
    _seed(service, "project", "b")
    # project skill a depends on the PROJECT-LOCAL b (resolvable ⇒ legal).
    _seed(service, "project", "a", depends_on=["b"])

    # deleting global b is not blocked by the project-scope skill — the
    # dependent scan for scope X sees only X's skills. Deleting GLOBAL b is
    # unblocked w.r.t. a (whose dependent edge lives in project and resolves
    # to PROJECT b, which remains). Both deletes propose cleanly.
    d = service.propose(action="delete", scope="global", skill_id="b",
                        reason="del global b")
    assert d["ok"], d
    # deleting a in project scope is not blocked either (no project dependent)
    d2 = service.propose(action="delete", scope="project", skill_id="a",
                         reason="del project a")
    assert d2["ok"], d2

    # Negative half (FR-003 / SC-002 register): a cross-scope DANGLING create —
    # the id exists only in global, declared from project — is now refused at
    # propose time with VALIDATION_ERROR naming the id. Nothing stored.
    before = len(service.backend.list_proposals())
    content = build_skill_content(
        "cross", "dangling across scopes", [], valid_skill_body(),
        scope="project", depends_on=["global-only-id"])
    with pytest.raises(ServiceError) as ei:
        service.propose(action="create", scope="project", skill_id="cross",
                        content=content, reason="cross-scope dangling")
    assert ei.value.code == "VALIDATION_ERROR"
    assert "global-only-id" in ei.value.message
    assert len(service.backend.list_proposals()) == before


def test_standard_update_can_remove_last_dependency(backend):
    """A user can also remove the dependency via a normal update proposal."""
    _, service, _ = backend
    _seed(service, "global", "b")
    _seed(service, "global", "a", depends_on=["b"])

    content = build_skill_content(
        "a", "description of a", [], valid_skill_body(), scope="global")
    up = service.propose(action="update", scope="global", skill_id="a",
                         content=content, reason="drop dep")
    assert up["ok"], up
    applied = service.apply(up["proposal_id"], session="s")
    assert applied["ok"], applied
    parsed = split_markdown(_current(service, "global", "a"))
    assert "depends_on" not in parsed.frontmatter


def test_force_without_dependents_returns_no_dependent_updates(backend):
    """US2: force with no dependents behaves like a normal delete."""
    _, service, _ = backend
    _seed(service, "global", "b")
    res = service.propose(action="delete", scope="global", skill_id="b",
                          reason="del", force=True)
    assert res["ok"], res
    assert "dependent_updates" not in res


def test_force_is_ignored_for_non_delete_actions(backend):
    """FR-007: force only affects delete."""
    _, service, _ = backend
    content = build_skill_content(
        "x", "d", [], valid_skill_body(), scope="global")
    p = service.propose(action="create", scope="global", skill_id="x",
                        content=content, reason="seed", force=True)
    assert p["ok"], p


def test_create_with_invalid_depends_on_rejected(backend):
    """FR-002: a create whose `depends_on` is not a list of valid slugs is
    rejected with VALIDATION_ERROR."""
    _, service, _ = backend
    content = build_skill_content(
        "x", "d", [], valid_skill_body(), scope="global", depends_on="b")
    with pytest.raises(ServiceError) as ei:
        service.propose(action="create", scope="global", skill_id="x",
                        content=content, reason="seed")
    assert ei.value.code == "VALIDATION_ERROR"


def test_restore_preserves_depends_on(backend):
    """A restored skill keeps its `depends_on` (local backend rebuilds the
    canonical from the archived frontmatter)."""
    _, service, _ = backend
    _seed(service, "global", "b")
    _seed(service, "global", "a", depends_on=["b"])

    d = service.propose(action="delete", scope="global", skill_id="a",
                        reason="del")
    assert d["ok"], d
    service.apply(d["proposal_id"], session="s")
    r = service.propose(action="restore", scope="global", skill_id="a",
                        reason="restore")
    assert r["ok"], r
    res = service.apply(r["proposal_id"], session="s")
    assert res["ok"], res
    parsed = split_markdown(_current(service, "global", "a"))
    assert parsed.frontmatter.get("depends_on") == ["b"]
