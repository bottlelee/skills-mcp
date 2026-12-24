"""T012 — D-08 rollback dependency-family wiring (OQ-007 resolution).

ACTION_ROLLBACK joins the C1/C2 dependency family with the exemption base =
entries present in the CURRENT stored base (§2 per-entry口径):

* propose-time structural parse defect on the archived version's ``depends_on``
  ⇒ ``VALIDATION_ERROR`` naming the structural defect; proposal NOT stored —
  code choice PINNED by error catalog §1.2 bullet 5 (non-discretionary);
* apply-time unresolvable id ⇒ ``DEPENDENCY_UNRESOLVED`` with repair-path
  guidance (update with repaired content, or recreate the target dep skill).

Side-effect regression (plan D-08 side-effect clause): today's uncaught
``extract_depends_on`` raise inside ``_propose_rollback`` must no longer escape
as INTERNAL_ERROR — the boundary reports the pinned family code instead.

Grounded in FR-023 absolutism ("by any path") + spec FR-004; research R12.
Dual-backend (NFR-004). Structural-defect seeds are out-of-band corruption
(frozen #11 reachability context) via tests/_dep_seed.store_raw_version.
"""
from __future__ import annotations

import pytest

from mcp_skills.service import ServiceError, SkillsService  # noqa: F401
from tests._dep_seed import (legacy_base_content, nonlist_deps_content,
                             store_raw_skill, store_raw_version)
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


# --- apply-time leg (C2 with current-stored-base-relative exemption) -------

def test_rollback_reingesting_dangling_edge_refused_at_apply(backend):
    """The archived version declares ``ghost`` which does not exist and is NOT
    in the current stored base ⇒ DEPENDENCY_UNRESOLVED naming it, zero writes.

    (The dangling archived edge itself is seeded out-of-band below; even a
    legitimate dangling archive must never re-ingest — absolutism "by any
    path".)"""
    config, service, kind = backend
    _seed(service, "global", "a")           # current version 1: no deps

    # Corrupt the archived v1 content so it declares a nonexistent dep edge.
    dangling_v1 = legacy_base_content("global", "a", ["ghost-dep"])
    store_raw_version(service, kind, "global", "a", 1, dangling_v1)

    before_count = _count_proposals(service)
    rb = service.propose(action="rollback", scope="global", skill_id="a",
                         reason="restore old body", target_version=1)
    # Structural parse is FINE here (``ghost-dep`` is a well-formed slug id):
    # the propose-side existence check compares against current stored base,
    # and dangling-vs-absent only bites at apply (the world may change).
    assert rb["ok"], rb

    with pytest.raises(ServiceError) as ei:
        service.apply(rb["proposal_id"], session="t")
    assert ei.value.code == "DEPENDENCY_UNRESOLVED"
    assert "ghost-dep" in ei.value.message
    # repair-path guidance present in the refusal (update-with-repaired or
    # recreate-target wording — machine-checkable substrings)
    msg = ei.value.message.lower()
    assert ("recreate" in msg) and (("update" in msg) or ("repair" in msg)), (
        f"apply refusal lacks repair-path guidance: {ei.value.message!r}")
    # zero writes: version stays as-is; no history churn beyond the proposal.
    assert service.backend.get_version("global", "a", 1) is not None
    assert _count_proposals(service) == before_count + 1   # only the rollback


def test_rollback_dependency_present_in_current_base_exempt(backend):
    """§2 exemption on the rollback path: an entry present in the CURRENT
    stored base (and resolving to a live skill) is not re-validated as new —
    the rollback applies cleanly."""
    config, service, kind = backend
    _seed(service, "global", "b")
    # v1 declares dep on b …
    content_v1 = build_skill_content(
        "a", "d v1", [], valid_skill_body(), scope="global",
        depends_on=["b"])
    p1 = service.propose(action="create", scope="global", skill_id="a",
                         content=content_v1, reason="v1")
    assert p1["ok"] and service.apply(p1["proposal_id"], session="s")["ok"]
    # … v2 also declares b (same resolvable edge) with changed body.
    content_v2 = build_skill_content(
        "a", "d v2 changed text", [], valid_skill_body(), scope="global",
        depends_on=["b"])
    p2 = service.propose(action="update", scope="global", skill_id="a",
                         content=content_v2, reason="v2")
    assert p2["ok"] and service.apply(p2["proposal_id"], session="s")["ok"]

    rb = service.propose(action="rollback", scope="global", skill_id="a",
                         reason="undo v2", target_version=1)
    assert rb["ok"], rb
    res = service.apply(rb["proposal_id"], session="t")
    assert res["ok"], res


# --- propose-time structural defect leg (catalog §1.2 bullet 5 pin) --------

@pytest.fixture(params=["nonlist-value", "bad-entry-type", "invalid-slug-entry"],
                ids=["nonlist", "nonstr-entry", "bad-slug"])
def structural_defect(request):
    """Exactly the ``parse_depends_on_value`` raise conditions (skill.py
    L144–167) rendered inside an archived version's frontmatter."""
    return request.param


def test_rollback_propose_structural_defect_validated_error(backend,
                                                             structural_defect):
    """Structural parse defect at propose ⇒ VALIDATION_ERROR naming the
    structural defect; proposal NOT stored; NEVER INTERNAL_ERROR (the old
    uncaught-raise escape hatch is gone)."""
    config, service, kind = backend
    _seed(service, "global", "a")

    # Exactly the ``parse_depends_on_value`` raise conditions; each fixture's
    # expected message token mirrors its documented human-readable raise text.
    if structural_defect == "nonlist-value":
        broken_fm = ("---\nname: a\ndescription: broken\n"
                     "depends_on: not-a-list\n---\n\n") + valid_skill_body() + "\n"
        expected_token = "must be a list"
    elif structural_defect == "nonstr-entry":
        broken_fm = ("---\nname: a\ndescription: broken\n"
                     "depends_on:\n- 123\n---\n\n") + valid_skill_body() + "\n"
        expected_token = "must be strings"
    else:  # invalid-slug-entry — the raise names the offending entry verbatim
        broken_fm = ("---\nname: a\ndescription: broken\n"
                     "depends_on:\n- 'Not A Slug'\n---\n\n") + valid_skill_body() + "\n"
        expected_token = "not a valid skill id"

    store_raw_version(service, kind, "global", "a", 1, broken_fm)

    before_count = _count_proposals(service)
    with pytest.raises(ServiceError) as ei:
        service.propose(action="rollback", scope="global", skill_id="a",
                        reason="roll onto corrupted v1", target_version=1)
    assert ei.value.code == "VALIDATION_ERROR", (
        f"structural defect escaped as {ei.value.code!r} — must be the pinned "
        f"propose-time family, never INTERNAL_ERROR")
    # The refusal NAMES THE STRUCTURAL DEFECT: descriptive wording that tells
    # the operator what broke (the raise-condition text itself).
    assert expected_token in ei.value.message, (
        f"refusal must name the structural defect ({expected_token!r}): "
        f"{ei.value.message!r}")
    assert _count_proposals(service) == before_count, (
        "structurally defective rollback stored a proposal record")


def test_rollback_structural_defect_never_internal_error(backend):
    """Explicit anti-regression for the D-08 side-effect clause: whatever the
    corruption shape, no path on this flow yields INTERNAL_ERROR."""
    config, service, kind = backend
    _seed(service, "global", "a")
    broken_fm = ("---\nname: a\n---\ndepends_on: {mapping: not-list}\n---\n"
                 "\n") + valid_skill_body() + "\n"
    store_raw_version(service, kind, "global", "a", 1, broken_fm)

    try:
        service.propose(action="rollback", scope="global", skill_id="a",
                        reason="probe", target_version=1)
    except ServiceError as ei:
        assert ei.code == "VALIDATION_ERROR", (
            f"got {ei.code!r}; INTERNAL_ERROR escape is forbidden here")