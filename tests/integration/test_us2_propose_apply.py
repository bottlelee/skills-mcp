"""US2 integration tests (T018–T024): evolve a skill through a reviewed change.

Dual-backend (``local`` + ``sqlite``). Covers the mandatory two-phase flow:
``propose`` writes nothing (FR-005/SC-002), ``apply`` bumps the version and records
history + audit (FR-004/FR-018), concurrent edits yield ``PROPOSAL_STALE``, siblings
are invalidated, and TTL expiry is lazy (``PROPOSAL_EXPIRED``).
"""
from __future__ import annotations

import json
from datetime import timedelta

import pytest

from mcp_skills.store.skill import build_canonical, compute_sha256, split_markdown
from mcp_skills.service import ServiceError, utcnow, iso

from tests.helpers import build_skill_content, valid_skill_body


def _seed(service, scope, slug, description, tags, body=None):
    content = build_skill_content(slug, description, tags, body, scope=scope)
    p = service.propose(action="create", scope=scope, skill_id=slug, content=content, reason="seed")
    assert p["ok"], p
    return service.apply(p["proposal_id"], session="seed")


def _direct_edit(service, scope, skill_id, description):
    """Change the stored skill content directly (bypassing propose/apply) so the
    proposal stays *pending* but its base_sha256 no longer matches — a concurrent
    edit, not a sibling apply."""
    current = service._read_skill(scope, skill_id)
    fm = split_markdown(current).frontmatter
    new = build_canonical(
        scope=scope, version=int(fm.get("version", 1)),
        created=fm.get("created", "2026-01-01T00:00:00+00:00"),
        updated=fm.get("updated", "2026-01-01T00:00:00+00:00"),
        name=skill_id, description=description, tags=fm.get("tags", []),
        body=valid_skill_body())
    service.backend.put_skill(scope, skill_id, new, int(fm.get("version", 1)),
                              fm.get("created", "2026-01-01T00:00:00+00:00"),
                              fm.get("updated", "2026-01-01T00:00:00+00:00"))


def _audit_lines(service, scope):
    backend = service.backend
    if getattr(backend, "scope_root", None):  # local backend has scope_root()
        path = backend.scope_root(scope) / "audit.jsonl"
        return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = backend._conn().execute(
        "SELECT ts, op, action, proposal_id, scope, skill_id, new_version, reason, session, invalidated_json "
        "FROM audit ORDER BY rowid").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["invalidated"] = json.loads(d.pop("invalidated_json") or "[]")
        out.append(d)
    return out


def test_propose_writes_nothing_before_consent(backend):
    """T018: after propose the stored skill is byte-identical — nothing written
    before consent (FR-005 / SC-002)."""
    _, service, _ = backend
    _seed(service, "global", "svc", "A service skill", ["ops"])
    before = service._read_skill("global", "svc")
    content = build_skill_content("svc", "A service skill CHANGED", ["ops"], valid_skill_body(),
                                  scope="global")
    p = service.propose(action="update", scope="global", skill_id="svc", content=content, reason="wip")
    assert p["ok"], p
    after = service._read_skill("global", "svc")
    assert after == before
    assert "CHANGED" not in after


def test_propose_diff_and_stable_hashes(backend):
    """T019: propose yields a unified diff and stable base/content sha256; the base
    hash equals the current content hash (store/diff.py)."""
    _, service, _ = backend
    _seed(service, "global", "svc", "A service skill", ["ops"])
    content = build_skill_content("svc", "A service skill CHANGED", ["ops"], valid_skill_body(),
                                  scope="global")
    p = service.propose(action="update", scope="global", skill_id="svc", content=content, reason="wip")
    pid = p["proposal_id"]
    stored = service.get_proposal(pid)

    diff = p["diff"]
    assert diff
    assert any(line.startswith("+") for line in diff.splitlines())  # an addition
    assert any(line.startswith("---") for line in diff.splitlines())  # unified header

    # base hash == current stored content hash; content hash differs (data-model §4)
    assert stored["base_sha256"] == compute_sha256(service._read_skill("global", "svc"))
    assert stored["content_sha256"] != stored["base_sha256"]

    # base hash is stable across proposals (reflects unchanged current content);
    # the content hash matches the stored proposed canonical bytes.
    p2 = service.propose(action="update", scope="global", skill_id="svc", content=content, reason="wip2")
    stored2 = service.get_proposal(p2["proposal_id"])
    assert stored2["base_sha256"] == stored["base_sha256"]
    assert stored["content_sha256"] == compute_sha256(stored["content"])


def test_apply_bumps_version_history_audit(backend):
    """T020: apply after consent bumps version +1, appends a history record
    (action=update), and writes an audit entry (op=apply) (FR-004 / FR-018)."""
    _, service, _ = backend
    _seed(service, "global", "svc", "A service skill", ["ops"])
    content = build_skill_content("svc", "A service skill CHANGED", ["ops"], valid_skill_body(),
                                  scope="global")
    p = service.propose(action="update", scope="global", skill_id="svc", content=content, reason="add steps")
    applied = service.apply(p["proposal_id"], session="sess-1")

    assert applied["ok"] is True
    assert applied["version"] == 2
    assert split_markdown(service._read_skill("global", "svc")).frontmatter["version"] == 2

    hist = service._history("global", "svc")
    assert any(h["action"] == "update" and h["version"] == 2 for h in hist)

    audit = _audit_lines(service, "global")
    entry = [a for a in audit if a.get("op") == "apply" and a.get("action") == "update"]
    assert entry, "expected an apply audit entry"
    last = entry[-1]
    assert last["proposal_id"] == p["proposal_id"]
    assert last["scope"] == "global" and last["skill_id"] == "svc"
    assert last["session"] == "sess-1"


def test_no_change_and_unapplied_keeps_prior_version(backend):
    """T021: identical content -> NO_CHANGE (no proposal); a valid change that is
    never applied leaves the skill at its prior version."""
    _, service, _ = backend
    _seed(service, "global", "svc", "A service skill", ["ops"])

    same = build_skill_content("svc", "A service skill", ["ops"], valid_skill_body(), scope="global")
    with pytest.raises(ServiceError) as ei:
        service.propose(action="update", scope="global", skill_id="svc", content=same, reason="noop")
    assert ei.value.code == "NO_CHANGE"

    content = build_skill_content("svc", "A service skill CHANGED", ["ops"], valid_skill_body(),
                                  scope="global")
    p = service.propose(action="update", scope="global", skill_id="svc", content=content, reason="wip")
    assert p["ok"], p
    # never applied -> still version 1
    assert split_markdown(service._read_skill("global", "svc")).frontmatter["version"] == 1


def test_concurrent_edit_makes_proposal_stale(backend):
    """T022: modifying the skill between propose and apply fails with
    PROPOSAL_STALE (hash mismatch)."""
    _, service, _ = backend
    _seed(service, "global", "svc", "A service skill", ["ops"])
    content = build_skill_content("svc", "A service skill CHANGED", ["ops"], valid_skill_body(),
                                  scope="global")
    p = service.propose(action="update", scope="global", skill_id="svc", content=content, reason="wip")

    _direct_edit(service, "global", "svc", "A service skill ELSE")  # concurrent edit

    with pytest.raises(ServiceError) as ei:
        service.apply(p["proposal_id"], session="s")
    assert ei.value.code == "PROPOSAL_STALE"


def test_applying_one_invalidates_siblings(backend):
    """T023: applying one pending proposal for a skill invalidates the others
    (returned as ``invalidated``)."""
    _, service, _ = backend
    _seed(service, "global", "svc", "A service skill", ["ops"])
    c1 = build_skill_content("svc", "A service skill ONE", ["ops"], valid_skill_body(), scope="global")
    c2 = build_skill_content("svc", "A service skill TWO", ["ops"], valid_skill_body(), scope="global")
    p1 = service.propose(action="update", scope="global", skill_id="svc", content=c1, reason="one")
    p2 = service.propose(action="update", scope="global", skill_id="svc", content=c2, reason="two")

    applied = service.apply(p1["proposal_id"], session="s")
    assert p2["proposal_id"] in applied["invalidated"]

    # the sibling is now terminal
    with pytest.raises(ServiceError) as ei:
        service.apply(p2["proposal_id"], session="s")
    assert ei.value.code == "PROPOSAL_NOT_PENDING"
    assert service.get_proposal(p2["proposal_id"])["status"] == "invalidated"


def test_lazy_ttl_expiry(backend):
    """T024a: expiry is lazy — apply/list after ``expires`` yields
    PROPOSAL_EXPIRED and flips the status."""
    _, service, _ = backend
    _seed(service, "global", "svc", "A service skill", ["ops"])
    content = build_skill_content("svc", "A service skill CHANGED", ["ops"], valid_skill_body(),
                                  scope="global")
    p = service.propose(action="update", scope="global", skill_id="svc", content=content, reason="wip")
    pid = p["proposal_id"]

    past = iso(utcnow() - timedelta(hours=1))
    service.backend.set_proposal_status(pid, "pending", expires=past)

    with pytest.raises(ServiceError) as ei:
        service.apply(pid)
    assert ei.value.code == "PROPOSAL_EXPIRED"

    # lazy: status flipped on read, reflected in list
    assert service.get_proposal(pid)["status"] == "expired"
    listed = service.list_proposals(scope="global")
    assert any(l["id"] == pid and l["status"] == "expired" for l in listed)


def test_discard_sets_status_and_audit(backend):
    """T024b: discard sets status=discarded and writes an audit entry."""
    _, service, _ = backend
    _seed(service, "global", "svc", "A service skill", ["ops"])
    content = build_skill_content("svc", "A service skill CHANGED", ["ops"], valid_skill_body(),
                                  scope="global")
    p = service.propose(action="update", scope="global", skill_id="svc", content=content, reason="wip")
    pid = p["proposal_id"]

    d = service.discard(pid, reason="not needed", session="s")
    assert d["ok"] is True and d["status"] == "discarded"
    assert service.get_proposal(pid)["status"] == "discarded"

    audit = _audit_lines(service, "global")
    assert any(a.get("op") == "discard" and a.get("proposal_id") == pid for a in audit)
