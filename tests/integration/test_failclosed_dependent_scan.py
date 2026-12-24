"""T009 — SC-011 fail-closed unparseable-dependent closure, BOTH recomputation paths.

FR-001/FR-002 identical-semantics binding clause: a delete whose scope contains
a stored skill whose content fails the strict parse probe (or whose ``depends_on``
extraction raises) must FAIL CLOSED naming that candidate — never silently skip
it as "no dependencies" (contracts/dependency-validation.md §4; today's
``_dependents_of`` does exactly the forbidden silent-skip, service.py catch-
continue at HEAD).

Detection may not rely on exceptions alone: ``split_markdown`` degrades corrupt
YAML / non-mapping frontmatter to ``fm={}`` silently (skill.py L96–103), so a
fully unparseable skill reads as "no dependencies" without raising.

Path A = ordinary (unforced) dependent scan at propose and apply.
Path B = forced-delete companion-coverage computation.

RED-first against pre-hardening code; designated mutation target for removal
probe (f) in T058 (reintroducing the silent-skip must turn BOTH paths red).

Dual-backend — both backends refuse and name the unparseable candidate.
"""
from __future__ import annotations

import pytest

from mcp_skills.service import ServiceError
from tests._dep_seed import (corrupt_fm_content, nonlist_deps_content,
                             store_raw_skill)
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


@pytest.fixture(params=["corrupt-frontmatter", "nonlist-depends-on"],
                ids=["corrupt-fm", "nonlist-deps"])
def unparseable_seed(request):
    """The two D-14 detection branches: a frontmatter block that fails strict
    YAML parsing (degrades to fm={} silently), and one whose ``depends_on``
    VALUE is structurally broken (extraction raises)."""
    return request.param


# --- Path A: ordinary dependent scan ---------------------------------------

def test_ordinary_delete_refused_when_unparseable_candidate_present(
        backend, unparseable_seed):
    """SC-011 path A: the delete of ``b`` fails closed naming the unparseable
    candidate even though its declarations cannot be read."""
    config, service, kind = backend
    _seed(service, "global", "b")
    if unparseable_seed == "corrupt-frontmatter":
        bad = corrupt_fm_content("badskill")     # declares depends_on:[b] raw
    else:
        bad = nonlist_deps_content("badskill")   # depends_on: b (non-list)
    store_raw_skill(service, kind, "global", "badskill", bad)

    before = _count_proposals(service)
    with pytest.raises(ServiceError) as ei:
        service.propose(action="delete", scope="global", skill_id="b",
                        reason="del b")
    assert ei.value.code == "DEPENDENCY_REQUIRED"
    # the unparseable candidate is NAMED (fail-closed, actionable error §4)
    assert "badskill" in ei.value.message, (
        f"refusal did not name the unparseable candidate: {ei.value.message!r}")
    assert _count_proposals(service) == before, (
        "refused propose stored proposal records")


def test_ordinary_apply_refused_when_dependent_appears_unparseable(backend):
    """Apply-side recomputation inside the boundary must apply the identical
    fail-closed rule (a dependent that went unparseable after propose-time)."""
    config, service, kind = backend
    _seed(service, "global", "b")

    # A delete of b proposes without incident (clean scan today) …
    p = service.propose(action="delete", scope="global", skill_id="b",
                        reason="del b (clean scan)")
    assert p["ok"], p

    # … then another in-scope skill becomes unparseable out-of-band, still
    # declaring a dependency edge on b through raw text.
    bad = corrupt_fm_content("mid-bad")
    store_raw_skill(service, kind, "global", "mid-bad", bad)

    before_count = _count_proposals(service)
    with pytest.raises(ServiceError) as ei:
        service.apply(p["proposal_id"], session="t")
    assert ei.value.code == "DEPENDENCY_REQUIRED"
    assert "mid-bad" in ei.value.message
    # zero writes: b remains active, nothing archived behind the refusal.
    assert service.backend.get_skill("global", "b") is not None
    assert _count_proposals(service) == before_count


# --- Path B: forced-delete companion-coverage computation -------------------

def test_forced_delete_fails_closed_on_unparseable_candidate(backend,
                                                           unparseable_seed):
    """SC-011 path B: even ``force=True`` refuses while the dependent set may
    be undercounted — identical semantics to the ordinary scan (FR-002 binding
    clause; C4 shares §4's fail-closed rule)."""
    config, service, kind = backend
    _seed(service, "global", "b")
    if unparseable_seed == "corrupt-frontmatter":
        bad = corrupt_fm_content("badskill")
    else:
        bad = nonlist_deps_content("badskill")
    store_raw_skill(service, kind, "global", "badskill", bad)

    before = _count_proposals(service)
    with pytest.raises(ServiceError) as ei:
        service.propose(action="delete", scope="global", skill_id="b",
                        reason="force del b", force=True)
    assert ei.value.code == "DEPENDENCY_REQUIRED"
    assert "badskill" in ei.value.message, (
        f"forced path did not name the unparseable candidate: {ei.value.message!r}")
    # no half-created proposal set either (§1-C3/C4 zero-write)
    assert _count_proposals(service) == before


def test_forced_delete_refused_at_apply_when_candidate_unparseable(backend):
    """Apply-side forced path with a post-propose unparseable arrival: the
    companion-coverage computation fails closed inside the boundary."""
    config, service, kind = backend
    _seed(service, "global", "b")

    # Clean dependent set at propose time ⇒ force delete proposes fine.
    _seed(service, "global", "a", depends_on=["b"])
    p = service.propose(action="delete", scope="global", skill_id="b",
                        reason="force del b", force=True)
    assert p["ok"], p

    # Out-of-band corruption lands mid-window.
    bad = corrupt_fm_content("late-bad")
    store_raw_skill(service, kind, "global", "late-bad", bad)

    with pytest.raises(ServiceError) as ei:
        service.apply(p["proposal_id"], session="t")
    assert ei.value.code == "DEPENDENCY_REQUIRED"
    assert "late-bad" in ei.value.message
    # zero writes on the refusal — b survives.
    assert service.backend.get_skill("global", "b") is not None


# --- Non-regression: fully-parsed clean scopes still delete normally --------

def test_clean_scope_delete_unaffected(backend):
    """Guard against over-blocking (SC-002 spirit): with no unparseable
    candidates and no dependents the ordinary delete path is unchanged."""
    config, service, kind = backend
    _seed(service, "global", "b")
    d = service.propose(action="delete", scope="global", skill_id="b",
                        reason="del b clean")
    assert d["ok"], d
    res = service.apply(d["proposal_id"], session="s")
    assert res["ok"], res
    assert service.backend.get_skill("global", "b") is None