"""Cross-cutting integration tests (T043): GC / retention.

Dual-backend. Covers the three data-model.md retention behaviours:

* ``history`` (version snapshots) FIFO-prunes beyond ``MCP_SKILLS_HISTORY_LIMIT``
  (default 10) *and* writes an audit entry per prune (data-model.md ``Version``).
* terminal proposals GC after ``MCP_SKILLS_PROPOSAL_KEEP_DAYS`` (data-model.md
  ``Proposal`` GC).
* archives GC after ``MCP_SKILLS_ARCHIVE_KEEP_DAYS`` (data-model.md ``Archive``).

Routed follow-up pinned here (T021/T023 implement records, orchestrator routing —
rationale recorded in the tasks.md T024 implement record): the shipped retention
defaults flipped to ``0``/unlimited, so a default-reading GC call no longer prunes
anything. The two legacy GC legs below therefore pin EXPLICIT positive operator
values via env (the ``make_config`` pattern from the positive-knob leg of
tests/integration/test_retention_defaults_gc.py), making both tests
default-independent by construction; their stale "(default 14)/(default 30)"
docstring/comment claims are refreshed in the same change. Neither test is a
`depends_on` seed site, so §SC-002 Legacy-Test Register stays untouched.
The ARCHIVE and history-limit legs are untouched (frozen 180 default / unaffected knob).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from mcp_skills.service import SkillsService, utcnow, iso
from mcp_skills.store import make_backend
from mcp_skills.store.local import LocalFSBackend

from tests.helpers import build_skill_content, make_config


def _seed(service, scope, slug, description="A service skill", tags=None):
    content = build_skill_content(slug, description, tags or ["ops"], scope=scope)
    p = service.propose(action="create", scope=scope, skill_id=slug,
                        content=content, reason="seed")
    assert p["ok"], p
    return service.apply(p["proposal_id"], session="seed")


def _audit_ops(service, scope):
    backend = service.backend
    if getattr(backend, "scope_root", None):
        path = backend.scope_root(scope) / "audit.jsonl"
        if not path.is_file():
            return []
        return [json.loads(l).get("op") for l in path.read_text().splitlines()
                if l.strip()]
    return [r[0] for r in backend._conn().execute(
        "SELECT op FROM audit WHERE scope=? ORDER BY rowid", (scope,)).fetchall()]


def _version_count(service, scope, skill_id):
    backend = service.backend
    if isinstance(backend, LocalFSBackend):
        from pathlib import Path
        vdir = Path(backend.scope_root(scope)) / "skills" / skill_id / "versions"
        if not vdir.is_dir():
            return 0
        return len([p for p in vdir.glob("v*.md")])
    return backend._conn().execute(
        "SELECT COUNT(*) FROM versions WHERE scope=? AND skill_id=?",
        (scope, skill_id)).fetchone()[0]


def _age_proposal(service, proposal_id, days):
    """Rewrite a proposal's ``created`` ``days`` into the past so GC expires it."""
    backend = service.backend
    stamp = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    if isinstance(backend, LocalFSBackend):
        from pathlib import Path
        for root in (backend.home, backend.project):
            if root is None:
                continue
            path = Path(root) / "proposals" / f"{proposal_id}.json"
            if path.is_file():
                data = json.loads(path.read_text(encoding="utf-8"))
                data["created"] = stamp
                path.write_text(json.dumps(data), encoding="utf-8")
                return
    else:
        backend._conn().execute(
            "UPDATE proposals SET created = ? WHERE id = ?",
            (stamp, proposal_id))
        backend._conn().commit()


def test_version_fifo_prune_writes_audit(backend):
    """T043a: bumping a skill past ``history_limit`` (default 10) keeps exactly
    the newest 10 snapshots and writes one audit ``prune`` entry per eviction."""
    _, service, _ = backend
    limit = service.config.history_limit
    assert limit == 10

    _seed(service, "global", "svc")                       # v1
    for n in range(2, limit + 4):                         # ...→ v13 (3 over)
        up = service.propose(action="update", scope="global", skill_id="svc",
                             content=build_skill_content(
                                 "svc", f"A service skill v{n}", ["ops"],
                                 scope="global"),
                             reason=f"bump {n}")
        assert up["ok"], up
        service.apply(up["proposal_id"], session="s")

    assert _version_count(service, "global", "svc") == limit
    ops = _audit_ops(service, "global")
    assert ops.count("prune") == 3, ops
    # the prune audit entries carry the scope/skill/over-retained detail
    prune_entries = [o for o in ops if o == "prune"]
    assert prune_entries


def test_terminal_proposals_gc_after_keep_days(backend, monkeypatch, tmp_path_factory):
    """T043b: terminal (non-pending) proposals older than the configured
    ``proposal_keep_days`` are removed by ``gc_expired_proposals``; pending ones
    survive.

    Default-independent pinning (routed follow-up of the T021/T023 records — see
    module docstring): after the shipped defaults flipped to 0/unlimited, a
    default-reading GC call prunes nothing, so this legacy test pins an explicit
    positive operator value (14 days) via env using the T021 positive-knob pattern
    instead of leaning on whatever the default happens to be.
    """
    kind = backend[2]  # dual-backend parametrization rides conftest::backend
    config = make_config(monkeypatch, tmp_path_factory, kind=kind,
                         MCP_SKILLS_PROPOSAL_KEEP_DAYS="14")
    service = SkillsService(config, make_backend(config))
    scope = "global"

    # Knob preserved: the explicit positive env value reaches config verbatim.
    assert config.proposal_keep_days == 14

    # three applied (terminal) proposals
    pids = []
    _seed(service, scope, "svc")
    for n in range(2, 5):
        up = service.propose(action="update", scope=scope, skill_id="svc",
                             content=build_skill_content(
                                 "svc", f"A service skill v{n}", ["ops"],
                                 scope=scope),
                             reason=f"bump {n}")
        service.apply(up["proposal_id"], session="s")
        pids.append(up["proposal_id"])

    # age them past the pinned positive knob (20 > 14 — cutoff semantics)
    for pid in pids:
        _age_proposal(service, pid, 20)

    removed = service.backend.gc_expired_proposals(
        config.proposal_keep_days, iso(utcnow()))
    assert removed == len(pids)
    for pid in pids:
        assert service.get_proposal(pid) is None


def test_archive_gc_after_keep_days(backend):
    """T043c: an archive older than ``archive_keep_days`` is removed by
    ``gc_expired_archives`` (returns the count removed)."""
    _, service, _ = backend
    scope = "global"

    # archive one skill (old) and keep another active (fresh)
    _seed(service, scope, "old", "Old skill")
    pd = service.propose(action="delete", scope=scope, skill_id="old",
                         reason="retire old")
    service.apply(pd["proposal_id"], session="s")

    _seed(service, scope, "fresh", "Fresh skill")

    # age only the archive beyond archive_keep_days (default 180)
    _age_archive(service, scope, 200)

    removed = service.backend.gc_expired_archives(
        service.config.archive_keep_days, iso(utcnow()))
    assert removed == 1
    assert service.backend.list_archives(scope) == []


def test_audit_gc_after_keep_days(backend, monkeypatch, tmp_path_factory):
    """T043d (boxer #2): audit records older than the configured ``audit_keep_days``
    are pruned by ``gc_expired_audit``; fresh ones survive. This is the retention
    the audit trail previously lacked (unbounded growth DoS).

    Default-independent pinning (routed follow-up of the T021/T023 records — see
    module docstring): after the shipped defaults flipped to 0/unlimited, a
    default-reading GC call prunes nothing, so this legacy test pins an explicit
    positive operator value (30 days) via env using the T021 positive-knob pattern
    instead of leaning on whatever the default happens to be.
    """
    kind = backend[2]  # dual-backend parametrization rides conftest::backend
    config = make_config(monkeypatch, tmp_path_factory, kind=kind,
                         MCP_SKILLS_AUDIT_KEEP_DAYS="30")
    service = SkillsService(config, make_backend(config))
    scope = "global"

    # Knob preserved: the explicit positive env value reaches config verbatim.
    assert config.audit_keep_days == 30

    # one applied proposal => one audit entry
    _seed(service, scope, "svc")
    assert len(_audit_ops(service, scope)) == 1

    # backdate the audit rows past the pinned positive knob (40 > 30)
    backend = service.backend
    stamp = (datetime.now(timezone.utc) - timedelta(days=40)).isoformat()
    if isinstance(backend, LocalFSBackend):
        from pathlib import Path
        path = Path(backend.scope_root(scope)) / "audit.jsonl"
        rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
        for r in rows:
            r["ts"] = stamp
        path.write_text("".join(json.dumps(r) + "\n" for r in rows),
                        encoding="utf-8")
    else:
        backend._conn().execute("UPDATE audit SET ts = ?", (stamp,))
        backend._conn().commit()

    removed = service.backend.gc_expired_audit(
        config.audit_keep_days, iso(utcnow()))
    assert removed == 1
    assert _audit_ops(service, scope) == []


def test_audit_gc_keep_zero_never_prunes(backend):
    """A keep of 0 means 'keep forever' (consistent with the other GC knobs)."""
    _, service, _ = backend
    scope = "global"
    _seed(service, scope, "svc")
    removed = service.backend.gc_expired_audit(
        0, iso(utcnow()))
    assert removed == 0
    assert len(_audit_ops(service, scope)) == 1   # nothing pruned


# --- module-local helpers reused across the gc tests ----------------------

def _age_archive(service, scope, days):
    """Force an archive past its retention window (borrowed from US6)."""
    from pathlib import Path
    import re
    backend = service.backend
    stamp = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    if isinstance(backend, LocalFSBackend):
        adir = Path(backend.scope_root(scope)) / "archive"
        if not adir.is_dir():
            return
        for d in adir.iterdir():
            sm = d / "skill.md"
            if sm.is_file():
                # Re-emit the ``updated`` frontmatter with a *terminated*
                # quoted timestamp so YAML still parses the frontmatter; the
                # archived skill must remain a valid, listable document whose
                # age (not corruption) triggers GC.
                sm.write_text(re.sub(r"(?m)^updated: .*",
                                     f"updated: '{stamp}'",
                                     sm.read_text(encoding="utf-8")),
                              encoding="utf-8")
    else:
        backend._conn().execute("UPDATE archived SET created_at = ?", (stamp,))
        backend._conn().commit()
