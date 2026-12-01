"""T052 — FR-020 client change notifications (service layer, dual-backend).

FR-020 (design §4.3 / contracts/mcp-tools.md:87): after a successful write the
server emits ``notifications/resources/updated`` for the affected resource URIs.
The server layer derives those URIs from the ``changed_uris`` field the service
returns from :meth:`SkillsService.apply`, so the service is the backend-agnostic
source of truth for *which* resources changed.

These tests assert ``apply`` returns the correct ``changed_uris`` (skill + index
+ proposal) for every write action, for **both** backends — proving the
notification payload is identical across ``local`` and ``sqlite``.
"""
from __future__ import annotations

import pytest

from tests.helpers import build_skill_content


def _create(service, scope, slug, desc="A service skill", tags=("ops",)):
    content = build_skill_content(slug, desc, list(tags), scope=scope)
    prop = service.propose("create", scope, slug, content=content,
                           reason="seed")
    result = service.apply(prop["proposal_id"])
    return result, prop["proposal_id"]


def _assert_common_uris(result, proposal_id, scope, slug):
    """Every successful apply notifies the index and the proposal."""
    uris = result["changed_uris"]
    assert "skills://index" in uris
    assert f"skills://proposal/{proposal_id}" in uris
    assert f"skills://skill/{scope}/{slug}" in uris


def test_create_changed_uris(backend):
    _, service, _ = backend
    result, pid = _create(service, "global", "alpha")
    assert result["ok"] is True
    _assert_common_uris(result, pid, "global", "alpha")


def test_update_changed_uris(backend):
    _, service, _ = backend
    _create(service, "global", "alpha")
    content = build_skill_content("alpha", "Alpha v2", ["ops"], scope="global")
    prop = service.propose("update", "global", "alpha", content=content,
                           reason="bump")
    result = service.apply(prop["proposal_id"])
    assert result["ok"] is True
    _assert_common_uris(result, prop["proposal_id"], "global", "alpha")
    assert result["version"] == 2


def test_rollback_changed_uris(backend):
    _, service, _ = backend
    _create(service, "global", "alpha")
    content = build_skill_content("alpha", "Alpha v2", ["ops"], scope="global")
    service.apply(
        service.propose("update", "global", "alpha", content=content,
                        reason="bump")["proposal_id"])
    prop = service.propose("rollback", "global", "alpha", target_version=1,
                           reason="revert")
    result = service.apply(prop["proposal_id"])
    assert result["ok"] is True
    _assert_common_uris(result, prop["proposal_id"], "global", "alpha")


def test_delete_changed_uris(backend):
    _, service, _ = backend
    _create(service, "global", "alpha")
    prop = service.propose("delete", "global", "alpha", reason="retire")
    result = service.apply(prop["proposal_id"])
    assert result["ok"] is True
    # the skill URI is still notified (client must refresh and see it gone)
    _assert_common_uris(result, prop["proposal_id"], "global", "alpha")


def test_move_relocates_skill_uri_to_target_scope(backend):
    _, service, _ = backend
    _create(service, "global", "alpha")
    prop = service.propose("move", "global", "alpha", target_scope="project",
                           reason="promote")
    result = service.apply(prop["proposal_id"])
    assert result["ok"] is True
    uris = result["changed_uris"]
    assert "skills://index" in uris
    assert f"skills://proposal/{prop['proposal_id']}" in uris
    # relocated: target scope present, source scope absent
    assert "skills://skill/project/alpha" in uris
    assert "skills://skill/global/alpha" not in uris


def test_restore_changed_uris(backend):
    _, service, _ = backend
    _create(service, "global", "alpha")
    service.apply(
        service.propose("delete", "global", "alpha", reason="archive")
        ["proposal_id"])
    prop = service.propose("restore", "global", "alpha", reason="bring-back")
    result = service.apply(prop["proposal_id"])
    assert result["ok"] is True
    _assert_common_uris(result, prop["proposal_id"], "global", "alpha")
