"""US4 integration tests (T029–T031): record execution outcomes & statistics.

Dual-backend. Covers: record/run-stats shape + invalid outcome (T029 / FR-006);
identical ring-buffer retention across backends honoring ``MCP_SKILLS_RUNS_LIMIT``
(T030); and FR-007 evidence semantics — a single one-off failure is not an update
reason while repeated same-direction deviations are flagged by the pre-apply
validation gate (T031).
"""
from __future__ import annotations

import pytest

from mcp_skills.config import load_config
from mcp_skills.service import SkillsService, ServiceError
from mcp_skills.store import make_backend

from tests.helpers import build_skill_content, make_config, valid_skill_body


def _build(monkeypatch, tmp_path_factory, kind="local", **overrides):
    config = make_config(monkeypatch, tmp_path_factory, kind=kind, **overrides)
    return SkillsService(config, make_backend(config)), config


def _seed(service, scope, slug, description, tags, body=None):
    content = build_skill_content(slug, description, tags, body, scope=scope)
    p = service.propose(action="create", scope=scope, skill_id=slug, content=content, reason="seed")
    assert p["ok"], p
    return service.apply(p["proposal_id"], session="seed")


def test_record_run_returns_stats_and_recent(backend):
    """T029: record returns {ok, stats{total,success,failure,partial,last_run},
    recent[<=3]}; missing skill -> SKILL_NOT_FOUND; bad outcome -> VALIDATION_ERROR
    (FR-006 / data-model `Run.outcome`)."""
    _, service, _ = backend
    _seed(service, "global", "svc", "A service skill", ["ops"])

    r = service.record_skill_run("global", "svc", "success", notes="ok", session="s")
    assert r["ok"] is True
    stats = r["stats"]
    assert set(stats) == {"total", "success", "failure", "partial", "last_run"}
    assert stats["total"] == 1 and stats["success"] == 1
    assert stats["last_run"]
    assert len(r["recent"]) == 1

    service.record_skill_run("global", "svc", "failure", notes="step 2 timed out")
    service.record_skill_run("global", "svc", "partial")
    stats = service.record_skill_run("global", "svc", "success")["stats"]
    assert stats == {"total": 4, "success": 2, "failure": 1, "partial": 1,
                     "last_run": stats["last_run"]}

    # recent is a ring of the last 3
    recent = service.record_skill_run("global", "svc", "success")["recent"]
    assert len(recent) == 3

    with pytest.raises(ServiceError) as ei:
        service.record_skill_run("global", "svc", "bogus")
    assert ei.value.code == "VALIDATION_ERROR"

    with pytest.raises(ServiceError) as ei:
        service.record_skill_run("global", "nope", "success")
    assert ei.value.code == "SKILL_NOT_FOUND"


@pytest.mark.parametrize("kind", ["local", "sqlite"])
def test_runs_ring_buffer_retention_is_backend_agnostic(kind, monkeypatch, tmp_path_factory):
    """T030: runs.jsonl keeps only the last N (MCP_SKILLS_RUNS_LIMIT) on BOTH
    backends, and keeps the LAST N (not the first) — proven via identical stats."""
    service, _ = _build(monkeypatch, tmp_path_factory, kind, MCP_SKILLS_RUNS_LIMIT=5)
    _seed(service, "global", "svc", "A service skill", ["ops"])

    for _ in range(5):
        service.record_skill_run("global", "svc", "success")
    for _ in range(5):
        service.record_skill_run("global", "svc", "failure", notes="repeated")

    stats = service.record_skill_run("global", "svc", "failure", notes="repeated")["stats"]
    assert stats["total"] == 5          # ring capped at the limit
    assert stats["failure"] == 5 and stats["success"] == 0  # kept the LAST 5 records


def test_single_failure_not_an_update_reason(backend):
    """T031a: a single one-off failure is not flagged as update evidence."""
    _, service, _ = backend
    _seed(service, "global", "svc", "A service skill", ["ops"])
    service.record_skill_run("global", "svc", "failure", notes="one-off fluke")

    content = build_skill_content("svc", "A service skill improved", ["ops"],
                                  valid_skill_body(), scope="global")
    p = service.propose(action="update", scope="global", skill_id="svc",
                        content=content, reason="improve")
    rev = service.get_proposal(p["proposal_id"])["validation"]["run_evidence"]
    assert rev["failure"] == 1
    assert rev["repeated_same_direction"] is False


def test_repeated_same_direction_flagged_as_evidence(backend):
    """T031b: repeated same-direction deviations ARE flagged as evidence."""
    _, service, _ = backend
    _seed(service, "global", "svc", "A service skill", ["ops"])
    for _ in range(3):
        service.record_skill_run("global", "svc", "failure", notes="step 2 backup timeout")

    content = build_skill_content("svc", "A service skill improved", ["ops"],
                                  valid_skill_body(), scope="global")
    p = service.propose(action="update", scope="global", skill_id="svc",
                        content=content, reason="improve")
    rev = service.get_proposal(p["proposal_id"])["validation"]["run_evidence"]
    assert rev["failure"] == 3
    assert rev["repeated_same_direction"] is True


def test_conflicting_directions_not_repeated(backend):
    """Two failures with different notes are not 'same-direction' evidence."""
    _, service, _ = backend
    _seed(service, "global", "svc", "A service skill", ["ops"])
    service.record_skill_run("global", "svc", "failure", notes="alpha issue")
    service.record_skill_run("global", "svc", "failure", notes="beta different issue")

    content = build_skill_content("svc", "A service skill improved", ["ops"],
                                  valid_skill_body(), scope="global")
    p = service.propose(action="update", scope="global", skill_id="svc",
                        content=content, reason="improve")
    rev = service.get_proposal(p["proposal_id"])["validation"]["run_evidence"]
    assert rev["failure"] == 2
    assert rev["repeated_same_direction"] is False
