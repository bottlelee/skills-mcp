"""T006 — sqlite pragma + single-transaction rollback atomicity guard.

NFR-002 defense-guard matrix row: *sqlite ``BEGIN IMMEDIATE`` single-transaction
apply + WAL/``busy_timeout``* (verdict **Missing** at plan time). Locks in the
shipped defense so a regression turns the container gate red:

(a) pragma assertions on a fresh sqlite db — ``journal_mode == wal`` and
    ``busy_timeout`` set (sqlite.py connect-time PRAGMAs);
(b) an injected mid-transaction failure leaves **zero partial rows** across
    skills / versions / audit, and an in-flight sibling-status mutation rolls
    back with everything else.

Doubles as the SC-006 parity anchor per plan matrix action cell: US3 task T027
extends this family with service-level fault-injection end-state assertions
(incl. the audit store) on BOTH backends once D-02 lands; the dual-backend leg
below pins today's shipped zero-write-on-refusal behaviour in its safe config.

The pragma and rollback legs are sqlite-specific by the defense definition —
the local backend's atomicity story is per-file temp+``os.replace`` (locked by
test_review_regressions) plus, from T029 on, the staged-commit batch.
"""
from __future__ import annotations

import copy
import sqlite3

import pytest

from mcp_skills.service import ServiceError
from mcp_skills.store.sqlite import SQLiteBackend
from tests.helpers import build_skill_content, make_config, valid_skill_body


def _sqlite_backend(monkeypatch, tmp_path_factory):
    config = make_config(monkeypatch, tmp_path_factory, kind="sqlite")
    return SQLiteBackend(config), config


# --- (a) pragma assertions on a fresh db -----------------------------------

def test_sqlite_pragmas_wal_and_busy_timeout(monkeypatch, tmp_path_factory):
    """A freshly connected sqlite backend runs with WAL + busy_timeout set."""
    backend, _config = _sqlite_backend(monkeypatch, tmp_path_factory)
    conn = backend._conn()   # creates the db file + schema on first connect

    mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    assert str(mode).lower() == "wal", f"journal_mode regressed: {mode!r}"

    busy = conn.execute("PRAGMA busy_timeout").fetchone()[0]
    # The shipped value is 30000 ms; anything below it weakens the concurrency
    # defense (NFR-002) and must fail this guard. Raises stay green.
    assert busy >= 30000, f"busy_timeout weakened: {busy!r}"

    # WAL is persistent per database file — an independent connection observes
    # it too (proves the pragma landed on the db, not just one handle).
    other = sqlite3.connect(str(backend.db_path))
    try:
        assert str(other.execute("PRAGMA journal_mode").fetchone()[0]).lower() \
            == "wal"
    finally:
        other.close()


# --- (b) injected mid-transaction failure ⇒ zero partial rows --------------

def test_sqlite_transaction_rollback_leaves_zero_partial_rows(
        monkeypatch, tmp_path_factory):
    """Mid-block failure rolls back skills + versions + audit AND an in-flight
    sibling-status mutation — no torn batch is ever observable (T006b)."""
    backend, _config = _sqlite_backend(monkeypatch, tmp_path_factory)
    conn = backend._conn()

    # A committed sibling proposal whose status a naive apply would flip.
    conn.execute(
        "INSERT INTO proposals(id, status, created, expires, action, scope, "
        "skill_id, reason, session, base_sha256, content_sha256, content, "
        "diff, warnings_json, applied_at, target_scope) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ("p-sibling", "pending", "2026-01-01T00:00:00+00:00",
         "2026-01-02T00:00:00+00:00", "update", "global", "s", "r", "",
         "", "", "", "", "[]", None, None))

    with pytest.raises(RuntimeError, match="injected mid-apply failure"):
        with backend.transaction():
            conn.execute(
                "INSERT INTO skills(scope, skill_id, content, version,"
                " created, updated) VALUES(?,?,?,?,?,?)",
                ("global", "s", "c", 1, "x", "y"))
            conn.execute(
                "INSERT INTO versions(scope, skill_id, version, ts, action,"
                " reason, source, session, prev_sha256, content_sha256,"
                " content) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                ("global", "s", 1, "t", "update", "r", "agent", "", "", "",
                 "c"))
            conn.execute(
                "INSERT INTO audit(ts, op, action, proposal_id, scope,"
                " skill_id, new_version, reason, session, invalidated_json)"
                " VALUES(?,?,?,?,?,?,?,?,?,?)",
                ("t", "apply", "update", "p-sibling", "global", "s", 1, "r",
                 "", "[]"))
            conn.execute(
                "UPDATE proposals SET status='invalidated' WHERE id='p-sibling'")
            raise RuntimeError("injected mid-apply failure")

    assert conn.execute("SELECT COUNT(*) FROM skills").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM versions").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM audit").fetchone()[0] == 0
    status = conn.execute(
        "SELECT status FROM proposals WHERE id='p-sibling'").fetchone()[0]
    assert status == "pending", (
        f"sibling status not rolled back with the batch: {status!r}")


# --- dual-backend leg: refused apply writes nothing (shipped, safe config) --

def test_failed_apply_base_mismatch_writes_nothing(backend):
    """An apply whose base check fails leaves the whole store byte-identical.

    Dual-backend guard for today's shipped behaviour in the sibling-free
    configuration (the full fault-injection family incl. audit-store end-state
    assertions on both backends lands with T026/T027 per the SC-006 anchor).
    """
    config, service, kind = backend

    content = build_skill_content("s", "desc", [], valid_skill_body(),
                                  scope="global")
    p = service.propose(action="create", scope="global", skill_id="s",
                        content=content, reason="seed")
    assert p["ok"], p
    service.apply(p["proposal_id"], session="seed")

    # Propose an update against the current base …
    upd_content = build_skill_content("s", "desc v2", [], valid_skill_body(),
                                      scope="global")
    u = service.propose(action="update", scope="global", skill_id="s",
                        content=upd_content, reason="upd")
    assert u["ok"], u
    pid = u["proposal_id"]
    before_proposal = copy.deepcopy(service.get_proposal(pid))

    # … then move the stored base out from under it (concurrent-write proxy):
    mutated = build_skill_content("s", "desc v3 by other writer", [],
                                  valid_skill_body(), scope="global")
    service.backend.put_skill("global", "s", mutated, 2, "c", "u")
    skill_before = copy.deepcopy(service.backend.get_skill("global", "s"))
    history_before = list(service.backend.get_history("global", "s"))

    with pytest.raises(ServiceError) as ei:
        service.apply(pid, session="t")
    assert ei.value.code == "PROPOSAL_STALE"

    # Zero writes anywhere from the refused apply: skill byte-identical, no
    # history row, proposal record untouched, no audit row for this pid.
    skill_after = service.backend.get_skill("global", "s")
    assert skill_after.content == skill_before.content
    assert skill_after.version == skill_before.version
    assert list(service.backend.get_history("global", "s")) == history_before
    assert copy.deepcopy(service.get_proposal(pid)) == before_proposal

    # Backend-agnostic audit check: read the raw store surfaces directly.
    if kind == "local":
        import json
        from pathlib import Path
        audit_path = Path(config.home) / "audit.jsonl"
        lines = ([json.loads(l) for l in
                  audit_path.read_text(encoding="utf-8").splitlines()
                  if l.strip()] if audit_path.is_file() else [])
    else:
        conn = service.backend._conn()
        lines = [dict(r) for r in conn.execute(
            "SELECT * FROM audit WHERE proposal_id=?", (pid,))]
    assert not [r for r in lines if r.get("proposal_id") == pid], (
        f"refused apply wrote an audit row: {lines!r}")