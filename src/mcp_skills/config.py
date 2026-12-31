"""Environment-variable configuration for the skills MCP server.

All knobs are documented in docs/design.md §8. Values are parsed lazily at
import time; tests may monkeypatch ``os.environ`` and rebuild via
:func:`load_config`.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

Scope = Literal["global", "project"]


def _get_int(name: str, default: int, lo: int | None = None,
             hi: int | None = None) -> int:
    """Parse an env int, falling back to ``default`` on garbage.

    Clamps to ``[lo, hi]`` when given (design §8 / review T-12). ``0`` is a
    meaningful sentinel for the *limit* knobs (``0 = unlimited``); ``lo`` is
    used to reject the negative values that would otherwise disable pruning,
    bypass the capacity cap, or expire proposals instantly.
    """
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    if lo is not None and value < lo:
        value = lo
    if hi is not None and value > hi:
        value = hi
    return value


def _get_str(name: str, default: str | None) -> str | None:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    return raw


@dataclass(frozen=True)
class Config:
    store: Literal["local", "sqlite"]
    home: Path                      # local: global scope root
    project: Path | None            # local: project scope root (host path)
    data: Path                      # sqlite: db file path
    project_slug: str | None        # sqlite: project scope slug
    history_limit: int
    proposal_ttl_hours: int
    proposal_keep_days: int
    audit_keep_days: int
    runs_limit: int
    max_skills_per_scope: int       # 0 = unlimited
    max_pending_proposals_per_scope: int   # FR-010; 0 = unlimited (explicit operator choice only)
    stale_days: int
    archive_keep_days: int
    http_port: int
    http_token: str | None
    # body size gates (design §3.11 item 3): warn threshold and hard-reject
    # threshold in bytes. ``warn > reject`` fails config load (see
    # ``load_config``) — a body can never be "too large to store" while still
    # fitting the warning band.
    body_warn_bytes: int
    body_reject_bytes: int
    # FR-009 containment root for feature ledgers (FR-025 knob
    # ``MCP_SKILLS_WORKFLOW_ROOT``). Canonicalized (symlinks resolved) ONCE at
    # ``load_config()`` time and frozen here — a mid-life cwd change can never
    # move the containment boundary (data-model.md §8).
    workflow_root: Path

    # --- derived helpers -------------------------------------------------
    @property
    def project_enabled(self) -> bool:
        """Project scope is usable only when the backend provides it.

        local mode needs ``MCP_SKILLS_PROJECT``; sqlite mode needs
        ``MCP_SKILLS_PROJECT_SLUG``.
        """
        if self.store == "sqlite":
            return self.project_slug is not None
        return self.project is not None

    def archive_dir(self, scope_root: Path) -> Path:
        return scope_root / "archive"

    def is_enabled_scope(self, scope: Scope) -> bool:
        return scope == "global" or self.project_enabled


def load_config() -> Config:
    env = os.environ
    home = Path(env.get("MCP_SKILLS_HOME") or Path.home() / ".mcp-skills")
    store = _get_str("MCP_SKILLS_STORE", "local") or "local"
    if store not in ("local", "sqlite"):
        raise ValueError(f"unknown MCP_SKILLS_STORE={store!r} (want local|sqlite)")

    project = None
    if store == "local":
        p = _get_str("MCP_SKILLS_PROJECT", None)
        project = Path(p) if p else None

    data = _get_str("MCP_SKILLS_DATA", None)
    if data is None:
        data = str(home / "skills.db")
    data_path = Path(data)

    # FR-009/FR-025 (data-model.md §8; workflow-surface-contracts.md §4):
    # containment root for feature ledgers. Canonicalized (symlinks resolved,
    # non-strict) ONCE here — the frozen ``Config`` guarantees a mid-life cwd
    # change can never move the boundary. Default = server-process cwd at
    # config load (A4/OQ-008: unset ⇒ cwd).
    workflow_raw = _get_str("MCP_SKILLS_WORKFLOW_ROOT", None)
    workflow_root = Path(workflow_raw or Path.cwd()).resolve()

    # Body size gates (design §3.11 item 3). Cross-check fail-closed, same
    # style as the unknown-STORE check above: a warn threshold above the
    # reject threshold would be self-contradictory (everything rejected would
    # also be "warned"), so refuse to load.
    body_warn_bytes = _get_int("MCP_SKILLS_BODY_WARN_BYTES", 32 * 1024, lo=1024)
    body_reject_bytes = _get_int("MCP_SKILLS_BODY_REJECT_BYTES", 50 * 1024, lo=1024)
    if body_warn_bytes > body_reject_bytes:
        raise ValueError(
            f"MCP_SKILLS_BODY_WARN_BYTES ({body_warn_bytes}) must not exceed "
            f"MCP_SKILLS_BODY_REJECT_BYTES ({body_reject_bytes})")

    return Config(
        store=store,
        home=home,
        project=project,
        data=data_path,
        project_slug=_get_str("MCP_SKILLS_PROJECT_SLUG", None),
        history_limit=_get_int("MCP_SKILLS_HISTORY_LIMIT", 10, lo=0),
        proposal_ttl_hours=_get_int("MCP_SKILLS_PROPOSAL_TTL_HOURS", 24, lo=1),
        # Retention knobs default to 0 = retention-based pruning disabled
        # (unlimited; data-model.md §6 "default change only"). Positive values
        # keep the established GC age-cutoff semantics unchanged. C-0 citation
        # rule: quoting contracts/proposal-lifecycle-contracts.md §5 verbatim —
        # "the early return gates retention-based pruning only; the FR-009
        # expired-marking duty (§2/§6) applies regardless of retention knobs".
        proposal_keep_days=_get_int("MCP_SKILLS_PROPOSAL_KEEP_DAYS", 0, lo=0),
        audit_keep_days=_get_int("MCP_SKILLS_AUDIT_KEEP_DAYS", 0, lo=0),
        runs_limit=_get_int("MCP_SKILLS_RUNS_LIMIT", 200, lo=0),
        max_skills_per_scope=_get_int("MCP_SKILLS_MAX_SKILLS_PER_SCOPE", 50, lo=0),
        # FR-010 pending cap (T034 / data-model.md §6 row 1; error catalog §3.1
        # row 1): maximum unresolved proposals per scope — counting class =
        # live-pending ∪ expired-marked-unpruned (data-model.md §4). Default
        # 500 (spec A3); `lo=0` clamps negatives to 0 (lifecycle §3); `0` =
        # unlimited ONLY as an explicit operator choice. Enforcement lives in
        # the service.py propose critical section — count+insert inside ONE
        # atomic unit (plan D-01 / UV-a). Naming parallels the active-skill knob
        # (constitution §V convention; error catalog §3.1 row 1).
        max_pending_proposals_per_scope=_get_int(
            "MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE", 500, lo=0),
        stale_days=_get_int("MCP_SKILLS_STALE_DAYS", 90, lo=0),
        archive_keep_days=_get_int("MCP_SKILLS_ARCHIVE_KEEP_DAYS", 180, lo=0),
        http_port=_get_int("MCP_SKILLS_HTTP_PORT", 9527, lo=1, hi=65535),
        http_token=_get_str("MCP_SKILLS_HTTP_TOKEN", None),
        body_warn_bytes=body_warn_bytes,
        body_reject_bytes=body_reject_bytes,
        workflow_root=workflow_root,
    )
