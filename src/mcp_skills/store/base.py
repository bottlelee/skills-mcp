"""Backend-abstract domain models and the :class:`StoreBackend` interface.

Both concrete backends (LocalFS, SQLite) implement the same interface so the
service layer in ``server.py`` is backend-agnostic. Domain objects are keyed by
``(scope, skill_id)`` (design §3.8). Content is always stored as plain TEXT
(canonical markdown / JSONL), so the store is git-friendly and exportable.
"""
from __future__ import annotations

import abc
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Iterator, Literal

Scope = Literal["global", "project"]


@dataclass
class SkillRow:
    scope: str
    skill_id: str
    version: int
    created: str
    updated: str
    description: str
    content: str          # canonical bytes


@dataclass
class VersionRecord:
    version: int
    ts: str
    action: str
    reason: str
    source: str
    session: str
    prev_sha256: str
    content_sha256: str


@dataclass
class RunRecord:
    ts: str
    outcome: str
    notes: str
    session: str


@dataclass
class Proposal:
    id: str
    status: str
    created: str
    expires: str
    action: str
    scope: str
    skill_id: str
    reason: str
    session: str
    base_sha256: str
    content_sha256: str
    content: str | None
    diff: str
    warnings: list[str] = field(default_factory=list)
    applied_at: str | None = None
    target_scope: str | None = None   # for `move`


class StoreBackend(abc.ABC):
    """Storage primitives. The service layer orchestrates propose/apply."""

    # --- read -----------------------------------------------------------
    @abc.abstractmethod
    def list_skill_ids(self, scope: str) -> list[str]:
        ...

    @abc.abstractmethod
    def get_skill(self, scope: str, skill_id: str) -> SkillRow | None:
        ...

    @abc.abstractmethod
    def get_run_stats(self, scope: str, skill_id: str) -> dict:
        ...

    @abc.abstractmethod
    def get_version(self, scope: str, skill_id: str, version: int) -> str | None:
        ...

    @abc.abstractmethod
    def get_history(self, scope: str, skill_id: str) -> list[dict]:
        ...

    @abc.abstractmethod
    def get_recent_runs(self, scope: str, skill_id: str, n: int) -> list[dict]:
        """Return the last ``n`` run records (chronological order)."""
        ...

    @abc.abstractmethod
    def get_proposal(self, proposal_id: str) -> dict | None:
        ...

    @abc.abstractmethod
    def list_proposals(self, scope: str | None = None) -> list[dict]:
        ...

    @abc.abstractmethod
    def list_archives(self, scope: str) -> list[dict]:
        ...

    @abc.abstractmethod
    def get_archive(self, scope: str, key: str) -> dict | None:
        ...

    @abc.abstractmethod
    def get_archive_digest(self, scope: str, key: str) -> str | None:
        """Recorded content digest (data-model §5 ``content_sha256``) of one archived
        entry — the ADDITIVE SIDE-READ companion to :meth:`get_archive` that lets the
        D-05 prepare step (service.py ``_prepare_restore``, T044) read an archive's
        content AND its recorded digest together inside the apply serialization
        boundary while ``get_archive``'s observable ``{key, scope, content}`` contract
        stays byte-unchanged on both backends (frozen #12 reserved alternative —
        mechanism picked as side-read so no existing surface changes shape).

        ``None`` means "no usable recorded digest": a legacy archive lacking the field
        (native under either schema era), an absent archive record, or a corrupt /
        non-string stored value. Per contracts/dependency-validation.md §5 step 4 and
        spec A6 a caller must NEVER treat ``None`` as a refusal source — it routes to
        proceed-with-warning; only a positive recorded-vs-stored mismatch may refuse."""

    @abc.abstractmethod
    def count_active(self, scope: str) -> int:
        ...

    # --- write ----------------------------------------------------------
    @abc.abstractmethod
    def put_skill(self, scope: str, skill_id: str, content: str,
                  version: int, created: str, updated: str) -> None:
        """Write skill.md + versions/v<N>.md; prune old versions."""
        ...

    @abc.abstractmethod
    def append_history(self, scope: str, skill_id: str, record: dict) -> None:
        ...

    @abc.abstractmethod
    def append_run(self, scope: str, skill_id: str, record: dict) -> None:
        """Append a run; ring-buffer prune to limit."""
        ...

    @abc.abstractmethod
    def create_proposal(self, proposal: dict) -> None:
        ...

    @abc.abstractmethod
    def set_proposal_status(self, proposal_id: str, status: str,
                            **extra) -> None:
        ...

    @abc.abstractmethod
    def append_audit(self, records: list[dict]) -> None:
        ...

    @abc.abstractmethod
    def archive_skill(self, scope: str, skill_id: str, key: str) -> str:
        """Snapshot the active skill (content + history + runs + versions) into
        the archive, remove it from the active set, and return its content."""
        ...

    @abc.abstractmethod
    def remove_skill(self, scope: str, skill_id: str) -> None:
        """Drop an active skill (and its versions/runs) from one scope without
        archiving. Used by ``move`` to empty the source scope."""
        ...

    @abc.abstractmethod
    def restore_skill(self, scope: str, key: str, prepared: dict) -> dict:
        """Restore an archived skill as a brand-new version and return
        ``{skill_id, version, content}``.

        T045/D-05 unified write: ``prepared`` is the single service-prepared canonical
        payload from :meth:`SkillsService._prepare_restore` (service.py — seven gates,
        all reads/validations complete before this call). Backends MUST write exactly
        that prepared payload — never re-fetch or re-parse the archive for the written
        content (a degraded value would have been refused in prepare already) — and both
        must carry a history/versions row for the freshly minted version (FR-014; local's
        ``append_history`` mirrors sqlite's minted versions-row block)."""
        ...

    @abc.abstractmethod
    def materialize_index(self, scope: str, markdown: str) -> None:
        """Persist the generated index for ``scope`` (local writes ``index.md``;
        sqlite computes the index on read and is a no-op)."""
        ...

    # --- gc -------------------------------------------------------------
    @abc.abstractmethod
    def gc_expired_proposals(self, keep_days: int, now_iso: str) -> int:
        ...

    @abc.abstractmethod
    def gc_expired_archives(self, keep_days: int, now_iso: str) -> int:
        ...

    @abc.abstractmethod
    def gc_expired_audit(self, keep_days: int, now_iso: str) -> int:
        """Prune audit records older than ``keep_days`` (0 = keep forever)."""
        ...

    # --- locking --------------------------------------------------------
    @contextmanager
    def skill_write_lock(self, scope: str, skill_id: str) -> Iterator[None]:
        """Serialise read-validate-write for a single skill.

        The default is a no-op; concrete backends that need real serialisation
        (local via flock, sqlite via ``BEGIN IMMEDIATE``) override this.
        """
        yield None

    @contextmanager
    def scope_write_lock(self, scope: str) -> Iterator[None]:
        """Serialise scope-level writes (index rewrite + audit append).

        The default is a no-op; see :meth:`skill_write_lock`.
        """
        yield None

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """One atomic transaction spanning a whole ``apply`` (T-1 / T-7).

        The default is a no-op: concrete backends that commit per call (sqlite)
        override this to run the entire apply in a single transaction, while
        backends that already serialise + write atomically (local) need none.
        """
        yield None
