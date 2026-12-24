"""T010 — persisted force consent + companion coverage (C3/C4 / FR-002).

US1-s1 F1 window replay: pending delete of ``b`` proposed while nothing depends
on it → a new dependent appears mid-window → apply must recompute INSIDE the
boundary and refuse with ``DEPENDENCY_REQUIRED`` naming the late dependent;
``b`` remains active. Today's code applies blindly — RED-first (T017).

US1-s2 marker discipline: absence of the persisted ``forced`` marker means
not-forced REGARDLESS of reason text (Edge "Force consent persistence" L148);
textual insistence in chat/reason never substitutes. The markers
(``forced`` / ``companion_proposal_ids``, data-model §1 rows) survive store
round-trips — asserted here via the persisted proposal record on both backends.

US1-s3: forced-delete happy path = 002 behavior preserved; mid-flight discard
variant: a companion no longer live-pending (recorded status exactly
``pending``, lifecycle §1) ⇒ refuse naming each uncovered dependent, nothing
deleted.

Dual-backend (NFR-004). A9 names binding verbatim: ``forced``,
``companion_proposal_ids``.
"""
from __future__ import annotations

import pytest

from mcp_skills.service import ServiceError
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


# --- US1-s1: the F1 mid-window attack replay -------------------------------

def test_mid_window_dependent_blocks_pending_delete(backend):
    config, service, kind = backend
    _seed(service, "global", "b")

    # Nothing depends on b ⇒ ordinary delete proposal stores fine.
    d = service.propose(action="delete", scope="global", skill_id="b",
                        reason="del b while unused")
    assert d["ok"], d

    # Mid-window: c-skill appears declaring a dependency on b (F2's typo is
    # gone; this edge RESOLVES — that is the point of F1).
    _seed(service, "global", "c-skill", depends_on=["b"])

    with pytest.raises(ServiceError) as ei:
        service.apply(d["proposal_id"], session="t")
    assert ei.value.code == "DEPENDENCY_REQUIRED"
    # late dependent named in the refusal (machine-matchable)
    assert "c-skill" in ei.value.message
    # b remains active — zero destructive writes on refusal
    assert service.backend.get_skill("global", "b") is not None


def test_reason_text_never_substitutes_for_marker(backend):
    """Edge L148: a plain (unforced) delete whose reason screams insistence is
    still not-forced at apply time — marker absence ⇒ DEPENDENCY_REQUIRED."""
    config, service, kind = backend
    _seed(service, "global", "b")
    d = service.propose(action="delete", scope="global", skill_id="b",
                        reason="I the user insist delete b now regardless")
    assert d["ok"], d

    _seed(service, "global", "a", depends_on=["b"])

    with pytest.raises(ServiceError) as ei:
        service.apply(d["proposal_id"], session="t")
    assert ei.value.code == "DEPENDENCY_REQUIRED"
    # no forced marker was recorded on the unforced propose
    rec = service.get_proposal(d["proposal_id"])
    assert not rec.get("forced"), (
        f"unforced delete stored a forced marker: {rec!r}")


def test_forced_marker_persists_on_proposal_record(backend):
    """data-model §1 rows: the force propose records ``forced`` truthy and
    lists its companion ids — surviving the store round-trip (extras channel,
    no migration)."""
    config, service, kind = backend
    _seed(service, "global", "b")
    _seed(service, "global", "a", depends_on=["b"])

    res = service.propose(action="delete", scope="global", skill_id="b",
                          reason="forced after user consent", force=True)
    assert res["ok"], res
    rec = service.get_proposal(res["proposal_id"])
    assert rec is not None
    assert rec.get("forced") is True, (
        f"forced marker missing from persisted record: {rec!r}")
    dus = res.get("dependent_updates") or []
    companions = rec.get("companion_proposal_ids")
    assert isinstance(companions, list) and len(companions) == len(dus), (
        f"companion_proposal_ids missing/mismatched: {companions!r} vs {dus!r}")
    assert sorted(companions) == sorted(u["proposal_id"] for u in dus)


# --- US1-s3: forced happy path + mid-flight discard variant -----------------

def test_forced_delete_happy_path_after_companion_applied(backend):
    """002 behavior preserved with markers in play: companion applied first,
    then the forced delete applies."""
    config, service, kind = backend
    _seed(service, "global", "b")
    _seed(service, "global", "a", depends_on=["b"])

    res = service.propose(action="delete", scope="global", skill_id="b",
                          reason="forced (user consented)", force=True)
    assert res["ok"], res
    upd = (res.get("dependent_updates") or [None])[0]
    assert upd is not None
    applied = service.apply(upd["proposal_id"], session="s")
    assert applied["ok"], applied

    dres = service.apply(res["proposal_id"], session="s")
    assert dres["ok"], dres
    assert service.backend.get_skill("global", "b") is None


def test_discarded_companion_blocks_forced_delete(backend):
    """Mid-flight discard variant: the user discards the companion update while
    the forced delete is pending ⇒ at apply time dependent ``a`` is uncovered
    (no live-pending companion) ⇒ refuse naming each uncovered dependent;
    nothing deleted."""
    config, service, kind = backend
    _seed(service, "global", "b")
    _seed(service, "global", "a", depends_on=["b"])

    res = service.propose(action="delete", scope="global", skill_id="b",
                          reason="forced (user consented)", force=True)
    assert res["ok"], res
    upd = (res.get("dependent_updates") or [None])[0]
    # The user changes their mind about the companion …
    service.discard(upd["proposal_id"], reason="changed my mind")

    with pytest.raises(ServiceError) as ei:
        service.apply(res["proposal_id"], session="t")
    assert ei.value.code == "DEPENDENCY_REQUIRED"
    # each uncovered dependent named
    assert "a" in ei.value.message
    # nothing deleted; b remains active and untouched.
    assert service.backend.get_skill("global", "b") is not None


def test_multiple_dependents_each_uncovered_named(backend):
    """Coverage evaluated PER dependent id: both companions discarded ⇒ the
    refusal names each."""
    config, service, kind = backend
    _seed(service, "global", "b")
    _seed(service, "global", "a1", depends_on=["b"])
    _seed(service, "global", "a2", depends_on=["b"])

    res = service.propose(action="delete", scope="global", skill_id="b",
                          reason="forced (user consented)", force=True)
    assert res["ok"], res
    for u in res.get("dependent_updates") or []:
        service.discard(u["proposal_id"], reason="nope")

    with pytest.raises(ServiceError) as ei:
        service.apply(res["proposal_id"], session="t")
    assert ei.value.code == "DEPENDENCY_REQUIRED"
    for dep in ("a1", "a2"):
        assert dep in ei.value.message, (
            f"uncovered dependent {dep!r} not named: {ei.value.message!r}")
    assert service.backend.get_skill("global", "b") is not None


def test_zero_writes_on_coverage_refusal(backend):
    """§1-C4 write discipline: the refused forced apply archives nothing — no
    archive entry for b appears."""
    config, service, kind = backend
    _seed(service, "global", "b")
    _seed(service, "global", "a", depends_on=["b"])

    res = service.propose(action="delete", scope="global", skill_id="b",
                          reason="forced (user consented)", force=True)
    upd = (res.get("dependent_updates") or [None])[0]
    service.discard(upd["proposal_id"], reason="changed my mind")

    archives_before = len(service.backend.list_archives("global"))
    with pytest.raises(ServiceError):
        service.apply(res["proposal_id"], session="t")
    assert len(service.backend.list_archives("global")) == archives_before