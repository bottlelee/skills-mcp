"""US6 integration tests (T037–T040): maintain skills across their lifecycle.

Dual-backend. Covers the reversible lifecycle actions: rollback mints a new
version from prior content and preserves history (T037 / FR-013); delete is a
soft archive and restore re-creates the skill as a new version within the
retention window (T038 / FR-014); move changes the skill's scope frontmatter and
URI without minting a new version, and a present target slug is PROPOSAL_STALE
(T039 / FR-015); restoring past the retention window fails and a project-only
op against a disabled project scope fails SCOPE_DISABLED (T040).
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import pytest

from mcp_skills.config import load_config
from mcp_skills.service import SkillsService, ServiceError, utcnow, iso
from mcp_skills.store import make_backend
from mcp_skills.store.local import LocalFSBackend

from tests.helpers import build_skill_content, make_config, valid_skill_body


def _build(monkeypatch, tmp_path_factory, kind="local", **overrides):
    config = make_config(monkeypatch, tmp_path_factory, kind=kind, **overrides)
    return SkillsService(config, make_backend(config)), config


def _no_project(monkeypatch, tmp_path_factory, kind="local"):
    """A config with the project scope *disabled* (remove the project env vars)."""
    config = make_config(monkeypatch, tmp_path_factory, kind=kind)
    monkeypatch.delenv("MCP_SKILLS_PROJECT", raising=False)
    monkeypatch.delenv("MCP_SKILLS_PROJECT_SLUG", raising=False)
    config = load_config()
    return SkillsService(config, make_backend(config)), config


def _seed(service, scope, slug, description, tags, body=None):
    content = build_skill_content(slug, description, tags, body, scope=scope)
    p = service.propose(action="create", scope=scope, skill_id=slug, content=content, reason="seed")
    assert p["ok"], p
    return service.apply(p["proposal_id"], session="seed")


def split_current(service, scope, skill_id):
    """The current body of a skill (server-owned frontmatter stripped)."""
    from mcp_skills.store.skill import split_markdown
    return split_markdown(service._read_skill(scope, skill_id)).body.lstrip("\n")


def _age_archive(service, scope, days):
    """Force an archive past its retention window so GC expires it.

    The two backends age archives by different fields (data-model §4): local uses
    the archived skill's ``updated`` frontmatter; sqlite uses the ``archived`` row's
    ``created_at``. The local rewrite keeps the quoted YAML timestamp format
    ``build_canonical`` emits so the frontmatter stays a parsed string.
    """
    backend = service.backend
    stamp = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    if isinstance(backend, LocalFSBackend):
        from pathlib import Path
        adir = Path(backend.scope_root(scope)) / "archive"
        if not adir.is_dir():
            return
        for d in adir.iterdir():
            sm = d / "skill.md"
            if sm.is_file():
                # Re-emit ``updated`` with a *terminated* quoted timestamp so
                # YAML still parses the frontmatter: the archive stays a valid,
                # listable document whose age (not corruption) triggers GC.
                sm.write_text(re.sub(r"(?m)^updated: .*",
                                     f"updated: '{stamp}'",
                                     sm.read_text(encoding="utf-8")),
                              encoding="utf-8")
    else:
        backend._conn().execute("UPDATE archived SET created_at = ?", (stamp,))
        backend._conn().commit()


def test_rollback_mints_new_version_preserving_history(backend):
    """T037: propose(rollback)→apply mints a NEW version (v3) from the target
    version's content and keeps the existing history timeline (FR-013)."""
    _, service, _ = backend
    _seed(service, "global", "svc", "A service skill", ["ops"])          # v1
    v1_body = split_current(service, "global", "svc")
    up = service.propose(action="update", scope="global", skill_id="svc",
                         content=build_skill_content("svc", "A service skill v2", ["ops"], valid_skill_body(), scope="global"),
                         reason="improve")
    service.apply(up["proposal_id"], session="s")                       # v2

    rb = service.propose(action="rollback", scope="global", skill_id="svc",
                         reason="undo v2", target_version=1)
    assert rb["ok"], rb
    applied = service.apply(rb["proposal_id"], session="s")             # v3

    assert applied["version"] == 3
    # the new version's body is the target (v1) body, fm rewritten to v3
    assert split_current(service, "global", "svc") == v1_body
    # history preserved and extended with a rollback entry
    hist = service._history("global", "svc")
    actions = {(h["version"], h["action"]) for h in hist}
    assert (1, "create") in actions and (2, "update") in actions and (3, "rollback") in actions


def test_delete_is_soft_archive_and_restore_recreates(backend):
    """T038: propose(delete)→apply soft-deletes via archive; propose(restore)→apply
    re-creates it as a new version within the retention window (FR-014)."""
    _, service, _ = backend
    _seed(service, "global", "svc", "A service skill", ["ops"])          # v1
    v1_body = split_current(service, "global", "svc")

    pd = service.propose(action="delete", scope="global", skill_id="svc", reason="retire")
    assert pd["ok"], pd
    deleted = service.apply(pd["proposal_id"], session="s")
    assert deleted["ok"] is True and deleted["version"] is None

    # gone from active, present in the archive
    assert service.backend.get_skill("global", "svc") is None
    archives = service.backend.list_archives("global")
    assert archives and any(a["slug"] == "svc" for a in archives)

    pr = service.propose(action="restore", scope="global", skill_id="svc", reason="bring back")
    assert pr["ok"], pr
    restored = service.apply(pr["proposal_id"], session="s")
    assert restored["ok"] is True
    assert service.backend.get_skill("global", "svc") is not None
    # re-created as a NEW version (v2) — the archive version (v1) is not overwritten
    assert split_current(service, "global", "svc") == v1_body
    # history replayed from the archive (its prior create entry survives)
    hist = service._history("global", "svc")
    assert any(h["action"] == "create" and h["version"] == 1 for h in hist)


def test_move_changes_scope_and_uri_without_new_version(backend):
    """T039a: propose(move)→apply rewrites the scope frontmatter (URI changes)
    and mints no new version (FR-015)."""
    _, service, _ = backend
    _seed(service, "project", "svc", "A project skill", ["ops"])

    pm = service.propose(action="move", scope="project", skill_id="svc",
                         target_scope="global", reason="promote")
    assert pm["ok"], pm
    moved = service.apply(pm["proposal_id"], session="s")
    assert moved["ok"] is True and moved["version"] is None

    # gone from project, present in global with scope frontmatter rewritten
    assert service.backend.get_skill("project", "svc") is None
    g = service.backend.get_skill("global", "svc")
    assert g is not None
    assert "scope: global" in g.content

    # index URI now points at global, not project
    idx = service.index_markdown()
    assert "skills://skill/global/svc" in idx
    assert "skills://skill/project/svc" not in idx


def test_move_to_present_slug_is_stale(backend):
    """T039b: moving a skill into a scope whose slug already exists fails
    PROPOSAL_STALE."""
    _, service, _ = backend
    _seed(service, "global", "svc", "A global skill", ["ops"])
    _seed(service, "project", "svc", "A project skill", ["ops"])

    with pytest.raises(ServiceError) as ei:
        service.propose(action="move", scope="project", skill_id="svc",
                        target_scope="global", reason="dup")
    assert ei.value.code == "PROPOSAL_STALE"


def test_restore_past_retention_window_fails(backend):
    """T040a: an archive past its retention window is GC'd and can no longer be
    restored (PROPOSAL_NOT_FOUND)."""
    _, service, _ = backend
    _seed(service, "global", "svc", "A service skill", ["ops"])
    pd = service.propose(action="delete", scope="global", skill_id="svc", reason="retire")
    service.apply(pd["proposal_id"], session="s")
    assert service.backend.list_archives("global")

    # age beyond archive_keep_days (default 180) and force GC
    _age_archive(service, "global", 200)
    service.backend.gc_expired_archives(service.config.archive_keep_days, iso(utcnow()))
    assert service.backend.list_archives("global") == []

    with pytest.raises(ServiceError) as ei:
        service.propose(action="restore", scope="global", skill_id="svc", reason="back")
    assert ei.value.code == "PROPOSAL_NOT_FOUND"


@pytest.mark.parametrize("kind", ["local", "sqlite"])
def test_move_to_disabled_project_scope_fails(kind, monkeypatch, tmp_path_factory):
    """T040b: a project-scope-only operation against a disabled project scope
    fails SCOPE_DISABLED (evidence the gate rejects it before touching storage)."""
    service, _ = _no_project(monkeypatch, tmp_path_factory, kind=kind)
    _seed(service, "global", "svc", "A global skill", ["ops"])

    with pytest.raises(ServiceError) as ei:
        service.propose(action="move", scope="global", skill_id="svc",
                        target_scope="project", reason="demote")
    assert ei.value.code == "SCOPE_DISABLED"
