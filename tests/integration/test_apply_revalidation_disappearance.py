"""T008 — apply-time dependency revalidation + the SC-013 disappearance anchor.

RED-first against pre-hardening code: ``_do_apply`` today writes whatever the
proposal declares with no existence recomputation. After T016, a CREATE/UPDATE
whose declared dependency vanished between propose and apply is refused inside
the serialization boundary with ``DEPENDENCY_UNRESOLVED`` (single shared
identifier, error catalog §1.1) naming each missing id — zero writes, whole-
proposal refusal (A2: no silent dropping of stale entries).

This module resolves frozen #4 (R2-M3/MO2/R3-F01 apply-side): the identifier
is NOT split per scenario.

Dual-backend (NFR-004) throughout; every assertion runs twice.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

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


def _store_snapshot(service, config, kind) -> dict:
    """Byte-level snapshot of every stored skill + history for zero-write proofs."""
    snap = {}
    for sc in ("global", "project"):
        for sid in service.backend.list_skill_ids(sc):
            row = service.backend.get_skill(sc, sid)
            hist = [copy.deepcopy(h) for h in service.backend.get_history(sc, sid)]
            snap[(sc, sid)] = (row.content, row.version, hist)
    return snap


# --- SC-013 anchor: dependency existed at propose, deleted before apply ----

def test_create_dependency_deleted_before_apply_refused(backend):
    config, service, kind = backend
    _seed(service, "global", "b")
    content = build_skill_content(
        "a", "d", [], valid_skill_body(), scope="global", depends_on=["b"])
    p = service.propose(action="create", scope="global", skill_id="a",
                        content=content, reason="depends on b")
    assert p["ok"], p

    # Delete b while a's create is still pending (the F1-adjacent window).
    _seed(service, "global", "z")          # keep z dependent-free
    d = service.propose(action="delete", scope="global", skill_id="b",
                        reason="remove b")
    assert d["ok"], d
    res = service.apply(d["proposal_id"], session="s")
    assert res["ok"], res

    before = _store_snapshot(service, config, kind)
    n_proposals_before = len(service.backend.list_proposals())

    with pytest.raises(ServiceError) as ei:
        service.apply(p["proposal_id"], session="t")
    assert ei.value.code == "DEPENDENCY_UNRESOLVED"
    # the missing id is named in the message (machine-matchable)
    assert "b" in ei.value.message

    # zero writes: no partial skill creation, nothing else churned either
    after = _store_snapshot(service, config, kind)
    assert before == after
    assert service.backend.get_skill("global", "a") is None, (
        "refused apply created a partial skill record")
    assert len(service.backend.list_proposals()) == n_proposals_before


def test_update_dependency_deleted_before_apply_refused(backend):
    """UPDATE branch: new dangling entry disappears before apply ⇒ refused;
    the preserved base entries never launder this (they resolve trivially)."""
    config, service, kind = backend
    _seed(service, "global", "b")
    _seed(service, "global", "c")
    _seed(service, "global", "a", depends_on=["b"])

    # propose an update adding a dependency on c … (T015-era propose-time
    # existence validation requires c to exist now — the disappearance below
    # then isolates the APPLY-side check from the propose-side one.)
    content = build_skill_content(
        "a", "d v2", [], valid_skill_body(), scope="global",
        depends_on=["b", "c"])
    p = service.propose(action="update", scope="global", skill_id="a",
                        content=content, reason="add dep on c")
    assert p["ok"], p

    # … then c vanishes (delete passes the unhardened propose-time scan today;
    # after T015 it still must — current stored a does not depend on c).
    d = service.propose(action="delete", scope="global", skill_id="c",
                        reason="rm c")
    assert d["ok"], d
    res = service.apply(d["proposal_id"], session="s")
    assert res["ok"], res

    before = _store_snapshot(service, config, kind)
    with pytest.raises(ServiceError) as ei:
        service.apply(p["proposal_id"], session="t")
    assert ei.value.code == "DEPENDENCY_UNRESOLVED"
    assert "c" in ei.value.message
    assert _store_snapshot(service, config, kind) == before


def test_refused_apply_leaves_sibling_proposals_untouched(backend):
    """A2 + FR-011 interaction: an unrelated pending proposal for the SAME
    skill stays byte-pending after this apply refusal (no status churn from a
    failed apply — today's pre-outcome invalidation must not touch it)."""
    config, service, kind = backend
    _seed(service, "global", "b")
    content = build_skill_content(
        "a", "d", [], valid_skill_body(), scope="global", depends_on=["b"])
    p1 = service.propose(action="create", scope="global", skill_id="a",
                         content=content, reason="first")
    assert p1["ok"], p1

    d = service.propose(action="delete", scope="global", skill_id="b",
                        reason="rm b")
    assert d["ok"] and service.apply(d["proposal_id"], session="s")["ok"]

    with pytest.raises(ServiceError) as ei:
        service.apply(p1["proposal_id"], session="t")
    assert ei.value.code == "DEPENDENCY_UNRESOLVED"
    rec = service.get_proposal(p1["proposal_id"])
    assert rec["status"] == "pending", (
        f"refused apply churned the sibling record: {rec['status']!r}")


# --- rollback join (C2 with base-relative exemption) -----------------------

def test_rollback_apply_with_vanished_dependency_refused(backend):
    """D-08 apply-side leg: rolling back to a version declaring a dep that no
    longer exists ⇒ DEPENDENCY_UNRESOLVED, zero writes."""
    config, service, kind = backend
    _seed(service, "global", "b")
    # v1 of a depends on b …
    content_v1 = build_skill_content(
        "a", "d v1", [], valid_skill_body(), scope="global",
        depends_on=["b"])
    p1 = service.propose(action="create", scope="global", skill_id="a",
                         content=content_v1, reason="v1")
    assert p1["ok"], p1
    assert service.apply(p1["proposal_id"], session="s")["ok"]
    # … v2 removes the dependency (the rollback target is v1).
    content_v2 = build_skill_content(
        "a", "d v2", [], valid_skill_body(), scope="global")
    p2 = service.propose(action="update", scope="global", skill_id="a",
                         content=content_v2, reason="v2 drop dep")
    assert p2["ok"], p2
    assert service.apply(p2["proposal_id"], session="s")["ok"]

    # b is deleted — now rolling back to v1 would re-ingest a dangling edge.
    d = service.propose(action="delete", scope="global", skill_id="b",
                        reason="rm b")
    assert d["ok"], d   # propose-time scan: current stored a (v2) has no deps
    assert service.apply(d["proposal_id"], session="s")["ok"]

    rb = service.propose(action="rollback", scope="global", skill_id="a",
                         reason="undo", target_version=1)
    assert rb["ok"], rb   # propose-time structural parse is fine (b resolves structurally as an id)

    before = _store_snapshot(service, config, kind)
    with pytest.raises(ServiceError) as ei:
        service.apply(rb["proposal_id"], session="t")
    assert ei.value.code == "DEPENDENCY_UNRESOLVED"
    assert "b" in ei.value.message
    assert _store_snapshot(service, config, kind) == before


def test_rollback_preserving_resolvable_dependency_applies(backend):
    """Non-regression + exemption sanity: rolling back to a version whose deps
    all still exist applies cleanly (no false rejection)."""
    config, service, kind = backend
    _seed(service, "global", "b")
    content_v1 = build_skill_content(
        "a", "d v1", [], valid_skill_body(), scope="global",
        depends_on=["b"])
    p1 = service.propose(action="create", scope="global", skill_id="a",
                         content=content_v1, reason="v1")
    assert p1["ok"] and service.apply(p1["proposal_id"], session="s")["ok"]
    content_v2 = build_skill_content(
        "a", "d v2", [], valid_skill_body(), scope="global",
        depends_on=["b"])   # same dep, bumped body text
    p2 = service.propose(action="update", scope="global", skill_id="a",
                         content=content_v2, reason="v2")
    assert p2["ok"] and service.apply(p2["proposal_id"], session="s")["ok"]

    rb = service.propose(action="rollback", scope="global", skill_id="a",
                         reason="undo", target_version=1)
    assert rb["ok"], rb
    res = service.apply(rb["proposal_id"], session="t")
    assert res["ok"], res