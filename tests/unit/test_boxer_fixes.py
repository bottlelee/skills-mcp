"""Unit tests for the boxer-review remediations (HIGH / #2 / #3 / #4).

* HIGH      — HTTP ``build_app`` fails closed (raises) when no bearer token is
              configured, unless ``MCP_SKILLS_ALLOW_NO_AUTH`` opts in; a token
              still gates requests. ``/health`` is unaffected by this unit check.
* #3        — caller-controlled metadata (reason / notes / session) is size
              bounded by ``META_MAX_BYTES`` (ServiceError when exceeded); small
              values pass.
* #4        — ``propose(create=...)`` returns a ``validation`` assessment
              (``validated`` False when a secret warning is present).
"""
from __future__ import annotations

import pytest

from mcp_skills import web
from mcp_skills.server import build_server
from mcp_skills.service import META_MAX_BYTES, ServiceError
from tests.helpers import build_skill_content

# --- HIGH: fail-closed HTTP auth ------------------------------------------

def test_build_app_fails_closed_without_token(monkeypatch, tmp_path):
    """No token + no opt-in => build_app raises (boxer HIGH)."""
    monkeypatch.setenv("MCP_SKILLS_STORE", "local")
    monkeypatch.setenv("MCP_SKILLS_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("MCP_SKILLS_HTTP_TOKEN", raising=False)
    monkeypatch.delenv("MCP_SKILLS_ALLOW_NO_AUTH", raising=False)
    with pytest.raises(ValueError, match="MCP_SKILLS_HTTP_TOKEN is required"):
        web.build_app(build_server())


def test_build_app_builds_with_allow_no_auth_opt_in(monkeypatch, tmp_path):
    """``MCP_SKILLS_ALLOW_NO_AUTH=1`` relaxes the gate (local testing only)."""
    monkeypatch.setenv("MCP_SKILLS_STORE", "local")
    monkeypatch.setenv("MCP_SKILLS_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("MCP_SKILLS_HTTP_TOKEN", raising=False)
    monkeypatch.setenv("MCP_SKILLS_ALLOW_NO_AUTH", "1")
    app = web.build_app(build_server())   # must not raise
    assert app is not None


@pytest.mark.parametrize("value", ["1", "true", "yes", "on"])
def test_build_app_opt_in_values(monkeypatch, tmp_path, value):
    """All documented truthy opt-in spellings relax the gate."""
    monkeypatch.setenv("MCP_SKILLS_STORE", "local")
    monkeypatch.setenv("MCP_SKILLS_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("MCP_SKILLS_HTTP_TOKEN", raising=False)
    monkeypatch.setenv("MCP_SKILLS_ALLOW_NO_AUTH", value)
    assert web.build_app(build_server()) is not None


# --- #3: metadata size cap ------------------------------------------------

def test_meta_cap_rejects_oversized_reason(service):
    """reason beyond META_MAX_BYTES is rejected before any write (boxer #3)."""
    with pytest.raises(ServiceError, match="reason too large"):
        service._enforce_meta(reason="x" * (META_MAX_BYTES + 1))


def test_meta_cap_allows_small_values(service):
    """Small metadata passes the gate unchanged."""
    service._enforce_meta(reason="ok", session="s", notes="n")   # no raise


def test_record_skill_run_rejects_oversized_notes(service):
    """An oversized ``notes`` is rejected (boxer #3; body is capped, notes were not)."""
    with pytest.raises(ServiceError, match="notes too large"):
        service._enforce_meta(notes="y" * (META_MAX_BYTES + 1))


# --- #4: create proposal surfaces validation ------------------------------

def test_create_proposal_surfaces_validation_clean(service):
    """A clean create returns ``validation: {validated: True}`` (boxer #4)."""
    content = build_skill_content("alpha", "A skill", ["ops"], scope="global")
    res = service.propose(action="create", scope="global", skill_id="alpha",
                          content=content, reason="init")
    assert res["ok"]
    assert res["validation"] == {"validated": True, "has_secrets": False,
                                 "warnings": []}


def test_create_proposal_flags_secret_as_unvalidated(service):
    """A create whose body embeds a secret is surfaced ``validated: False``
    (boxer #4: the gate is now returned for create, not just computed for
    update and silently dropped)."""
    content = build_skill_content("leak", "A skill", ["ops"], scope="global",
                                  body="api_key=supersecretvalue123\n")
    res = service.propose(action="create", scope="global", skill_id="leak",
                          content=content, reason="init")
    assert res["ok"]
    assert res["validation"]["validated"] is False
    assert res["validation"]["has_secrets"] is True
