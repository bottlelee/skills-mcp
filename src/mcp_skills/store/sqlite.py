"""SQLite StoreBackend (design §3.8).

Single file + WAL, multi-read / single-writer. Connections are per-thread
(``threading.local``) because the SDK dispatches sync handlers to worker threads
and async handlers on the event-loop thread (design review E2). Writes are
serialized per connection; ``busy_timeout`` + WAL cover cross-connection
contention.

Content is stored as plain TEXT (canonical markdown / JSON blobs) so the whole
store can be exported as markdown (design §3.8 / review C4).
"""
from __future__ import annotations

from contextlib import contextmanager

import json
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .base import SkillRow, StoreBackend
from .skill import split_markdown

# FR-009 grace window G — contracts/proposal-lifecycle-contracts.md §2 notation:
# "grace window G = 7 days"; binding formula (§2 row 1): mark a `pending`
# proposal `expired` ⟺ `now > expires + G`. P-D frozen ruling: the arithmetic
# is BINDING, not to be re-litigated from FR-009/US4-s2 wording. Strict
# inequality — grace-boundary EQUALITY marks nothing (T033 t3a pin). Frozen
# contract constant, deliberately NOT a config knob. Kept in lockstep with the
# local.py counterpart (NFR-004 observable parity; independent modules).
_GC_GRACE_DAYS = 7


def _proposal_expires_or_none(value: object) -> datetime | None:
    """Parse a persisted ``expires`` stamp for FR-009 GC marking.

    Returns an aware datetime or ``None``; ``None`` (missing / non-string /
    malformed) means the record must NOT be marked — without evidence of a
    past-boundary expiry, lifecycle §2 row 2's "never reclaim early" bias wins
    (conservative skip). A parseable-but-naive stamp reads as UTC, matching
    this codebase's stored-timestamp convention; every shipped writer emits
    aware ISO-8601 UTC via ``service.iso()`` anyway. Kept semantically
    identical to local.py's counterpart — NFR-004: the FR-009 marking predicate
    is observably identical on both backends (independent modules, deliberately
    duplicated rather than shared).
    """
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


_SCHEMA = """
CREATE TABLE IF NOT EXISTS skills (
    scope TEXT, skill_id TEXT, content TEXT, version INTEGER,
    created TEXT, updated TEXT,
    PRIMARY KEY(scope, skill_id)
);
CREATE TABLE IF NOT EXISTS versions (
    scope TEXT, skill_id TEXT, version INTEGER, ts TEXT, action TEXT,
    reason TEXT, source TEXT, session TEXT, prev_sha256 TEXT,
    content_sha256 TEXT, content TEXT,
    PRIMARY KEY(scope, skill_id, version)
);
CREATE TABLE IF NOT EXISTS runs (
    scope TEXT, skill_id TEXT, ts TEXT, outcome TEXT, notes TEXT, session TEXT
);
CREATE TABLE IF NOT EXISTS proposals (
    id TEXT PRIMARY KEY, status TEXT, created TEXT, expires TEXT, action TEXT,
    scope TEXT, skill_id TEXT, reason TEXT, session TEXT, base_sha256 TEXT,
    content_sha256 TEXT, content TEXT, diff TEXT, warnings_json TEXT,
    applied_at TEXT, target_scope TEXT, extra_json TEXT
);
CREATE TABLE IF NOT EXISTS audit (
    ts TEXT, op TEXT, action TEXT, proposal_id TEXT, scope TEXT, skill_id TEXT,
    new_version INTEGER, reason TEXT, session TEXT, invalidated_json TEXT
);
CREATE TABLE IF NOT EXISTS archived (
    scope TEXT, key TEXT, skill_id TEXT, created_at TEXT, content TEXT,
    version INTEGER, created TEXT, updated TEXT,
    history_json TEXT, runs_json TEXT, versions_json TEXT,
    PRIMARY KEY(scope, key)
);
"""


def _ensure_archived_digest_column(conn: sqlite3.Connection) -> None:
    """FR-015/T043 additive archive-digest column — guarded connect-time migration.

    data-model.md §5 digest-addition row: ``archived.content_sha256`` is an
    **additive nullable column** applied via "PRAGMA table_info check → ALTER
    TABLE ADD COLUMN", because "CREATE TABLE IF NOT EXISTS will not retrofit
    existing dbs". The ``_SCHEMA`` above stays byte-faithful to the pre-feature
    shape; this migration runs on EVERY connect so fresh and legacy schemas
    converge through one code path.

    Idempotent + guarded: column present ⇒ no-op (repeated connects never
    re-run ALTER). Non-destructive per Constitution III: additive only, zero
    data rewrite — rows created before this feature keep NULL here, which is
    the native "legacy archives lack it" shape whose A6 proceed-with-warning
    semantics are T044 step 4's business (never refused for absence alone).
    """
    cur = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='archived'")
    if cur.fetchone() is None:
        return   # no archived table yet — nothing to migrate at this point
    cols = [r[1] for r in conn.execute("PRAGMA table_info(archived)")]
    if "content_sha256" in cols:
        return   # guarded no-op on every later connect
    try:
        conn.execute("ALTER TABLE archived ADD COLUMN content_sha256 TEXT")
    except sqlite3.OperationalError as exc:
        # A second process may have raced us here (shared center db) and SQLite
        # has no ``ADD COLUMN IF NOT EXISTS`` — the duplicate-column error is
        # then a benign concurrent-success signal; anything else must surface.
        if "duplicate column" not in str(exc).lower():
            raise


class SQLiteBackend(StoreBackend):
    def __init__(self, config):
        self.config = config
        self.db_path = Path(config.data)
        self._local = threading.local()
        self._conn_lock = threading.Lock()

    # --- connection -----------------------------------------------------
    def _conn(self) -> sqlite3.Connection:
        db = str(self.db_path)
        conn = getattr(self._local, "conn", None)
        if conn is None or getattr(self._local, "db", None) != db:
            with self._conn_lock:
                conn = getattr(self._local, "conn", None)
                if conn is None or getattr(self._local, "db", None) != db:
                    self.db_path.parent.mkdir(parents=True, exist_ok=True)
                    conn = sqlite3.connect(db, timeout=30)
                    conn.isolation_level = None   # autocommit: we manage txns
                    conn.row_factory = sqlite3.Row
                    conn.execute("PRAGMA journal_mode=WAL")
                    conn.execute("PRAGMA busy_timeout=30000")
                    conn.execute("PRAGMA foreign_keys=ON")
                    cur = conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'")
                    if not cur.fetchone():
                        conn.executescript(_SCHEMA)
                    # FR-015/T043 guarded connect-time migration — runs for BOTH
                    # fresh and legacy schemas (CREATE IF NOT EXISTS above will
                    # not retrofit existing dbs); idempotent per its docstring.
                    _ensure_archived_digest_column(conn)
                    conn.commit()
                    self._local.conn = conn
                    self._local.db = db
        return conn

    # --- locking --------------------------------------------------------
    @contextmanager
    def skill_write_lock(self, scope: str, skill_id: str):
        # Writes are serialised by the apply transaction (see ``transaction``)
        # plus per-connection busy_timeout + WAL; the lock is a documented
        # no-op so the interface matches local.
        yield None

    @contextmanager
    def scope_write_lock(self, scope: str):
        yield None

    @contextmanager
    def transaction(self):
        """One DB transaction for a whole ``apply`` (T-1 / T-7).

        ``isolation_level=None`` (autocommit, set in ``_conn``) means Python no
        longer opens implicit transactions; every statement is its own
        transaction by default and this block wraps an entire apply in a single
        ``BEGIN IMMEDIATE`` so concurrent writers serialise (only one WAL writer
        at a time) and ``put_skill`` + ``append_history`` + ``append_audit`` land
        together or roll back together. The write helpers commit only when not
        inside the block (see ``_commit``).
        """
        conn = self._conn()
        conn.execute("BEGIN IMMEDIATE")
        self._local.in_txn = True
        try:
            yield conn
        except BaseException:
            conn.rollback()
            self._local.in_txn = False
            raise
        conn.commit()
        self._local.in_txn = False

    def _commit(self, conn) -> None:
        """Commit unless we are inside a ``transaction()`` block."""
        if not getattr(self._local, "in_txn", False):
            conn.commit()

    # --- helpers --------------------------------------------------------
    def _row_to_skill(self, row: sqlite3.Row) -> SkillRow:
        return SkillRow(
            scope=row["scope"], skill_id=row["skill_id"],
            version=row["version"], created=row["created"],
            updated=row["updated"], description="", content=row["content"],
        )

    # --- read -----------------------------------------------------------
    def list_skill_ids(self, scope: str) -> list[str]:
        cur = self._conn().execute(
            "SELECT skill_id FROM skills WHERE scope=? ORDER BY skill_id", (scope,))
        return [r["skill_id"] for r in cur.fetchall()]

    def get_skill(self, scope: str, skill_id: str) -> SkillRow | None:
        row = self._conn().execute(
            "SELECT * FROM skills WHERE scope=? AND skill_id=?",
            (scope, skill_id)).fetchone()
        if row is None:
            return None
        s = self._row_to_skill(row)
        fm = split_markdown(s.content).frontmatter
        s.description = fm.get("description", "")
        return s

    def get_run_stats(self, scope: str, skill_id: str) -> dict:
        cur = self._conn().execute(
            "SELECT outcome, ts FROM runs WHERE scope=? AND skill_id=?",
            (scope, skill_id))
        rows = cur.fetchall()
        stats = {"total": 0, "success": 0, "failure": 0, "partial": 0,
                 "last_run": None}
        for r in rows:
            stats["total"] += 1
            o = r["outcome"]
            if o in ("success", "failure", "partial"):
                stats[o] += 1
            if stats["last_run"] is None or (r["ts"] or "") > stats["last_run"]:
                stats["last_run"] = r["ts"]
        return stats

    def get_version(self, scope: str, skill_id: str, version: int) -> str | None:
        row = self._conn().execute(
            "SELECT content FROM versions WHERE scope=? AND skill_id=? AND version=?",
            (scope, skill_id, version)).fetchone()
        return row["content"] if row else None

    def get_history(self, scope: str, skill_id: str) -> list[dict]:
        cur = self._conn().execute(
            "SELECT ts, action, reason, source, session, version, "
            "prev_sha256, content_sha256 FROM versions "
            "WHERE scope=? AND skill_id=? ORDER BY version ASC",
            (scope, skill_id))
        return [dict(r) for r in cur.fetchall()]

    def get_recent_runs(self, scope: str, skill_id: str, n: int) -> list[dict]:
        if n <= 0:
            return []
        rows = self._conn().execute(
            "SELECT ts, outcome, notes, session FROM runs "
            "WHERE scope=? AND skill_id=? ORDER BY rowid DESC LIMIT ?",
            (scope, skill_id, n)).fetchall()
        return [dict(r) for r in reversed(rows)]

    def get_proposal(self, proposal_id: str) -> dict | None:
        row = self._conn().execute(
            "SELECT * FROM proposals WHERE id=?", (proposal_id,)).fetchone()
        return self._row_to_proposal(row)

    def list_proposals(self, scope: str | None = None) -> list[dict]:
        if scope is None:
            cur = self._conn().execute(
                "SELECT * FROM proposals ORDER BY created ASC")
        else:
            cur = self._conn().execute(
                "SELECT * FROM proposals WHERE scope=? ORDER BY created ASC",
                (scope,))
        return [self._row_to_proposal(r) for r in cur.fetchall()]

    def _row_to_proposal(self, row: sqlite3.Row | None) -> dict | None:
        if row is None:
            return None
        row_dict = {
            "id": row["id"], "status": row["status"], "created": row["created"],
            "expires": row["expires"], "action": row["action"],
            "scope": row["scope"], "skill_id": row["skill_id"],
            "reason": row["reason"], "session": row["session"],
            "base_sha256": row["base_sha256"], "content_sha256": row["content_sha256"],
            "content": row["content"], "diff": row["diff"],
            "warnings": json.loads(row["warnings_json"] or "[]"),
            "applied_at": row["applied_at"], "target_scope": row["target_scope"],
        }
        extra = json.loads(row["extra_json"] or "{}")
        if extra:
            row_dict.update(extra)
        return row_dict

    def list_archives(self, scope: str) -> list[dict]:
        cur = self._conn().execute(
            "SELECT key, skill_id, created_at FROM archived WHERE scope=? "
            "ORDER BY created_at ASC", (scope,))
        return [{"key": r["key"], "slug": r["skill_id"], "scope": scope,
                 "archived_at": r["created_at"]} for r in cur.fetchall()]

    def get_archive(self, scope: str, key: str) -> dict | None:
        row = self._conn().execute(
            "SELECT * FROM archived WHERE scope=? AND key=?", (scope, key)).fetchone()
        if row is None:
            return None
        return {"key": key, "scope": scope, "content": row["content"]}

    def get_archive_digest(self, scope: str, key: str) -> str | None:
        """Additive digest side-read for D-05/T044 step 4 (contract in base.py).

        Selects ``archived.content_sha256`` — the column T043's guarded connect-time
        migration guarantees on EVERY connection (:meth:`_conn` runs it before any
        handle is returned, so no legacy-db window exists here; exposure to a missing
        table is exactly :meth:`get_archive`'s pre-existing class — prepare calls that
        first, so this read adds no new failure mode). Row absent ⇒ ``None``; NULL (the
        native legacy shape) or a non-string/empty value ⇒ ``None`` as well = "no usable
        recorded digest", which §5 step 4 / A6 route to proceed-with-warning and never
        to refusal. Read-only SELECT on the per-thread connection — zero new lock
        acquisitions (WAL readers do not block the apply writer); the restore write
        path below stays untouched this round (T045's unification surface)."""
        row = self._conn().execute(
            "SELECT content_sha256 FROM archived WHERE scope=? AND key=?",
            (scope, key)).fetchone()
        if row is None:
            return None
        value = row["content_sha256"]
        return value if isinstance(value, str) and value else None

    def count_active(self, scope: str) -> int:
        row = self._conn().execute(
            "SELECT COUNT(*) AS n FROM skills WHERE scope=?", (scope,)).fetchone()
        return row["n"]

    # --- write ----------------------------------------------------------
    def remove_skill(self, scope: str, skill_id: str) -> None:
        """Drop a skill (and its versions/runs) from one scope. Used by move to
        empty the source scope after writing the target."""
        conn = self._conn()
        for table in ("skills", "versions", "runs"):
            conn.execute(
                f"DELETE FROM {table} WHERE scope=? AND skill_id=?",
                (scope, skill_id))
        self._commit(conn)

    def materialize_index(self, scope: str, markdown: str) -> None:
        """SQLite computes the index on read; there is nothing to persist."""
        return

    def put_skill(self, scope: str, skill_id: str, content: str,
                  version: int, created: str, updated: str) -> None:
        """Write the current skill content. Version *metadata* is recorded by
        :meth:`append_history` (called right after by the service), so we only
        touch the ``skills`` table here to avoid a duplicate versions row."""
        conn = self._conn()
        conn.execute(
            "INSERT INTO skills(scope, skill_id, content, version, created, updated) "
            "VALUES(?,?,?,?,?,?) ON CONFLICT(scope, skill_id) DO UPDATE SET "
            "content=excluded.content, version=excluded.version, "
            "created=excluded.created, updated=excluded.updated",
            (scope, skill_id, content, version, created, updated))
        self._prune_versions(conn, scope, skill_id, self.config.history_limit)
        self._commit(conn)

    def append_history(self, scope: str, skill_id: str, record: dict) -> None:
        conn = self._conn()
        conn.execute(
            "INSERT INTO versions(scope, skill_id, version, ts, action, reason, "
            "source, session, prev_sha256, content_sha256, content) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (scope, skill_id, record["version"], record.get("ts", ""),
             record.get("action", ""), record.get("reason", ""),
             record.get("source", "agent"), record.get("session", ""),
             record.get("prev_sha256", ""), record.get("content_sha256", ""),
             record.get("content", "")))
        self._prune_versions(conn, scope, skill_id, self.config.history_limit)
        self._commit(conn)

    def _prune_versions(self, conn, scope, skill_id, limit):
        if limit <= 0:
            return
        pruned_rows = conn.execute(
            "SELECT version FROM versions WHERE scope=? AND skill_id=? AND rowid NOT IN "
            "(SELECT rowid FROM versions WHERE scope=? AND skill_id=? "
            "ORDER BY version DESC LIMIT ?)",
            (scope, skill_id, scope, skill_id, limit)).fetchall()
        conn.execute(
            "DELETE FROM versions WHERE scope=? AND skill_id=? AND rowid NOT IN "
            "(SELECT rowid FROM versions WHERE scope=? AND skill_id=? "
            "ORDER BY version DESC LIMIT ?)",
            (scope, skill_id, scope, skill_id, limit))
        if pruned_rows:
            pruned_vers = [r["version"] for r in pruned_rows]
            self.append_audit([{
                "ts": datetime.now(timezone.utc).isoformat(), "op": "prune",
                "action": "prune", "proposal_id": None, "scope": scope,
                "skill_id": skill_id, "new_version": None,
                "reason": f"FIFO prune versions {pruned_vers}",
                "session": "", "invalidated": [],
            }])

    def append_run(self, scope: str, skill_id: str, record: dict) -> None:
        conn = self._conn()
        conn.execute(
            "INSERT INTO runs(scope, skill_id, ts, outcome, notes, session) "
            "VALUES(?,?,?,?,?,?)",
            (scope, skill_id, record.get("ts", ""), record.get("outcome", ""),
             record.get("notes", ""), record.get("session", "")))
        self._prune_runs(conn, scope, skill_id, self.config.runs_limit)
        self._commit(conn)

    def _prune_runs(self, conn, scope, skill_id, limit):
        if limit <= 0:
            return
        conn.execute(
            "DELETE FROM runs WHERE scope=? AND skill_id=? AND rowid NOT IN "
            "(SELECT rowid FROM runs WHERE scope=? AND skill_id=? "
            "ORDER BY rowid DESC LIMIT ?)",
            (scope, skill_id, scope, skill_id, limit))

    def create_proposal(self, proposal: dict) -> None:
        known = {"id", "status", "created", "expires", "action", "scope",
                 "skill_id", "reason", "session", "base_sha256", "content_sha256",
                 "content", "diff", "warnings", "applied_at", "target_scope"}
        extra = {k: v for k, v in proposal.items() if k not in known}
        self._conn().execute(
            "INSERT INTO proposals(id, status, created, expires, action, scope, "
            "skill_id, reason, session, base_sha256, content_sha256, content, "
            "diff, warnings_json, applied_at, target_scope, extra_json) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (proposal["id"], proposal["status"], proposal["created"],
             proposal["expires"], proposal["action"], proposal["scope"],
             proposal["skill_id"], proposal["reason"], proposal["session"],
             proposal["base_sha256"], proposal["content_sha256"], proposal["content"],
             proposal["diff"], json.dumps(proposal.get("warnings", [])),
             proposal.get("applied_at"), proposal.get("target_scope"),
             json.dumps(extra, ensure_ascii=False) if extra else None))
        self._commit(self._conn())

    def set_proposal_status(self, proposal_id: str, status: str, **extra) -> None:
        conn = self._conn()
        # Whitelist column names so the dynamic SET clause cannot target an
        # arbitrary column (T-10). Free-form data always goes to extra_json.
        allowed = {"status", "applied_at", "target_scope", "expires"}
        updates = {k: v for k, v in extra.items()
                   if k in allowed and k != "status"}
        cols = ["status"] + list(updates)
        set_clause = ", ".join(f"{c}=?" for c in cols)
        # One placeholder per SET column, then the id — the old code bound
        # every ``extra`` value, so any non-whitelisted key shifted the ids
        # into the wrong parameters (ProgrammingError / wrong row update).
        params = [status] + [updates[c] for c in cols[1:]] + [proposal_id]
        conn.execute(f"UPDATE proposals SET {set_clause} WHERE id=?", params)
        others = {k: v for k, v in extra.items() if k not in allowed}
        if others:
            row = conn.execute(
                "SELECT extra_json FROM proposals WHERE id=?",
                (proposal_id,)).fetchone()
            extra_data = {}
            if row is not None and row["extra_json"]:
                try:
                    loaded = json.loads(row["extra_json"])
                    if isinstance(loaded, dict):
                        extra_data = loaded
                except ValueError:
                    extra_data = {}
            extra_data.update(others)
            conn.execute(
                "UPDATE proposals SET extra_json=? WHERE id=?",
                (json.dumps(extra_data, ensure_ascii=False), proposal_id))
        self._commit(conn)

    def append_audit(self, records: list[dict]) -> None:
        conn = self._conn()
        for r in records:
            conn.execute(
                "INSERT INTO audit(ts, op, action, proposal_id, scope, skill_id, "
                "new_version, reason, session, invalidated_json) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                (r.get("ts", ""), r.get("op", ""), r.get("action"),
                 r.get("proposal_id"), r.get("scope"), r.get("skill_id"),
                 r.get("new_version"), r.get("reason"), r.get("session"),
                 json.dumps(r.get("invalidated", []))))
        self._commit(conn)

    # --- archive / restore (self-contained) -----------------------------
    def archive_skill(self, scope: str, skill_id: str, key: str) -> str:
        conn = self._conn()
        skill = self.get_skill(scope, skill_id)
        if skill is None:
            raise KeyError(f"{scope}/{skill_id} not found")
        history = self.get_history(scope, skill_id)
        runs = self._read_runs(conn, scope, skill_id)
        ver_rows = conn.execute(
            "SELECT version, content FROM versions WHERE scope=? AND skill_id=?",
            (scope, skill_id)).fetchall()
        versions = {str(v["version"]): v["content"] for v in ver_rows}
        conn.execute(
            "INSERT INTO archived(scope, key, skill_id, created_at, content, "
            "version, created, updated, history_json, runs_json, versions_json,"
            " content_sha256) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (scope, key, skill_id, datetime.now(timezone.utc).isoformat(),
             skill.content, skill.version, skill.created, skill.updated,
             json.dumps(history, ensure_ascii=False),
             json.dumps(runs, ensure_ascii=False),
             json.dumps(versions, ensure_ascii=False),
             # FR-015/T043 (data-model.md §5 digest-addition row): digest over
             # the archived content bytes — same sha256(utf-8) formula as
             # versions.content_sha256; recorded at archive time from this
             # feature onward (legacy rows keep NULL ⇒ A6 path, T044 step 4).
             _sha(skill.content)))
        conn.execute("DELETE FROM skills WHERE scope=? AND skill_id=?",
                     (scope, skill_id))
        conn.execute("DELETE FROM versions WHERE scope=? AND skill_id=?",
                     (scope, skill_id))
        conn.execute("DELETE FROM runs WHERE scope=? AND skill_id=?",
                     (scope, skill_id))
        self._commit(conn)
        return skill.content

    def _read_runs(self, conn, scope, skill_id) -> list[dict]:
        return [dict(r) for r in conn.execute(
            "SELECT ts, outcome, notes, session FROM runs "
            "WHERE scope=? AND skill_id=? ORDER BY rowid ASC",
            (scope, skill_id)).fetchall()]

    def restore_skill(self, scope: str, key: str, prepared: dict) -> dict:
        """Restore an archived skill as a brand-new version — T045/D-05 unified write.

        STOPS raw-copying the archive row's bytes: everything written for the restored
        version now comes from the SINGLE service-prepared canonical payload (``prepared``,
        built by ``_prepare_restore`` in service.py) whose recorded digest was verified
        against the archive read inside the prepare boundary BEFORE any write here — zero
        post-verification transformation, so unification cannot weaken FR-015 (research
        R10; data-model §5 「Written content = the single service-prepared canonical
        payload from D-05」). The archived row is still read for its LEDGER blobs
        (history/runs/versions replay) and version arithmetic, exactly as at HEAD; the
        minted-version versions-row INSERT behavior below is unchanged — only its content
        source moves to the prepared bytes. Write identity stays ``archived.skill_id``
        per data-model §5 FR-012 (sqlite's named derivation). Whole-run atomicity rides
        apply()'s single transaction (§7 sqlite clause) — untouched here.
        """
        conn = self._conn()
        row = conn.execute(
            "SELECT * FROM archived WHERE scope=? AND key=?", (scope, key)).fetchone()
        if row is None:
            raise KeyError(f"archive {key!r} not found")
        skill_id = row["skill_id"]
        history = json.loads(row["history_json"] or "[]")
        runs = json.loads(row["runs_json"] or "[]")
        versions = json.loads(row["versions_json"] or "{}")

        # mint new version = max(existing active, archived) + 1
        existing = conn.execute(
            "SELECT COALESCE(MAX(version), 0) AS m FROM skills "
            "WHERE scope=? AND skill_id=?", (scope, skill_id)).fetchone()["m"]
        new_version = max(existing, row["version"] or 0) + 1
        updated = datetime.now(timezone.utc).isoformat()

        # T045/D-05: the written content is the service-prepared payload — the very
        # bytes prepare digest-verified against this archive read BEFORE any write —
        # not a fresh raw-copy of row["content"]. Same transaction, same rows; only
        # the source of the bytes moves (R10: unification cannot weaken FR-015).
        content = prepared["content"]
        conn.execute(
            "INSERT INTO skills(scope, skill_id, content, version, created, updated) "
            "VALUES(?,?,?,?,?,?)",
            (scope, skill_id, content, new_version, row["created"], updated))
        conn.execute(
            "INSERT INTO versions(scope, skill_id, version, ts, action, reason, "
            "source, session, prev_sha256, content_sha256, content) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (scope, skill_id, new_version, updated, "restore", "restore from archive",
             "agent", "", "", _sha(content), content))
        # re-insert archived history (pruned to limit afterwards)
        for h in history:
            conn.execute(
                "INSERT OR IGNORE INTO versions(scope, skill_id, version, ts, action, "
                "reason, source, session, prev_sha256, content_sha256, content) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (scope, skill_id, h["version"], h.get("ts", ""), h.get("action", ""),
                 h.get("reason", ""), h.get("source", "agent"),
                 h.get("session", ""), h.get("prev_sha256", ""),
                 h.get("content_sha256", ""),
                 versions.get(str(h["version"]), "")))
        for r in runs:
            conn.execute(
                "INSERT INTO runs(scope, skill_id, ts, outcome, notes, session) "
                "VALUES(?,?,?,?,?,?)",
                (scope, skill_id, r.get("ts", ""), r.get("outcome", ""),
                 r.get("notes", ""), r.get("session", "")))
        self._prune_versions(conn, scope, skill_id, self.config.history_limit)
        self._prune_runs(conn, scope, skill_id, self.config.runs_limit)
        conn.execute("DELETE FROM archived WHERE scope=? AND key=?", (scope, key))
        self._commit(conn)
        return {"skill_id": skill_id, "version": new_version, "content": content}

    # --- gc -------------------------------------------------------------
    def gc_expired_proposals(self, keep_days: int, now_iso: str) -> int:
        """FR-009 expired marking + retention pruning — two duties, separately
        gated; canonical description lives in local.py's counterpart docstring
        (identical observable behavior on both backends, NFR-004). Summary:

        Phase 1 — marking, runs REGARDLESS of retention knobs: every recorded
        status exactly ``"pending"`` row whose persisted expiry sits strictly
        past the grace boundary is flipped to the frozen literal ``"expired"``
        ⟺ ``now > expires + G`` (G = :data:`_GC_GRACE_DAYS`; contract §2 row 1,
        strict inequality — boundary equality marks nothing). Per contract §5
        Defaults row (C-0 citation rule, verbatim): "the early return gates
        retention-based pruning only; the FR-009 expired-marking duty (§2/§6)
        applies regardless of retention knobs". Non-destructive bookkeeping —
        only the ``status`` column moves; the record stays listed as an
        unresolved-class member counting toward its scope's pending cap until
        pruned or discarded (data-model §4 row 2; contract §2 row 4 "(default
        0 ⇒ never)"). No sixth status string is introduced (lifecycle §1).

        Phase 2 — pruning, gated by ``keep_days`` exactly as HEAD's early
        return was: non-pending rows whose created timestamp predates the
        cutoff are deleted. Rows marked in phase 1 of THIS run fall through to
        this predicate within the same call (data-model §3: eligibility arises
        after GC marks them) — the UPDATE-then-DELETE ordering is the sqlite
        shape of local.py's per-file mark-then-prune fall-through, so both
        backends end observably identical.

        Returns the count of PRUNED rows only (existing callers/tests pin that
        meaning; marking is bookkeeping and deliberately not counted). Write
        discipline: contract §6 FP-P5 sqlite clause verbatim — "SQLite
        marking/pruning remains covered by its existing transaction discipline"
        — i.e. these statements ride the per-thread connection exactly like
        every other write here (autocommit + ``_commit``; no new lock surface,
        WAL single-writer + busy_timeout unchanged). Best-effort like all GC:
        missing/malformed/naive expiry stamps are skipped via
        :func:`_proposal_expires_or_none`, never crash the sweep.
        """
        now = datetime.fromisoformat(now_iso.replace("Z", "+00:00"))
        conn = self._conn()
        # --- phase 1: FR-009 expired marking (knob-independent) -------------
        for row in conn.execute(
                "SELECT id, expires FROM proposals WHERE status = 'pending'"
            ).fetchall():
            expires = _proposal_expires_or_none(row["expires"])
            if expires is not None and \
                    now > expires + timedelta(days=_GC_GRACE_DAYS):
                # Status re-checked inside the UPDATE: only rows still pending
                # at write time are ever marked (a concurrent lazy-apply flip
                # to "expired" is already terminal and must not be rewritten).
                conn.execute(
                    "UPDATE proposals SET status = 'expired' "
                    "WHERE id = ? AND status = 'pending'", (row["id"],))
        self._commit(conn)
        # --- phase 2: retention pruning -------------------------------------
        # "the early return gates retention-based pruning only; the FR-009
        # expired-marking duty (§2/§6) applies regardless of retention knobs"
        # — HEAD's `keep_days == 0` gate, preserved verbatim.
        if keep_days == 0:
            return 0
        # Retain terminal proposals for ``keep_days`` (data-model §4). The
        # created timestamps are uniform ISO-8601 UTC strings, so a lexical
        # ``created < cutoff`` comparison is chronological.
        cutoff = (now - timedelta(days=keep_days)).isoformat()
        before = conn.execute(
            "SELECT COUNT(*) AS n FROM proposals WHERE status != 'pending' "
            "AND created < ?", (cutoff,)).fetchone()["n"]
        conn.execute(
            "DELETE FROM proposals WHERE status != 'pending' AND created < ?",
            (cutoff,))
        self._commit(conn)
        return before

    def gc_expired_archives(self, keep_days: int, now_iso: str) -> int:
        if keep_days == 0:
            return 0
        conn = self._conn()
        # archived.created_at is UTC ISO; compare lexically is unreliable across
        # formats, so compute age in Python.
        now = datetime.fromisoformat(now_iso.replace("Z", "+00:00"))
        rows = conn.execute(
            "SELECT scope, key, created_at FROM archived").fetchall()
        removed = 0
        for r in rows:
            ts = datetime.fromisoformat(r["created_at"].replace("Z", "+00:00"))
            if (now - ts).days > keep_days:
                conn.execute("DELETE FROM archived WHERE scope=? AND key=?",
                             (r["scope"], r["key"]))
                removed += 1
        self._commit(conn)
        return removed

    def gc_expired_audit(self, keep_days: int, now_iso: str) -> int:
        if keep_days == 0:
            return 0
        now = datetime.fromisoformat(now_iso.replace("Z", "+00:00"))
        # audit.ts is uniform ISO-8601 UTC (see _write_audit / service.iso()), so
        # a lexical ``ts < cutoff`` comparison is chronological (same reasoning as
        # gc_expired_proposals). This is the retention the local backend lacked.
        cutoff = (now - timedelta(days=keep_days)).isoformat()
        conn = self._conn()
        before = conn.execute(
            "SELECT COUNT(*) AS n FROM audit WHERE ts < ?", (cutoff,)).fetchone()["n"]
        conn.execute("DELETE FROM audit WHERE ts < ?", (cutoff,))
        self._commit(conn)
        return before


def _sha(text: str) -> str:
    import hashlib
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
