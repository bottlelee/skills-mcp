"""Test factories shared across the skills MCP server suite.

* :func:`valid_skill_body` — a body containing every ``REQUIRED_SECTIONS`` marker
  so validation emits no missing-section warnings.
* :func:`build_skill_content` — canonical-ready *agent input* (frontmatter + body).
* :func:`make_config` — a ``Config`` built from ``load_config`` with env vars set
  via ``monkeypatch`` (caps, TTLs, retention limits, …).
"""
from __future__ import annotations

import itertools

from mcp_skills.config import load_config
from mcp_skills.store.skill import REQUIRED_SECTIONS

_dir_counter = itertools.count()


def valid_skill_body() -> str:
    """A skill body with every required section (design §3.2 / §7).

    Contains ``適用場景`` and ``步驟`` (``REQUIRED_SECTIONS``) plus the extra
    template sections, so ``validate_create`` / ``validate_update`` add no
    missing-section warnings.
    """
    return (
        "## 適用場景\n"
        "適合在需要壓縮或重啟服務時使用。\n\n"
        "## 前置條件\n"
        "具有管理員權限。\n\n"
        "## 步驟\n"
        "1. 停止服務\n"
        "2. 執行壓縮\n"
        "3. 重啟服務\n\n"
        "## 常見陷阱 / 例外處理\n"
        "若壓縮失敗，檢查磁碟空間是否充足。\n\n"
        "## 禁止事項\n"
        "禁止在生产環境直接删除原始檔案。\n"
    )


def build_skill_content(
    slug: str,
    description: str,
    tags: list[str],
    body: str | None = None,
    **fm_overrides: object,
) -> str:
    """Assemble canonical-ready agent input (frontmatter + body).

    ``name`` defaults to ``slug``; ``description`` and ``tags`` are agent-owned.
    ``fm_overrides`` may supply server-owned keys (``scope`` / ``version`` /
    ``created`` / ``updated``) or anything else — the server rewrites the
    server-owned keys on every write anyway.
    """
    fm = {
        "name": slug,
        "description": description,
        "tags": list(tags) if tags else [],
    }
    fm.update(fm_overrides)

    lines = ["---"]
    for key, value in fm.items():
        if isinstance(value, (list, tuple)):
            lines.append(f"{key}: [{', '.join(str(v) for v in value)}]")
        else:
            lines.append(f"{key}: {value}")
    lines.append("---")
    lines.append("")
    body = body if body is not None else valid_skill_body()
    lines.append(body if body.endswith("\n") else body + "\n")
    return "\n".join(lines) + "\n"


def make_config(monkeypatch, tmp_path_factory, kind: str = "local", **env_overrides):
    """Return a ``Config`` built from ``load_config`` with env set via monkeypatch.

    ``kind`` selects ``local`` (default) or ``sqlite``. ``env_overrides`` maps
    additional env-var names to values applied on top of the sane defaults, so
    tests can pin caps, TTLs, and retention limits (e.g.
    ``MCP_SKILLS_MAX_SKILLS_PER_SCOPE=1``).
    """
    workdir = tmp_path_factory.mktemp(f"cfg{next(_dir_counter)}")
    if kind == "sqlite":
        monkeypatch.setenv("MCP_SKILLS_STORE", "sqlite")
        monkeypatch.setenv("MCP_SKILLS_HOME", str(workdir / "home"))
        monkeypatch.setenv("MCP_SKILLS_DATA", str(workdir / "skills.db"))
        monkeypatch.setenv("MCP_SKILLS_PROJECT_SLUG", "proj")
        monkeypatch.delenv("MCP_SKILLS_PROJECT", raising=False)
    else:
        monkeypatch.setenv("MCP_SKILLS_STORE", "local")
        monkeypatch.setenv("MCP_SKILLS_HOME", str(workdir / "home"))
        monkeypatch.setenv("MCP_SKILLS_PROJECT", str(workdir / "project"))
        monkeypatch.setenv("MCP_SKILLS_DATA", str(workdir / "skills.db"))
        monkeypatch.delenv("MCP_SKILLS_PROJECT_SLUG", raising=False)
    for key, value in env_overrides.items():
        monkeypatch.setenv(key, str(value))
    return load_config()
