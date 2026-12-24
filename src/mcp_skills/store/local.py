"""Local filesystem StoreBackend (design §3.1–3.7, §3.8).

Plain-text, git-friendly layout. Two lock scopes (design §7): per-skill
``.lock`` (flock) wrapping a skill's read-validate-write, and a scope-level
``.lock`` wrapping index.md rewrite + audit.jsonl append. All writes are
temp-file + ``os.replace`` (atomic).
"""
from __future__ import annotations

import json
import shutil
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .base import SkillRow, StoreBackend
from .skill import split_markdown, build_canonical, extract_depends_on
from .lock import atomic_write_text, file_lock, atomic_append_text


class LocalFSBackend(StoreBackend):
    def __init__(self, config):
        self.config = config
        self.home = Path(config.home)
        self.project = Path(config.project) if config.project else None
        # thread-local set of skill lock keys already held by this thread, so a
        # nested acquisition (restore_skill calls append_run while apply holds
        # the lock) does not re-flock the same file and deadlock (T-2).
        self._tls = threading.local()

    # --- paths ----------------------------------------------------------
    def scope_root(self, scope: str) -> Path:
        if scope == "global":
            return self.home
        if scope == "project" and self.project is not None:
            return self.project
        raise KeyError(f"scope {scope!r} disabled")

    def _ensure(self, scope: str) -> None:
        root = self.scope_root(scope)
        (root / "skills").mkdir(parents=True, exist_ok=True)
        (root / "proposals").mkdir(parents=True, exist_ok=True)
        (root / "archive").mkdir(parents=True, exist_ok=True)

    # --- path safety ----------------------------------------------------
    def _safe_child(self, root: Path, ident: str,
                    label: str = "path") -> Path:
        """Resolve ``root / ident`` and assert it stays inside ``root`` (T-3).

        Rejects multi-segment ids and ``.``/``..`` *before* any filesystem op,
        so a ``../`` id cannot escape the scope root. This is the traversal
        guard the constitution promises (``design.md`` §518) — every path the
        local backend builds from an id goes through here.
        """
        if not isinstance(ident, str) or ident in (".", ".."):
            raise ValueError(f"invalid {label}: {ident!r}")
        p = Path(ident)
        if len(p.parts) != 1:
            raise ValueError(f"invalid {label}: {ident!r}")
        target = (root.resolve() / ident).resolve()
        root_resolved = root.resolve()
        if target != root_resolved and root_resolved not in target.parents:
            raise ValueError(f"{label} {ident!r} escapes {root_resolved}")
        return target

    def _skill_dir(self, scope: str, skill_id: str) -> Path:
        """Validated, resolved ``<scope>/skills/<skill_id>`` directory (T-3)."""
        return self._safe_child(self.scope_root(scope) / "skills",
                                skill_id, "skill_id")

    def _proposal_file(self, root: Path, proposal_id: str) -> Path:
        """Validated resolved ``<root>/proposals/<id>.json`` (T-3)."""
        return self._safe_child(root / "proposals",
                                f"{proposal_id}.json", "proposal_id")

    def _archive_dir(self, scope: str, key: str) -> Path:
        """Validated, resolved ``<scope>/archive/<key>`` directory (T-3)."""
        return self._safe_child(self.scope_root(scope) / "archive", key, "key")

    def init(self) -> None:
        self._ensure("global")
        if self.config.project_enabled:
            self._ensure("project")
        # materialise empty index.md in each enabled scope
        for scope in ("global", "project"):
            if scope == "project" and not self.config.project_enabled:
                continue
            idx = self.scope_root(scope) / "index.md"
            if not idx.exists():
                atomic_write_text(idx, "# Skills Index\n> auto-generated · (empty)\n")

    # --- locking --------------------------------------------------------
    @contextmanager
    def _skill_lock(self, scope: str, skill_id: str):
        sdir = self._skill_dir(scope, skill_id)
        key = str(sdir / ".lock")
        held = getattr(self._tls, "held_locks", None)
        if held is None:
            held = set()
            self._tls.held_locks = held
        if key in held:
            # re-entrant: apply already holds this lock when restore_skill calls
            # append_run; re-flocking the same file from a new handle would
            # deadlock on Linux flock.
            yield None
            return
        held.add(key)
        try:
            with file_lock(sdir / ".lock"):
                yield None
        finally:
            held.discard(key)

    @contextmanager
    def _scope_lock(self, scope: str):
        with file_lock(self.scope_root(scope) / ".lock"):
            yield None

    def skill_write_lock(self, scope: str, skill_id: str):
        return self._skill_lock(scope, skill_id)

    def scope_write_lock(self, scope: str):
        return self._scope_lock(scope)

    # --- read -----------------------------------------------------------
    def list_skill_ids(self, scope: str) -> list[str]:
        root = self.scope_root(scope)
        skills_dir = root / "skills"
        if not skills_dir.is_dir():
            return []
        return sorted(
            p.name for p in skills_dir.iterdir()
            if p.is_dir() and (p / "skill.md").is_file()
        )

    def get_skill(self, scope: str, skill_id: str) -> SkillRow | None:
        try:
            sdir = self._skill_dir(scope, skill_id)
        except ValueError:
            return None
        path = sdir / "skill.md"
        if not path.is_file():
            return None
        parsed = split_markdown(path.read_text(encoding="utf-8"))
        fm = parsed.frontmatter
        return SkillRow(
            scope=scope,
            skill_id=skill_id,
            version=int(fm.get("version", 0) or 0),
            created=fm.get("created", ""),
            updated=fm.get("updated", ""),
            description=fm.get("description", ""),
            content=path.read_text(encoding="utf-8"),
        )

    def _read_jsonl(self, path: Path) -> list[dict]:
        if not path.is_file():
            return []
        out = []
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue  # T-6: skip a torn line, don't crash the scope
        return out

    def get_run_stats(self, scope: str, skill_id: str) -> dict:
        try:
            path = self._skill_dir(scope, skill_id) / "runs.jsonl"
        except ValueError:
            path = None
        runs = self._read_jsonl(path) if path else []
        stats = {"total": 0, "success": 0, "failure": 0, "partial": 0, "last_run": None}
        for r in runs:
            stats["total"] += 1
            stats[r.get("outcome", "failure") if r.get("outcome") in
                    ("success", "failure", "partial") else "failure"] += 1
            if stats["last_run"] is None or r.get("ts", "") > stats["last_run"]:
                stats["last_run"] = r.get("ts")
        return stats

    def get_version(self, scope: str, skill_id: str, version: int) -> str | None:
        try:
            sdir = self._skill_dir(scope, skill_id)
        except ValueError:
            return None
        path = sdir / "versions" / f"v{version}.md"
        if not path.is_file():
            return None
        return path.read_text(encoding="utf-8")

    def get_history(self, scope: str, skill_id: str) -> list[dict]:
        try:
            path = self._skill_dir(scope, skill_id) / "history.jsonl"
        except ValueError:
            return []
        return self._read_jsonl(path)

    def get_recent_runs(self, scope: str, skill_id: str, n: int) -> list[dict]:
        try:
            path = self._skill_dir(scope, skill_id) / "runs.jsonl"
        except ValueError:
            return []
        if not path.is_file() or n <= 0:
            return []
        lines = path.read_text(encoding="utf-8").splitlines()
        out = []
        for l in lines[-n:]:
            if l.strip():
                try:
                    out.append(json.loads(l))
                except ValueError:
                    continue
        return out

    def get_proposal(self, proposal_id: str) -> dict | None:
        for root in (self.home, self.project):
            if root is None:
                continue
            try:
                path = self._proposal_file(root, proposal_id)
            except ValueError:
                continue  # T-3: id escapes the proposals dir
            if path.is_file():
                try:
                    return json.loads(path.read_text(encoding="utf-8"))
                except ValueError:
                    continue  # T-6: torn/corrupt proposal, try the next root
        return None

    def list_proposals(self, scope: str | None = None) -> list[dict]:
        out = []
        for root in (self.home, self.project):
            if root is None:
                continue
            pdir = root / "proposals"
            if not pdir.is_dir():
                continue
            for p in sorted(pdir.glob("*.json")):
                try:
                    data = json.loads(p.read_text(encoding="utf-8"))
                except (ValueError, OSError):
                    continue  # T-6: skip a torn/corrupt proposal, don't crash
                if scope is None or data.get("scope") == scope:
                    out.append(data)
        return out

    def list_archives(self, scope: str) -> list[dict]:
        root = self.scope_root(scope)
        adir = root / "archive"
        if not adir.is_dir():
            return []
        out = []
        for d in sorted(adir.iterdir()):
            sm = d / "skill.md"
            if not sm.is_file():
                continue
            fm = split_markdown(sm.read_text(encoding="utf-8")).frontmatter
            if fm.get("scope") == scope:
                out.append({
                    "key": d.name,
                    "slug": d.name.split("__")[0],
                    "scope": scope,
                    "archived_at": fm.get("updated", ""),
                })
        return out

    def get_archive(self, scope: str, key: str) -> dict | None:
        try:
            adir = self._archive_dir(scope, key)
        except ValueError:
            return None
        sm = adir / "skill.md"
        if not sm.is_file():
            return None
        content = sm.read_text(encoding="utf-8")
        return {"key": key, "scope": scope, "content": content}

    def count_active(self, scope: str) -> int:
        return len(self.list_skill_ids(scope))

    # --- write ----------------------------------------------------------
    def put_skill(self, scope: str, skill_id: str, content: str,
                  version: int, created: str, updated: str) -> None:
        self._ensure(scope)
        sdir = self._skill_dir(scope, skill_id)
        sdir.mkdir(parents=True, exist_ok=True)
        atomic_write_text(sdir / "skill.md", content)
        vdir = sdir / "versions"
        atomic_write_text(vdir / f"v{version}.md", content)
        self._prune_versions(scope, sdir, self.config.history_limit)

    def append_history(self, scope: str, skill_id: str, record: dict) -> None:
        path = self._skill_dir(scope, skill_id) / "history.jsonl"
        atomic_append_text(path, json.dumps(record, ensure_ascii=False) + "\n")

    def append_run(self, scope: str, skill_id: str, record: dict) -> None:
        # T-2: append is a real O_APPEND (safe alone), but _prune_runs is an
        # unlocked read-modify-write — run both under the per-skill flock so a
        # concurrent append + prune can never drop a run.
        with self._skill_lock(scope, skill_id):
            path = self._skill_dir(scope, skill_id) / "runs.jsonl"
            atomic_append_text(path, json.dumps(record, ensure_ascii=False) + "\n")
            self._prune_runs(path, self.config.runs_limit)

    def _prune_versions(self, scope: str, sdir: Path, limit: int) -> list[int]:
        """FIFO-prune version snapshots to ``limit`` (data-model §2).

        Returns the pruned version numbers and writes an audit entry when
        anything is removed.
        """
        vdir = sdir / "versions"
        if not vdir.is_dir() or limit <= 0:
            return []
        vers = sorted(
            (int(p.name[1:].split(".")[0]) for p in vdir.glob("v*.md")
             if p.name[1:].split(".")[0].isdigit()),
        )
        pruned = vers[: max(0, len(vers) - limit)]
        for old in pruned:
            try:
                (vdir / f"v{old}.md").unlink()
            except OSError:
                pass
        if pruned:
            self.append_audit([{
                "ts": iso_now(), "op": "prune", "action": "prune",
                "proposal_id": None, "scope": scope, "skill_id": sdir.name,
                "new_version": None, "reason": f"FIFO prune versions {pruned}",
                "session": "", "invalidated": [],
            }])
        return pruned

    def _prune_runs(self, path: Path, limit: int) -> None:
        # T-9: a non-positive limit means "unlimited" (the documented 0
        # sentinel) — never trim, and never rewrite the file (lines[-0:] would
        # otherwise rewrite the whole runs file and lose data under concurrency).
        if not path.is_file() or limit <= 0:
            return
        lines = path.read_text(encoding="utf-8").splitlines()
        if len(lines) > limit:
            atomic_write_text(path, "\n".join(lines[-limit:]) + "\n")

    def create_proposal(self, proposal: dict) -> None:
        self._ensure(proposal["scope"])
        root = self.home if proposal["scope"] == "global" else self.project
        if root is None:
            raise KeyError("scope disabled")
        # T-3: route the id through the same validated path helper as
        # get/set_proposal_status, so a crafted id (``../x``) cannot write
        # outside <root>/proposals.
        path = self._proposal_file(root, proposal["id"])
        atomic_write_text(path,
                          json.dumps(proposal, ensure_ascii=False, indent=2))

    def set_proposal_status(self, proposal_id: str, status: str,
                            **extra) -> None:
        for root in (self.home, self.project):
            if root is None:
                continue
            try:
                path = self._proposal_file(root, proposal_id)
            except ValueError:
                continue  # T-3: id escapes the proposals dir
            if path.is_file():
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                except (ValueError, OSError):
                    continue  # T-6: corrupt proposal; skip rather than crash apply
                data["status"] = status
                for k, v in extra.items():
                    data[k] = v
                atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2))
                return
        raise KeyError(f"proposal {proposal_id!r} not found")

    def append_audit(self, records: list[dict]) -> None:
        for scope in ("global", "project"):
            if scope == "project" and not self.config.project_enabled:
                continue
            path = self.scope_root(scope) / "audit.jsonl"
            for r in records:
                if r.get("scope") == scope:
                    atomic_append_text(path, json.dumps(r, ensure_ascii=False) + "\n")

    def archive_skill(self, scope: str, skill_id: str, key: str) -> str:
        """Snapshot content + history + runs + versions, then drop the skill."""
        skill = self.get_skill(scope, skill_id)
        if skill is None:
            raise KeyError(f"{scope}/{skill_id} not found")
        adir = self._archive_dir(scope, key)
        adir.mkdir(parents=True, exist_ok=True)
        atomic_write_text(adir / "skill.md", skill.content)
        vdir = self._skill_dir(scope, skill_id) / "versions"
        meta = {
            "history": self.get_history(scope, skill_id),
            "runs": self._read_runs_file(scope, skill_id),
            "versions": {p.name[1:]: p.read_text(encoding="utf-8")
                         for p in vdir.glob("v*.md")
                         if vdir.is_dir()},
        }
        atomic_write_text(adir / "_meta.json",
                          json.dumps(meta, ensure_ascii=False, indent=2))
        sdir = self._skill_dir(scope, skill_id)
        if sdir.exists():
            shutil.rmtree(sdir)
        return skill.content

    def remove_skill(self, scope: str, skill_id: str) -> None:
        """Drop an active skill directory (skill.md + versions + runs + history)
        without archiving. Used by ``move`` to empty the source scope."""
        sdir = self._skill_dir(scope, skill_id)
        if sdir.exists():
            shutil.rmtree(sdir)

    def materialize_index(self, scope: str, markdown: str) -> None:
        """Persist the generated index to ``index.md`` in the scope root."""
        self._ensure(scope)
        atomic_write_text(self.scope_root(scope) / "index.md", markdown)

    def _read_runs_file(self, scope: str, skill_id: str) -> list[dict]:
        try:
            path = self._skill_dir(scope, skill_id) / "runs.jsonl"
        except ValueError:
            return []
        # T-6: a torn line must not crash the archive (delete/restore flow).
        return self._read_jsonl(path)

    def restore_skill(self, scope: str, key: str) -> dict:
        """Restore an archived skill as a brand-new version."""
        adir = self._archive_dir(scope, key)
        sm = adir / "skill.md"
        meta_path = adir / "_meta.json"
        if not sm.is_file():
            raise KeyError(f"archive {key!r} not found")
        parsed = split_markdown(sm.read_text(encoding="utf-8"))
        fm = parsed.frontmatter
        raw_name = fm.get("name")
        skill_id = raw_name if isinstance(raw_name, str) and raw_name \
            else key.split("__")[0]
        try:
            archived_version = int(fm.get("version", 0) or 0)
        except (TypeError, ValueError):
            archived_version = 0
        created = fm.get("created") or iso_now()
        meta = {}
        if meta_path.is_file():
            try:
                loaded = json.loads(meta_path.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                loaded = None
            if isinstance(loaded, dict):
                meta = loaded
        history = meta.get("history")
        if not isinstance(history, list):
            history = self.get_history(scope, skill_id)
        runs = meta.get("runs")
        if not isinstance(runs, list):
            runs = self._read_runs_file(scope, skill_id)

        cur = self.get_skill(scope, skill_id)
        existing = cur.version if cur else 0
        new_version = max(existing, archived_version) + 1
        updated = iso_now()
        raw_tags = fm.get("tags")
        depends_on = None
        if "depends_on" in fm:
            try:
                depends_on = extract_depends_on(parsed)
            except ValueError:
                depends_on = None
        canonical = build_canonical(
            scope=scope, version=new_version, created=created, updated=updated,
            name=skill_id, description=str(fm.get("description") or ""),
            tags=list(raw_tags) if isinstance(raw_tags, list) else [],
            body=parsed.body,
            depends_on=depends_on)

        sdir = self._skill_dir(scope, skill_id)
        sdir.mkdir(parents=True, exist_ok=True)
        atomic_write_text(sdir / "skill.md", canonical)
        atomic_write_text(sdir / "versions" / f"v{new_version}.md", canonical)
        for h in history:
            self.append_history(scope, skill_id, h)
        for r in runs:
            self.append_run(scope, skill_id, r)
        shutil.rmtree(adir)
        return {"skill_id": skill_id, "version": new_version, "content": canonical}

    # --- gc -------------------------------------------------------------
    def gc_expired_proposals(self, keep_days: int, now_iso: str) -> int:
        if keep_days == 0:
            return 0
        now = datetime.fromisoformat(now_iso.replace("Z", "+00:00"))
        removed = 0
        for root in (self.home, self.project):
            if root is None:
                continue
            pdir = root / "proposals"
            if not pdir.is_dir():
                continue
            for p in pdir.glob("*.json"):
                try:
                    data = json.loads(p.read_text(encoding="utf-8"))
                except (ValueError, OSError):
                    continue  # T-6: torn/corrupt proposal file, skip
                if not isinstance(data, dict) or data.get("status") in ("pending",):
                    continue
                raw_created = data.get("created")
                if not isinstance(raw_created, str):
                    continue
                try:
                    created = datetime.fromisoformat(
                        raw_created.replace("Z", "+00:00"))
                except ValueError:
                    continue
                if (now - created).days > keep_days:
                    try:
                        p.unlink()
                        removed += 1
                    except OSError:
                        pass
        return removed

    def gc_expired_archives(self, keep_days: int, now_iso: str) -> int:
        if keep_days == 0:
            return 0
        now = datetime.fromisoformat(now_iso.replace("Z", "+00:00"))
        removed = 0
        for scope in ("global", "project"):
            if scope == "project" and not self.config.project_enabled:
                continue
            adir = self.scope_root(scope) / "archive"
            if not adir.is_dir():
                continue
            for d in adir.iterdir():
                sm = d / "skill.md"
                if not sm.is_file():
                    continue
                updated = split_markdown(sm.read_text(encoding="utf-8")).frontmatter.get(
                    "updated")
                ts = _parse_ts_or_now(updated)
                if (now - ts).days > keep_days:
                    shutil.rmtree(d)
                    removed += 1
        return removed

    def gc_expired_audit(self, keep_days: int, now_iso: str) -> int:
        """Retention-prune ``audit.jsonl`` by age (boxer #2 remediation: audit
        records gained the retention GC the trail always lacked). Best-effort
        atomic rewrite under the scope lock; the service-layer metadata size cap
        is the primary DoS bound (each record <= 2 KB, so the audit can only grow
        with operation count, not payload size), this bounds it by age.

        State-B accepted-loss-window declaration (FR-008 / SC-005, lifecycle
        two-state rule — LOCAL backend only): the rewrite snapshots the file,
        drops aged lines and replaces it atomically via temp-file + rename.
        ``append_audit`` deliberately does NOT take the scope lock: ``apply``
        already holds that lock (plus the per-skill flock) when it appends audit
        records, and a nested acquisition of the same flock file from a second
        in-process handle would self-deadlock (cf. the TLS re-entrancy
        bookkeeping in ``_skill_lock``). Consequence — the accepted window: a
        record appended between this method's snapshot read and its atomic
        rename may be dropped. That residual loss is ACCEPTED for the review
        trail and bounded by the metadata cap; it is declared here AND in the
        operator docs (README.md, Environment variables section) so exactly one
        state ships — never an undocumented middle. The sqlite backend instead
        serializes writers at the database level (WAL single-writer +
        busy_timeout) and has no such window.

        Opt-in-only: under the shipped default ``keep_days == 0`` the early
        return below means no rewrite happens at all — "the early return gates
        retention-based pruning only; the FR-009 expired-marking duty (§2/§6)
        applies regardless of retention knobs" (C-0 citation rule, verbatim). A
        positive ``keep_days`` is an explicit operator decision that deviates
        from Constitution Principle II's permanent-retention guarantee (see the
        knob docs' deviation declaration). Concurrency evidence:
        tests/integration/test_audit_gc_concurrency.py runs a barrier-synchronized
        append-vs-GC harness with in-test contention-occurrence counters on both
        backends (T025 / standing rule 7).
        """
        if keep_days == 0:
            return 0
        now = datetime.fromisoformat(now_iso.replace("Z", "+00:00"))
        cutoff = now - timedelta(days=keep_days)
        removed = 0
        for scope in ("global", "project"):
            if scope == "project" and not self.config.project_enabled:
                continue
            path = self.scope_root(scope) / "audit.jsonl"
            if not path.is_file():
                continue
            with self._scope_lock(scope):
                lines = [l for l in path.read_text(encoding="utf-8").splitlines()
                         if l.strip()]
                keep = [l for l in lines
                        if not self._audit_line_older(l, cutoff)]
                if len(keep) != len(lines):
                    atomic_write_text(
                        path, "\n".join(keep) + ("\n" if keep else ""))
                removed += len(lines) - len(keep)
        return removed

    @staticmethod
    def _audit_line_older(line: str, cutoff: datetime) -> bool:
        """True when an audit JSONL line is older than ``cutoff``.

        A line whose ``ts`` is missing/unparseable is treated as *not* expired
        (kept) rather than dropped, so corruption never erases recent history.
        """
        try:
            ts = json.loads(line).get("ts")
        except (ValueError, AttributeError):
            return False
        dt = _parse_ts_or_now(ts)          # returns now() on failure => kept
        return (cutoff - dt).days > 0


def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_ts_or_now(ts: str | None) -> datetime:
    if isinstance(ts, datetime):
        return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    if ts:
        try:
            dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            pass
    return datetime.now(timezone.utc)
