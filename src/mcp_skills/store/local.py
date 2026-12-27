"""Local filesystem StoreBackend (design §3.1–3.7, §3.8).

Plain-text, git-friendly layout. Two lock scopes (design §7): per-skill
``.lock`` (flock) wrapping a skill's read-validate-write, and a scope-level
``.lock`` wrapping index.md rewrite + audit.jsonl append. All writes are
temp-file + ``os.replace`` (atomic).

D-02 staged-commit transactions (T029): :meth:`LocalFSBackend.transaction`
overrides the interface no-op so an apply block's proposal-status mutations —
plus the hoisted apply-audit append — buffer for the block duration and flush
sequentially under the already-held locks at clean exit, in the pinned order
**status-batch-then-audit**; any in-block failure flushes nothing. The residual
flush-phase prefix window (a crash between status-flush and audit-append lands
an apply without its audit row — recoverable from history/runs records) is
FS-inherent and stays disclosed under OQ-006; it is unobservable to any
API-level assertion, while "a recorded-but-not-landed commit can never occur"
holds because the audit phase flushes strictly last. SQLite keeps true
all-or-nothing via its single BEGIN IMMEDIATE (``sqlite.py``, untouched).
"""
from __future__ import annotations

import json
import shutil
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .base import SkillRow, StoreBackend
from .skill import split_markdown, compute_sha256
from .lock import atomic_write_text, file_lock, atomic_append_text

# FR-009 grace window G — contracts/proposal-lifecycle-contracts.md §2 notation:
# "grace window G = 7 days"; binding formula (§2 row 1): mark a `pending`
# proposal `expired` ⟺ `now > expires + G`. P-D frozen ruling: the arithmetic
# is BINDING, not to be re-litigated from FR-009/US4-s2 wording. Strict
# inequality — grace-boundary EQUALITY marks nothing (T033 t3a pin). Frozen
# contract constant, deliberately NOT a config knob.
_GC_GRACE_DAYS = 7


def _proposal_expires_or_none(value: object) -> datetime | None:
    """Parse a persisted ``expires`` stamp for FR-009 GC marking.

    Returns an aware datetime or ``None``; ``None`` (missing / non-string /
    malformed) means the record must NOT be marked — without evidence of a
    past-boundary expiry, lifecycle §2 row 2's "never reclaim early" bias wins
    (conservative skip; same spirit as the T-6 corrupt-proposal guards and
    ``_audit_line_older``'s keep-on-corruption rule). Deliberately does NOT
    route through ``_parse_ts_or_now``: its now()-on-failure fallback could
    fabricate an age and mark a record that is actually within validity. A
    parseable-but-naive stamp reads as UTC, matching this module's stored-
    timestamp convention (``_parse_ts_or_now``); every shipped writer emits
    aware ISO-8601 UTC via ``service.iso()`` anyway. Kept semantically
    identical to sqlite.py's counterpart — NFR-004: the FR-009 marking
    predicate is observably identical on both backends (independent modules,
    deliberately duplicated rather than shared).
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

    # --- D-02 staged-commit transaction (T029) ---------------------------
    @contextmanager
    def transaction(self):
        """Staged-commit override of the interface no-op default (T029 / D-02).

        Buffer proposal-record mutations during the apply block; flush them
        sequentially UNDER THE ALREADY-HELD LOCKS at clean exit, per-file writes
        remaining temp+``os.replace`` (Constitution III standard); any in-block
        failure ⇒ nothing flushed — a failed apply leaves every stored record
        byte-identical including the audit store's append (contracts/
        proposal-lifecycle-contracts.md §4 Atomic-batch row; SC-006 acceptance
        surface = API-level byte-identity assertions + fault injection).

        The buffered channels are exactly the D-02 batch surface:
        proposal-status mutations (:meth:`set_proposal_status` — sibling
        invalidations + the ``applied`` transition) and the hoisted apply-audit
        append (``op="apply"`` records handed to :meth:`append_audit`; §4
        Audit-coupling row: "LocalFS stages the audit append in the
        staged-commit buffer alongside the proposal-status mutations"). Flush
        order at clean exit is the PINNED **status-batch-then-audit**: the
        audit phase runs strictly last, so a crash mid-flush can only produce
        the disclosed OQ-006 shape — an apply landed without its audit row,
        recoverable from history/runs records — and "a recorded-but-not-landed
        commit can never occur". That residual prefix window is FS-inherent
        (plain FS cannot multi-file atomically), documented not hidden; sqlite
        keeps true all-or-nothing via a single BEGIN IMMEDIATE instead.

        Non-batch writes inside the block keep their per-call semantics: skill
        files / history rows commit immediately as before, and non-apply audit
        records (e.g. version-prune rows from ``_prune_versions`` under
        ``put_skill``) append immediately — they record events that are already
        on disk, so dropping them on a later in-block failure would break the
        permanently-retained audit trail (Constitution II) while buying nothing
        local cannot un-commit. This is the research R2 rationale exactly:
        "staging confines new machinery to proposal-status writes, leaving
        skill/history/audit file semantics untouched".

        No locks are acquired during flush — :meth:`set_proposal_status` takes
        none and :meth:`append_audit` deliberately does not take the scope lock
        (see :meth:`gc_expired_audit`), so flushing happens under exactly the
        caller's already-held ``scope_write_lock`` + ``skill_write_lock``, with
        zero new lock ordering introduced (Constitution III concurrency).

        Nested ``transaction()`` calls each own a buffer (a per-thread stack on
        ``self._tls``, mirroring the ``held_locks`` re-entrancy bookkeeping):
        an inner block's failure discards only what the inner block staged, and
        a clean inner exit flushes only its own mutations. The single call site
        in production code is :meth:`SkillsService.apply`.
        """
        buf: dict = {"statuses": [], "audits": []}
        stack = getattr(self._tls, "txn_stack", None)
        if stack is None:
            stack = self._tls.txn_stack = []
        stack.append(buf)
        try:
            yield None
        except BaseException:
            # Any in-block failure ⇒ this block's buffer is dropped entirely —
            # nothing flushed, zero writes from the staged channels.
            self._detach_txn_buffer(stack, buf)
            raise
        # Clean exit: detach FIRST (a flush-phase failure must never leak a live
        # buffer into later transactions on this thread), then flush sequentially
        # under the already-held locks in the pinned order status-batch-then-audit.
        self._detach_txn_buffer(stack, buf)
        for proposal_id, status, extra in buf["statuses"]:
            self._set_proposal_status_now(proposal_id, status, extra)
        if buf["audits"]:
            self._append_audit_now(buf["audits"])

    @staticmethod
    def _detach_txn_buffer(stack: list, buf: dict) -> None:
        """Remove ``buf`` from the staging stack by identity (plain dicts compare
        by value, so ``list.remove`` could drop the wrong buffer)."""
        for i, b in enumerate(stack):
            if b is buf:
                del stack[i]
                return

    def _staged_txn_buffer(self) -> dict | None:
        """Innermost active staged-commit buffer for this thread (T029), or
        ``None`` when no :meth:`transaction` block is open."""
        stack = getattr(self._tls, "txn_stack", None)
        return stack[-1] if stack else None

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

    def get_archive_digest(self, scope: str, key: str) -> str | None:
        """Additive digest side-read for D-05/T044 step 4 (contract in base.py).

        Reads ``content_sha256`` from this archive's ``_meta.json`` — the exact key
        T043's write-side records at :meth:`archive_skill` time. Tolerant by design:
        a missing file, torn/corrupt JSON (the T-6 shape this module already skips in
        proposals/runs) or a non-string/empty stored value all return ``None`` =
        "no usable recorded digest" ⇒ the A6 proceed-with-warning path, never a
        refusal source (Constitution V: absence is not verdict — only positive
        mismatch evidence may refuse). Read-only pure FS access: takes no locks and
        writes nothing, so it is safe inside the apply serialization boundary. The
        restore write region below stays untouched this round — its rebuild branch
        (with the two §5-named coercions) is T045's unification surface."""
        try:
            adir = self._archive_dir(scope, key)
        except ValueError:
            return None   # T-3 shape: an escaping/invalid key has no record here
        meta_path = adir / "_meta.json"
        if not meta_path.is_file():
            return None   # legacy archive without the T043-era _meta digest key
        try:
            loaded = json.loads(meta_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            return None   # T-6 shape: a torn record yields no evidence, never a crash
        value = loaded.get("content_sha256") if isinstance(loaded, dict) else None
        return value if isinstance(value, str) and value else None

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
        buf = self._staged_txn_buffer()
        if buf is not None:
            # Staged-commit (T029 / D-02): buffer the mutation for this block's
            # clean-exit flush instead of writing it now — proposal-status
            # mutations are the atomic-batch surface, and an in-block failure
            # must leave them unflushed ("zero writes on any in-block failure",
            # contracts §4 Atomic-batch row). The extra dict is copied so a
            # caller mutating it during the block cannot rewrite staged state.
            buf["statuses"].append((proposal_id, status, dict(extra)))
            return
        self._set_proposal_status_now(proposal_id, status, extra)

    def _set_proposal_status_now(self, proposal_id: str, status: str,
                                 extra: dict) -> None:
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
        buf = self._staged_txn_buffer()
        if buf is None:
            self._append_audit_now(records)
            return
        # Staged-commit (T029 / D-02; contracts §4 Audit-coupling row): the
        # hoisted apply-audit append ("op": "apply" records — the funnel shape
        # service._write_audit emits, pinned verbatim by T028) is part of the
        # atomic batch: buffer it and flush it strictly AFTER every staged
        # status mutation at clean exit (pinned order status-batch-then-audit).
        # Any other record keeps per-call semantics — it describes an event that
        # has already landed on disk (e.g. a version-prune row from
        # _prune_versions under put_skill) and must survive any later in-block
        # failure to stay recorded (Constitution II permanently-retained trail).
        staged, immediate = [], []
        for r in records:
            if r.get("op") == "apply":
                # JSON round-trip deep copy: the staged row is immune to caller-
                # side mutation during the remainder of the block.
                staged.append(json.loads(json.dumps(r, ensure_ascii=False)))
            else:
                immediate.append(r)
        if staged:
            buf["audits"].extend(staged)
        if immediate:
            self._append_audit_now(immediate)

    def _append_audit_now(self, records: list[dict]) -> None:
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
            # FR-015/T043 additive digest key (data-model.md §5 digest-addition
            # row): sha256 over the archived skill.md bytes just written above.
            # "Written at archive time from this feature onward" — archives made
            # before this feature legitimately lack it; they take A6's
            # proceed-with-warning path on restore (verification semantics are
            # T044 step 4, never a refusal for absence alone).
            "content_sha256": compute_sha256(skill.content),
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

    def restore_skill(self, scope: str, key: str, prepared: dict) -> dict:
        """Restore an archived skill as a brand-new version — T045/D-05 unified write.

        Writes the SINGLE service-prepared canonical payload (``prepared``, built by
        ``_prepare_restore`` in service.py): the archive bytes whose recorded digest was
        verified against the archive read INSIDE the prepare boundary BEFORE any of these
        writes (research R10 — zero post-verification transformation, so unifying the
        written payload cannot weaken FR-015; data-model §5 「Written content = the single
        service-prepared canonical payload from D-05」). The former rebuild branch is
        REMOVED: no canonical re-serialization and none of its frontmatter coercions run
        here anymore (the two §5-named repairs ``description=str(...)`` / ``tags=list(...)``
        are gone with it — a degraded value fails prepare step 7 instead of being
        repaired), and the write target derives ONLY from the storage key via
        ``prepared["skill_id"]`` (FR-012; data-model §5 identity rule, local derivation
        ``key.split("__")[0]``). The archive is never re-fetched or re-parsed for what gets
        written — that face belongs to prepare alone (§7 "Local: parse/validate face
        precedes writes"); the ``_meta.json`` read below stays a LEDGER source only.

        Ledger duties kept from HEAD: archived history/runs replay (tolerant of torn
        records), archive dir consumed on success. NEW per FR-014/T042: an
        ``append_history`` row for the freshly MINTED version — the gap this backend had
        while sqlite.py always wrote one — mirroring sqlite's minted-version versions-row
        block (same action/reason literals, digest over exactly the written bytes) so both
        backends' history/index agree with the versions actually present.
        """
        adir = self._archive_dir(scope, key)
        meta_path = adir / "_meta.json"
        # Write target + content come ONLY from the prepared payload (FR-012 identity;
        # digest-verified bytes — never re-read here).
        skill_id = prepared["skill_id"]
        content = prepared["content"]

        try:
            archived_version = int(
                prepared["parsed"].frontmatter.get("version", 0) or 0)
        except (TypeError, ValueError):
            archived_version = 0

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

        sdir = self._skill_dir(scope, skill_id)
        sdir.mkdir(parents=True, exist_ok=True)
        # The SINGLE prepared payload — byte-faithful to the archive-read bytes whose
        # recorded digest prepare verified before any write (R10 invariant); temp+rename
        # via atomic_write_text per Constitution III.
        atomic_write_text(sdir / "skill.md", content)
        atomic_write_text(sdir / "versions" / f"v{new_version}.md", content)
        for h in history:
            self.append_history(scope, skill_id, h)
        # FR-014/T045 — the missing append: a ledger row for the MINTED version itself.
        # Row shape mirrors sqlite.py's minted INSERT INTO versions block (carrier-
        # conservative: T042 pins version identity + conditional digest self-consistency,
        # not wording); content_sha256 covers exactly the bytes written above ⇒ the
        # history row can never drift from its evidence.
        self.append_history(scope, skill_id, {
            "version": new_version, "ts": updated, "action": "restore",
            "reason": "restore from archive", "source": "agent", "session": "",
            "prev_sha256": "", "content_sha256": compute_sha256(content),
            "content": content,
        })
        for r in runs:
            self.append_run(scope, skill_id, r)
        shutil.rmtree(adir)
        return {"skill_id": skill_id, "version": new_version, "content": content}

    # --- gc -------------------------------------------------------------
    def gc_expired_proposals(self, keep_days: int, now_iso: str) -> int:
        """FR-009 expired marking + retention pruning — two duties, separately
        gated (T035; closes the F3 root cause where a single ``keep_days==0``
        early return made this method skip pendings wholesale).

        Phase 1 — marking, runs REGARDLESS of retention knobs: a record whose
        persisted status is exactly ``"pending"`` is flipped to ``"expired"``
        ⟺ ``now > expires + G`` (G = :data:`_GC_GRACE_DAYS`; contract §2 row 1,
        strict inequality — boundary equality marks nothing). The write mutates
        ONLY the ``"status"`` key and goes through the same atomic temp+rename
        path every other proposal mutation uses (Constitution III); the status
        vocabulary stays the frozen lifecycle-§1 five-status set — no sixth
        string. Per contract §5 Defaults row (C-0 citation rule, verbatim):
        "the early return gates retention-based pruning only; the FR-009
        expired-marking duty (§2/§6) applies regardless of retention knobs".
        Marking is non-destructive bookkeeping: ``expires`` / ``created`` stay
        byte-intact and the record stays listed — an unresolved-class member
        counting toward its scope's pending cap until pruned or discarded
        (data-model §4 row 2; contract §2 row 4 "(default 0 ⇒ never)").

        Phase 2 — pruning, gated by ``keep_days`` exactly as HEAD's early
        return was: non-pending records whose created-age exceeds ``keep_days``
        are physically deleted (retention EVENT — "pruned" is never a stored
        status, lifecycle §1). A record marked in phase 1 of THIS run falls
        through here and is prunable in-run iff its created age already passes
        the cutoff (data-model §3: eligibility arises after GC marks them) —
        the same fall-through shape as sqlite.py's UPDATE-then-DELETE ordering,
        so both backends end observably identical (NFR-004).

        Returns the count of PRUNED records only — existing callers/tests pin
        that meaning; marking is bookkeeping and deliberately not counted.
        Best-effort like all GC: corrupt/unparseable records are skipped, never
        crash the sweep. Concurrency (T036 / Patch E — contract §6 "GC write
        discipline" bullet, triage-r4 FP-P5 pin, verbatim): "LocalFSBackend GC
        expired-marking and pruning of proposal records MUST acquire the same
        ``scope_write_lock(scope)`` held by the D-01 propose critical section
        and the apply batch boundary". Each root's whole sweep — BOTH phases:
        marking writes AND prune unlinks — now runs inside that scope's lock
        window (one acquisition per root, sequential across roots), closing the
        §6 rationale verbatim: "unsynchronized local GC races D-01 count+insert
        (stale counts / false rejections — NFR-004 parity divergence) and can
        delete a record between ``_invalidate_siblings``'s list and set passes
        ⇒ ``KeyError`` blows the whole apply batch". Lock identity:
        ``scope_write_lock`` delegates to :meth:`_scope_lock` — this window
        takes the very same flock on ``<scope_root>/.lock`` that D-01/apply
        hold. Single-acquisition discipline is load-bearing, not stylistic:
        unlike :meth:`_skill_lock`, ``_scope_lock`` carries NO re-entrancy
        bookkeeping (flock is per-fd — a same-thread double acquisition would
        self-deadlock), and the GC path never takes skill locks. Deadlock-free
        because the sole production entry rides service's post-release
        invocation: ``_gc_best_effort`` runs only after apply()'s scope+skill
        locks are released (re-verified at HEAD 608850d — single call site,
        service.py L1121; the triage-era "L676" anchor drifted through the
        US1–US4 refactor but the post-release invariant holds; same window
        shape as :meth:`gc_expired_audit`'s per-scope lock). SQLite
        marking/pruning remains covered by its existing transaction discipline
        (``BEGIN IMMEDIATE``, §6 sqlite clause) — sqlite.py untouched.
        """
        now = datetime.fromisoformat(now_iso.replace("Z", "+00:00"))
        removed = 0
        # T036/Patch E (contract §6 "GC write discipline" pin): root↔scope
        # pairing mirrors :meth:`scope_root` exactly, so the window below locks
        # the SAME flock file (<root>/.lock) that the D-01 propose boundary and
        # the apply batch acquire via scope_write_lock(scope) for these very
        # records. One scope at a time, sequential across roots — never nested
        # with any other lock ⇒ zero new lock ordering; single acquisition is
        # load-bearing because _scope_lock carries no re-entrancy bookkeeping.
        for root, scope in ((self.home, "global"), (self.project, "project")):
            if root is None:
                continue  # disabled project scope — same skip as before the window landed
            pdir = root / "proposals"
            if not pdir.is_dir():
                # read-only probe stays OUTSIDE the lock window — same shape as
                # gc_expired_audit's path check; a missing dir needs no lock.
                continue
            with self._scope_lock(scope):
                for p in pdir.glob("*.json"):
                    try:
                        data = json.loads(p.read_text(encoding="utf-8"))
                    except (ValueError, OSError):
                        continue  # T-6: torn/corrupt proposal file, skip
                    if not isinstance(data, dict):
                        continue
                    # --- phase 1: FR-009 expired marking (knob-independent) -----
                    if data.get("status") == "pending":
                        expires = _proposal_expires_or_none(data.get("expires"))
                        if expires is not None and \
                                now > expires + timedelta(days=_GC_GRACE_DAYS):
                            # lifecycle §1 vocabulary — write the frozen literal,
                            # status key ONLY (non-destructive marking).
                            data["status"] = "expired"
                            atomic_write_text(
                                p, json.dumps(data, ensure_ascii=False, indent=2))
                    # --- phase 2: retention pruning -----------------------------
                    # "the early return gates retention-based pruning only; the
                    # FR-009 expired-marking duty (§2/§6) applies regardless of
                    # retention knobs" — HEAD's `keep_days == 0` gate semantics,
                    # preserved verbatim (predicate below is byte-identical to it).
                    if keep_days == 0:
                        continue
                    if data.get("status") in ("pending",):
                        # Unmarked pendings survive pruning at any knob setting
                        # (lifecycle §2 row 2); a phase-1 mark above already moved
                        # this record past the guard once its boundary was due.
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
