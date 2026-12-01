"""US5 integration tests (T032–T036): govern library capacity with evidence.

Dual-backend. Covers: create refused with `CAP_REACHED` + evidence body at cap
(T032 / FR-010); cap enforced at apply too with the proposal left pending (T033);
eviction-candidate classification/ordering capped at 10 (T034 / FR-011); index
`## cap pressure` at ≥90% (T035); `cap=0` is unlimited and the same name coexists
across scopes (T036).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from mcp_skills.config import load_config
from mcp_skills.service import SkillsService, ServiceError
from mcp_skills.store import make_backend
from mcp_skills.store.index import eviction_candidates

from tests.helpers import build_skill_content, make_config, valid_skill_body


def _build(monkeypatch, tmp_path_factory, kind="local", **overrides):
    config = make_config(monkeypatch, tmp_path_factory, kind=kind, **overrides)
    return SkillsService(config, make_backend(config)), config


def _seed(service, scope, slug, description, tags, body=None):
    content = build_skill_content(slug, description, tags, body, scope=scope)
    p = service.propose(action="create", scope=scope, skill_id=slug, content=content, reason="seed")
    assert p["ok"], p
    return service.apply(p["proposal_id"], session="seed")


@pytest.mark.parametrize("kind", ["local", "sqlite"])
def test_create_refused_at_cap_returns_evidence_body(kind, monkeypatch, tmp_path_factory):
    """T032: a scope at its cap refuses propose(create) with CAP_REACHED and a
    body carrying scope/count/cap/eviction_candidates/next (FR-010)."""
    service, config = _build(monkeypatch, tmp_path_factory, kind,
                             MCP_SKILLS_MAX_SKILLS_PER_SCOPE=2)
    _seed(service, "global", "svc-a", "Skill A", ["ops"])
    _seed(service, "global", "svc-b", "Skill B", ["ops"])

    content = build_skill_content("svc-c", "Skill C", ["ops"], valid_skill_body(), scope="global")
    r = service.propose(action="create", scope="global", skill_id="svc-c",
                        content=content, reason="new")

    assert r["ok"] is False
    assert r["error"] == "CAP_REACHED"
    for key in ("scope", "count", "cap", "eviction_candidates", "next"):
        assert key in r, f"missing {key}"
    assert r["scope"] == "global"
    assert r["count"] == 2
    assert r["cap"] == 2
    assert isinstance(r["eviction_candidates"], list)


@pytest.mark.parametrize("kind", ["local", "sqlite"])
def test_cap_enforced_at_apply_and_stays_pending(kind, monkeypatch, tmp_path_factory):
    """T033: CAP_REACHED is also enforced at apply; the offending proposal stays
    pending so it can apply after an eviction."""
    service, _ = _build(monkeypatch, tmp_path_factory, kind,
                        MCP_SKILLS_MAX_SKILLS_PER_SCOPE=2)
    _seed(service, "global", "svc-a", "Skill A", ["ops"])  # 1/2

    pb = service.propose(action="create", scope="global", skill_id="svc-b",
                         content=build_skill_content("svc-b", "Skill B", ["ops"],
                                                     valid_skill_body(), scope="global"),
                         reason="b")
    assert pb["ok"] is True
    pid_b = pb["proposal_id"]

    # reach the cap with an unrelated skill
    sc = service.propose(action="create", scope="global", skill_id="svc-c",
                         content=build_skill_content("svc-c", "Skill C", ["ops"],
                                                     valid_skill_body(), scope="global"),
                         reason="c")
    service.apply(sc["proposal_id"], session="s")  # 2/2

    # svc-b can no longer apply, but remains pending
    with pytest.raises(ServiceError) as ei:
        service.apply(pid_b, session="s")
    assert ei.value.code == "CAP_REACHED"
    assert service.get_proposal(pid_b)["status"] == "pending"


def test_eviction_candidates_classified_ordered_and_capped():
    """T034: candidates are classified (never_run > stale > failing) and ordered
    by that priority, capped at 10 (data-model `Index`)."""
    now = datetime.now(timezone.utc)
    skills = [
        {"name": "never", "created": "2020-01-01T00:00:00+00:00", "updated": "2020-01-01T00:00:00+00:00",
         "stats": {"total": 0, "success": 0, "partial": 0, "failure": 0, "last_run": None}},
        {"name": "stale", "created": "2020-02-01T00:00:00+00:00", "updated": "2020-02-01T00:00:00+00:00",
         "stats": {"total": 1, "success": 1, "partial": 0, "failure": 0,
                   "last_run": (now - timedelta(days=100)).isoformat()}},
        {"name": "failing", "created": "2020-03-01T00:00:00+00:00", "updated": "2020-03-01T00:00:00+00:00",
         "stats": {"total": 3, "success": 1, "partial": 0, "failure": 2,
                   "last_run": now.isoformat()}},
    ]
    cands = eviction_candidates("global", skills, stale_days=90, now=now)
    assert [c.signal for c in cands] == ["never_run", "stale", "failing"]
    assert all(c.name in {"never", "stale", "failing"} for c in cands)

    # capped at MAX_EVICTION_CANDIDATES (10)
    many = [{"name": f"skill-{i}", "created": "2020-01-01T00:00:00+00:00",
             "updated": "2020-01-01T00:00:00+00:00",
             "stats": {"total": 0, "success": 0, "last_run": None}} for i in range(15)]
    assert len(eviction_candidates("global", many, 90, now)) == 10


@pytest.mark.parametrize("kind", ["local", "sqlite"])
def test_index_shows_cap_pressure_at_ninety_percent(kind, monkeypatch, tmp_path_factory):
    """T035: the index renders `## cap pressure` when a scope is ≥90% of its cap."""
    service, _ = _build(monkeypatch, tmp_path_factory, kind,
                        MCP_SKILLS_MAX_SKILLS_PER_SCOPE=2)
    _seed(service, "global", "svc-a", "Skill A", ["ops"])  # 1/2 >= int(2*0.9)=1

    idx = service.index_markdown()
    assert "## cap pressure" in idx

    # below the 90% threshold → no pressure section
    service2, _ = _build(monkeypatch, tmp_path_factory, kind,
                         MCP_SKILLS_MAX_SKILLS_PER_SCOPE=10)
    for i in range(5):  # 5/10 < 9
        _seed(service2, "global", f"svc-{i}", f"Skill {i}", ["ops"])
    assert "## cap pressure" not in service2.index_markdown()


@pytest.mark.parametrize("kind", ["local", "sqlite"])
def test_cap_zero_is_unlimited_and_names_are_scope_scoped(kind, monkeypatch, tmp_path_factory):
    """T036: cap=0 means unlimited; the same name coexists independently in
    global and project scopes."""
    service, config = _build(monkeypatch, tmp_path_factory, kind,
                             MCP_SKILLS_MAX_SKILLS_PER_SCOPE=0)
    assert config.max_skills_per_scope == 0

    # no cap: many creates all succeed
    for i in range(6):
        r = service.propose(action="create", scope="global", skill_id=f"svc-{i}",
                            content=build_skill_content(f"svc-{i}", f"Skill {i}", ["ops"],
                                                        valid_skill_body(), scope="global"),
                            reason="new")
        assert r["ok"] is True
        service.apply(r["proposal_id"], session="s")
    assert service.backend.count_active("global") == 6

    # same name in both scopes, independently
    _seed(service, "global", "shared", "Shared in global", ["ops"])
    _seed(service, "project", "shared", "Shared in project", ["ops"])
    assert service.backend.count_active("global") == 7
    assert service.backend.count_active("project") == 1
