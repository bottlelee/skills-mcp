"""Cross-cutting integration tests (T044): result-shape contract.

Dual-backend. Verifies the tool wrapper (`server._wrap`) guarantees the single
JSON ``TextContent`` shape documented in ``contracts/mcp-tools.md`` —
``{"ok": true, ...}`` on success (``isError`` False) and
``{"ok": false, "error": <code>, "message": <msg>}`` on a ``ServiceError``
(``isError`` True) — and that every documented error code maps to its contract
``error`` value.
"""
from __future__ import annotations

import json

import pytest

from mcp_skills.config import load_config
from mcp_skills.service import SkillsService
from mcp_skills.server import _wrap
from mcp_skills.store import make_backend
from mcp_skills.store.skill import build_canonical, split_markdown

from tests.helpers import build_skill_content, make_config, valid_skill_body


def _call(service, fn, **kwargs):
    """Invoke a service method through the tool wrapper; return ``(data, isError)``.

    The wrapper serialises the result to a single JSON ``TextContent`` with an
    ``isError`` flag, exactly as the MCP transport would surface it.
    """
    result = _wrap(getattr(service, fn))(**kwargs)
    data = json.loads(result.content[0].text)
    return data, result.isError


def _seed(service, scope, slug, description="A service skill", tags=None):
    content = build_skill_content(slug, description, tags or ["ops"], scope=scope)
    p = service.propose(action="create", scope=scope, skill_id=slug,
                        content=content, reason="seed")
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


# --- shape contract -------------------------------------------------------

def test_success_write_returns_ok_true_shape(backend):
    """T044: a successful write tool returns ``{"ok": true, ...}`` with
    ``isError`` False (the wrapper's ``_ok`` path)."""
    _, service, _ = backend
    data, is_err = _call(service, "propose", action="create", scope="global",
                         skill_id="svc",
                         content=build_skill_content("svc", "d", ["ops"],
                                                     scope="global"),
                         reason="r")
    assert is_err is False
    assert data["ok"] is True
    assert "proposal_id" in data


def test_failure_returns_exact_shape_with_iserror(backend):
    """T044: a ``ServiceError`` maps to exactly ``{"ok": false, "error",
    "message"}`` with ``isError`` True (the wrapper's ``_fail`` path)."""
    _, service, _ = backend
    data, is_err = _call(service, "record_skill_run", scope="global",
                         skill_id="missing", outcome="success")
    assert is_err is True
    assert set(data) == {"ok", "error", "message"}
    assert data == {"ok": False, "error": "SKILL_NOT_FOUND",
                    "message": data["message"]}
    assert data["message"]  # non-empty


# --- error-code mapping ---------------------------------------------------

def _t_scope_disabled(kind, monkeypatch, tmp_path_factory):
    make_config(monkeypatch, tmp_path_factory, kind=kind)
    monkeypatch.delenv("MCP_SKILLS_PROJECT", raising=False)
    monkeypatch.delenv("MCP_SKILLS_PROJECT_SLUG", raising=False)
    config = load_config()
    service = SkillsService(config, make_backend(config))
    return service, "propose", dict(
        action="create", scope="project", skill_id="x",
        content=build_skill_content("x", "d", ["t"], scope="project"),
        reason="r"), "SCOPE_DISABLED"


def _t_skill_not_found(kind, monkeypatch, tmp_path_factory):
    make_config(monkeypatch, tmp_path_factory, kind=kind)
    service = SkillsService(load_config(), make_backend(load_config()))
    return service, "record_skill_run", dict(
        scope="global", skill_id="missing", outcome="success"), "SKILL_NOT_FOUND"


def _t_invalid_slug(kind, monkeypatch, tmp_path_factory):
    make_config(monkeypatch, tmp_path_factory, kind=kind)
    service = SkillsService(load_config(), make_backend(load_config()))
    return service, "propose", dict(
        action="create", scope="global", skill_id="Bad Slug",
        content=build_skill_content("ok", "d", ["t"], scope="global"),
        reason="r"), "INVALID_SLUG"


def _t_no_change(kind, monkeypatch, tmp_path_factory):
    make_config(monkeypatch, tmp_path_factory, kind=kind)
    service = SkillsService(load_config(), make_backend(load_config()))
    _seed(service, "global", "svc", "A service skill", ["ops"])
    content = build_skill_content("svc", "A service skill", ["ops"], scope="global")
    return service, "propose", dict(
        action="update", scope="global", skill_id="svc",
        content=content, reason="noop"), "NO_CHANGE"


def _t_proposal_expired(kind, monkeypatch, tmp_path_factory):
    make_config(monkeypatch, tmp_path_factory, kind=kind)
    service = SkillsService(load_config(), make_backend(load_config()))
    _seed(service, "global", "svc", "A service skill", ["ops"])
    p = service.propose(action="update", scope="global", skill_id="svc",
                        content=build_skill_content("svc", "changed", ["ops"],
                                                    scope="global"),
                        reason="r")
    service.backend.set_proposal_status(
        p["proposal_id"], "pending", expires="2000-01-01T00:00:00+00:00")
    return service, "apply", dict(proposal_id=p["proposal_id"]), "PROPOSAL_EXPIRED"


def _t_proposal_not_pending(kind, monkeypatch, tmp_path_factory):
    make_config(monkeypatch, tmp_path_factory, kind=kind)
    service = SkillsService(load_config(), make_backend(load_config()))
    _seed(service, "global", "svc", "A service skill", ["ops"])
    p = service.propose(action="update", scope="global", skill_id="svc",
                        content=build_skill_content("svc", "changed", ["ops"],
                                                    scope="global"),
                        reason="r")
    service.apply(p["proposal_id"], session="s")          # -> applied
    return service, "apply", dict(proposal_id=p["proposal_id"]), "PROPOSAL_NOT_PENDING"


def _t_proposal_stale(kind, monkeypatch, tmp_path_factory):
    make_config(monkeypatch, tmp_path_factory, kind=kind)
    service = SkillsService(load_config(), make_backend(load_config()))
    _seed(service, "global", "svc", "A service skill", ["ops"])
    p = service.propose(action="update", scope="global", skill_id="svc",
                        content=build_skill_content("svc", "changed", ["ops"],
                                                    scope="global"),
                        reason="r")
    _direct_edit(service, "global", "svc", "A different description")  # concurrent
    return service, "apply", dict(proposal_id=p["proposal_id"]), "PROPOSAL_STALE"


def _t_version_not_found(kind, monkeypatch, tmp_path_factory):
    make_config(monkeypatch, tmp_path_factory, kind=kind)
    service = SkillsService(load_config(), make_backend(load_config()))
    _seed(service, "global", "svc", "A service skill", ["ops"])
    return service, "propose", dict(
        action="rollback", scope="global", skill_id="svc",
        reason="undo", target_version=999), "VERSION_NOT_FOUND"


def _t_cap_reached(kind, monkeypatch, tmp_path_factory):
    make_config(monkeypatch, tmp_path_factory, kind=kind,
                MCP_SKILLS_MAX_SKILLS_PER_SCOPE=1)
    service = SkillsService(load_config(), make_backend(load_config()))
    _seed(service, "global", "svc", "A service skill", ["ops"])
    return service, "propose", dict(
        action="create", scope="global", skill_id="other",
        content=build_skill_content("other", "d", ["t"], scope="global"),
        reason="r"), "CAP_REACHED"


_CASES = [
    pytest.param(_t_scope_disabled, id="SCOPE_DISABLED"),
    pytest.param(_t_skill_not_found, id="SKILL_NOT_FOUND"),
    pytest.param(_t_invalid_slug, id="INVALID_SLUG"),
    pytest.param(_t_no_change, id="NO_CHANGE"),
    pytest.param(_t_proposal_expired, id="PROPOSAL_EXPIRED"),
    pytest.param(_t_proposal_not_pending, id="PROPOSAL_NOT_PENDING"),
    pytest.param(_t_proposal_stale, id="PROPOSAL_STALE"),
    pytest.param(_t_version_not_found, id="VERSION_NOT_FOUND"),
    pytest.param(_t_cap_reached, id="CAP_REACHED"),
]


@pytest.mark.parametrize("kind", ["local", "sqlite"])
@pytest.mark.parametrize("trigger", _CASES)
def test_error_code_maps_to_contract_shape(trigger, kind, monkeypatch, tmp_path_factory):
    """T044: each documented error code surfaces as ``{"ok": false, "error":
    <code>, ...}`` on the wrapped tool path (dual-backend)."""
    service, fn, kwargs, code = trigger(kind, monkeypatch, tmp_path_factory)
    data, is_err = _call(service, fn, **kwargs)
    assert data["ok"] is False
    assert data["error"] == code
    # A raised ServiceError is surfaced with isError=True and a message; the
    # CAP_REACHED path is a returned dict (isError False) but still ok:false.
    if code == "CAP_REACHED":
        assert is_err is False
    else:
        assert is_err is True
        assert "message" in data and data["message"]
