"""Shared seeding helpers for the 003 dependency-hardening integration tests.

Some scenarios require stored state that the *hardened* API can no longer
produce through legitimate flows — pre-feature legacy dangling bases (FR-023),
out-of-band corrupt frontmatter (SC-011 / D-14 fail-closed seeds), or corrupted
archived versions (D-08/R3-F01). Those are simulated here by writing the stored
bytes directly per backend, mirroring what out-of-band corruption or a pre-feature
store would look like. The threat model explicitly keeps corrupted states in
scope for fail-closed behaviour (spec NFR-005 / plan Constraints).

Every helper works on BOTH backends with observable-identical end state
(NFR-004): local writes/edits files under the scope root; sqlite executes the
equivalent single-row statement on the shared connection.
"""
from __future__ import annotations

from mcp_skills.store.skill import build_canonical, compute_sha256


def store_raw_skill(service, kind: str, scope: str, skill_id: str,
                    content: str) -> None:
    """Write ``content`` as the CURRENT stored bytes of ``skill_id``.

    Creates the skill record if absent (version 1). Used for legacy-base and
    corrupt-content seeds that bypass propose/apply validation by design.
    """
    if kind == "local":
        from pathlib import Path
        sdir = service.backend.scope_root(scope) / "skills" / skill_id
        sdir.mkdir(parents=True, exist_ok=True)
        (sdir / "skill.md").write_text(content, encoding="utf-8")
    else:
        conn = service.backend._conn()
        existing = conn.execute(
            "SELECT 1 FROM skills WHERE scope=? AND skill_id=?",
            (scope, skill_id)).fetchone()
        if existing:
            conn.execute(
                "UPDATE skills SET content=?, version=version+0, updated=? "
                "WHERE scope=? AND skill_id=?",
                (content, "2026-01-01T00:00:00+00:00", scope, skill_id))
        else:
            conn.execute(
                "INSERT INTO skills(scope, skill_id, content, version,"
                " created, updated) VALUES(?,?,?,?,?,?)",
                (scope, skill_id, content, 1, "2026-01-01T00:00:00+00:00",
                 "2026-01-01T00:00:00+00:00"))


def legacy_base_content(scope: str, skill_id: str, depends_on: list[str],
                        description: str = "legacy base") -> str:
    """Canonical bytes for a stored skill carrying pre-feature dangling edges.

    Built through the real canonicaliser so the stored form is exactly what a
    pre-hardening store would hold (FR-023 grandfathering seeds).
    """
    from tests.helpers import valid_skill_body
    return build_canonical(
        scope=scope, version=1, created="2026-01-01T00:00:00+00:00",
        updated="2026-01-01T00:00:00+00:00", name=skill_id,
        description=description, tags=[], body=valid_skill_body(),
        depends_on=list(depends_on))


def corrupt_fm_content(skill_id: str, raw_dep_line: str = "depends_on: [b]",
                       broken_after: str = 'notes: "unclosed quote\n') -> str:
    """A stored skill whose frontmatter block FAILS strict YAML parsing while
    the RAW block text still declares ``raw_dep_line`` (the SC-011 seed shape:
    ``split_markdown`` silently degrades it to ``fm={}``, skill.py L96–103 —
    detection must not rely on that degradation)."""
    from tests.helpers import valid_skill_body
    fm = (
        "---\n"
        f"name: {skill_id}\n"
        "description: corrupt seed\n"
        "tags: []\n"
        f"{raw_dep_line}\n"
        f"{broken_after}"
        "---\n\n"
    )
    return fm + valid_skill_body()


def nonlist_deps_content(skill_id: str, value: str = "b") -> str:
    """A stored skill whose frontmatter parses but whose ``depends_on`` VALUE
    is structurally broken (non-list) — the second D-14 detection branch
    (extraction raise; today's ``_dependents_of`` silently skips it)."""
    from tests.helpers import valid_skill_body
    fm = (
        "---\n"
        f"name: {skill_id}\n"
        "description: structurally broken deps\n"
        "tags: []\n"
        f"depends_on: {value}\n"
        "---\n\n"
    )
    return fm + valid_skill_body()


def store_raw_version(service, kind: str, scope: str, skill_id: str,
                      version: int, content: str) -> None:
    """Overwrite one stored VERSION row/file (rollback seeds)."""
    if kind == "local":
        from pathlib import Path
        vfile = (service.backend.scope_root(scope) / "skills" / skill_id
                 / "versions" / f"v{version}.md")
        vfile.parent.mkdir(parents=True, exist_ok=True)
        vfile.write_text(content, encoding="utf-8")
    else:
        conn = service.backend._conn()
        conn.execute(
            "UPDATE versions SET content=? WHERE scope=? AND skill_id=?"
            " AND version=?", (content, scope, skill_id, version))


def sha_of(text: str) -> str:
    return compute_sha256(text)