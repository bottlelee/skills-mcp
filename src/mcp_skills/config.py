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


def _get_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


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
    runs_limit: int
    max_skills_per_scope: int       # 0 = unlimited
    stale_days: int
    archive_keep_days: int
    http_port: int
    http_token: str | None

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

    return Config(
        store=store,
        home=home,
        project=project,
        data=data_path,
        project_slug=_get_str("MCP_SKILLS_PROJECT_SLUG", None),
        history_limit=_get_int("MCP_SKILLS_HISTORY_LIMIT", 10),
        proposal_ttl_hours=_get_int("MCP_SKILLS_PROPOSAL_TTL_HOURS", 24),
        proposal_keep_days=_get_int("MCP_SKILLS_PROPOSAL_KEEP_DAYS", 14),
        runs_limit=_get_int("MCP_SKILLS_RUNS_LIMIT", 200),
        max_skills_per_scope=_get_int("MCP_SKILLS_MAX_SKILLS_PER_SCOPE", 50),
        stale_days=_get_int("MCP_SKILLS_STALE_DAYS", 90),
        archive_keep_days=_get_int("MCP_SKILLS_ARCHIVE_KEEP_DAYS", 180),
        http_port=_get_int("MCP_SKILLS_HTTP_PORT", 9527),
        http_token=_get_str("MCP_SKILLS_HTTP_TOKEN", None),
    )
