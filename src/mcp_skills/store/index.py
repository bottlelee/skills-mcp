"""Index generation and eviction-candidate classification (design §3.7 / §3.10).

The same generator backs both the materialised ``index.md`` (local mode) and
the ``skills://index`` resource (both modes). Skills are listed **alphabetically
within each scope** (review F5) — the index is a matching table, not a ranking.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

CAP_PRESSURE_RATIO = 0.9      # fixed (design §3.10)
MAX_EVICTION_CANDIDATES = 10


@dataclass
class EvictionCandidate:
    name: str
    uri: str
    signal: Literal["never_run", "stale", "failing"]
    runs: dict
    last_run: str | None
    created: str
    updated: str


def _parse_ts(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def classify_signal(stats: dict, stale_days: int, now: datetime) -> str | None:
    """Return highest-priority quality signal for a skill (design §3.10).

    Priority: never_run > stale > failing.
    """
    total = stats.get("total", 0)
    if total == 0:
        return "never_run"
    last_run = _parse_ts(stats.get("last_run"))
    if last_run is not None and (now - last_run).days > stale_days:
        return "stale"
    success = stats.get("success", 0)
    if total >= 3 and (success / total) < 0.5:
        return "failing"
    return None


def _fail_rate(c: EvictionCandidate) -> float:
    r = c.runs
    total = r.get("total", 0) or 0
    return (r.get("success", 0) or 0) / total if total else 0.0


def eviction_candidates(
    scope: str,
    scope_skills: list[dict],
    stale_days: int,
    now: datetime,
    limit: int = MAX_EVICTION_CANDIDATES,
) -> list[EvictionCandidate]:
    """Ordered eviction-candidate list for one scope (evidence only).

    Ordering: never_run (created asc) → stale (last_run asc) → failing
    (success-rate asc); capped at ``limit``.
    """
    buckets: dict[str, list[EvictionCandidate]] = {
        "never_run": [],
        "stale": [],
        "failing": [],
    }
    for s in scope_skills:
        sig = classify_signal(s["stats"], stale_days, now)
        if not sig:
            continue
        buckets[sig].append(EvictionCandidate(
            name=s["name"],
            uri=f"skills://skill/{scope}/{s['name']}",
            signal=sig,
            runs=s["stats"],
            last_run=s["stats"].get("last_run"),
            created=s["created"],
            updated=s["updated"],
        ))

    never_run = sorted(buckets["never_run"], key=lambda c: c.created)
    stale = sorted(buckets["stale"], key=lambda c: c.last_run or "")
    failing = sorted(buckets["failing"], key=_fail_rate)
    ordered = (never_run + stale + failing)[:limit]
    # de-dupe by name, preserving order
    seen: set[str] = set()
    unique: list[EvictionCandidate] = []
    for c in ordered:
        if c.name not in seen:
            seen.add(c.name)
            unique.append(c)
    return unique


def _stats_cell(stats: dict) -> str:
    total = stats.get("total", 0)
    return f"{stats.get('success',0)}/{total}"


def _fmt_tags(tags: list[str]) -> str:
    return ", ".join(tags) if tags else "-"


def _cell(value) -> str:
    """Escape a value for a single markdown table cell (T-8).

    Neutralise the pipe that would open a new column and the newline(s) that
    would inject an extra row — a malicious ``tags`` entry like
    ``x\n| INJECTION | row |`` must stay inside its own cell.
    """
    return (
        str(value)
        .replace("|", "\\|")
        .replace("\r\n", " ")
        .replace("\r", " ")
        .replace("\n", " ")
    )


def generate_index(
    *,
    config,
    scopes: dict[str, list[dict]],
    pending_proposals: list[dict],
    now_iso: str,
) -> str:
    """Render the full index markdown for both scopes (design §3.7)."""
    cap = config.max_skills_per_scope
    stale_days = config.stale_days
    now = datetime.now(timezone.utc)

    lines: list[str] = []
    lines.append("# Skills Index")
    lines.append(f"> auto-generated · {now_iso}")
    lines.append(
        "> 任務開始前查此表找匹配 skill；執行完 skill 後 record_skill_run "
        "並按 policy 決定是否演進"
    )

    if cap > 0:
        parts = []
        for scope in ("global", "project"):
            if scope == "project" and not config.project_enabled:
                continue
            count = len(scopes.get(scope, []))
            parts.append(f"{scope} {count}/{cap}")
        if parts:
            lines.append("> capacity: " + " · ".join(parts))

    for scope in ("global", "project"):
        if scope == "project" and not config.project_enabled:
            continue
        skills = sorted(scopes.get(scope, []), key=lambda s: s["name"].lower())
        count = len(skills)
        header = f"{scope} ({count}/{cap})" if cap > 0 else scope
        lines.append("")
        lines.append(f"## {header}")
        if not skills:
            lines.append("_（空）_")
            continue
        lines.append("| skill | description | ver | tags | runs ok/total | updated | read |")
        lines.append("|---|---|---|---|---|---|---|")
        for s in skills:
            name = _cell(s.get("name", ""))
            desc = _cell(s.get("description") or "")
            tags = _cell(_fmt_tags(s.get("tags") or []))
            uri = _cell(f"skills://skill/{scope}/{s.get('name', '')}")
            lines.append(
                f"| {name} | {desc} | {_cell(s['version'])} | {tags} | "
                f"{_cell(_stats_cell(s['stats']))} | {_cell(s['updated'])} | "
                f"{uri} |"
            )

    if cap > 0:
        pressure = [
            scope for scope in ("global", "project")
            if (scope == "global" or config.project_enabled)
            and len(scopes.get(scope, [])) >= int(cap * CAP_PRESSURE_RATIO)
        ]
        if pressure:
            lines.append("")
            lines.append("## cap pressure（僅當任一 enabled scope ≥90% cap 時出現，§3.10）")
            seen: set[str] = set()
            for scope in pressure:
                count = len(scopes.get(scope, []))
                lines.append(
                    f"- {scope} {count}/{cap} (≥90%) "
                    "— eviction candidates（僅證據，淘汰一律兩段式審批）:")
                for c in eviction_candidates(scope, scopes.get(scope, []),
                                             stale_days, now):
                    if c.name in seen:
                        continue
                    seen.add(c.name)
                    r = c.runs
                    ok = r.get("success", 0) or 0
                    total = r.get("total", 0) or 0
                    if c.signal == "stale":
                        tail = f"last_run {_cell(c.last_run or '')}"
                    else:
                        tail = f"created {_cell(c.created)}"
                    lines.append(
                        f"  - `{_cell(c.name)}` — {c.signal} · "
                        f"runs {ok}/{total} · {tail}"
                    )

    if pending_proposals:
        lines.append("")
        lines.append(f"## pending proposals ({len(pending_proposals)})")
        for p in pending_proposals:
            lines.append(
                f"- {_cell(p['id'])}: {_cell(p.get('action','?'))} "
                f"{_cell(p.get('skill_id','?'))} ({_cell(p.get('scope','?'))}) "
                f"— {_cell(p.get('reason',''))} · "
                f"expires {_cell(p.get('expires',''))}"
            )

    return "\n".join(lines) + "\n"
