"""US1 integration tests (T013–T016): discover & follow a matching skill.

Dual-backend (``local`` + ``sqlite``) against the service layer — the same
assertions run unchanged on both, proving the domain model is identical
(``data-model.md`` §1–§7). Covers FR-001 (lightweight index), FR-002 (read full
text + history + version), FR-008 (merge_candidates on create) and FR-009
(search filters).
"""
from __future__ import annotations

from mcp_skills.store.skill import split_markdown

from tests.helpers import build_skill_content, valid_skill_body


def _seed(service, scope, slug, description, tags, body=None, **fm_over):
    """propose(create) → apply a skill and return the apply result."""
    content = build_skill_content(slug, description, tags, body, scope=scope, **fm_over)
    p = service.propose(action="create", scope=scope, skill_id=slug,
                        content=content, reason="seed")
    assert p["ok"], p
    return service.apply(p["proposal_id"], session="seed")


def test_index_markdown_lists_metadata_not_body(backend):
    """T013: index lists name/description/tags/ver/runs/updated, contains NO
    body text, and is alphabetical within scope (FR-001 / SC-001)."""
    _, service, _ = backend
    _seed(service, "global", "alpha", "Alpha deployment checklist", ["deploy", "alpha"])
    _seed(service, "global", "beta", "Beta rollback procedure", ["rollback", "beta"])

    idx = service.index_markdown()
    # metadata present
    assert "alpha" in idx and "beta" in idx
    assert "Alpha deployment checklist" in idx
    assert "runs ok/total" in idx
    # NO full body text — required section headers / body lines must not appear
    assert "適用場景" not in idx
    assert "步驟" not in idx
    assert "停止服務" not in idx
    # alphabetical within scope: alpha row before beta row
    assert idx.index("alpha") < idx.index("beta")


def test_read_full_text_history_version(backend):
    """T014: read returns full canonical markdown; history is the version table;
    a specific version resolves; a missing version → None (FR-002)."""
    _, service, _ = backend
    _seed(service, "global", "gamma", "Gamma skill description", ["gamma"])

    full = service._read_skill("global", "gamma")
    assert full is not None
    assert "適用場景" in full and "步驟" in full  # body present
    assert split_markdown(full).frontmatter["version"] == 1

    hist = service._history("global", "gamma")
    assert hist and hist[0]["action"] == "create"
    assert hist[0]["version"] == 1

    v1 = service._version("global", "gamma", 1)
    assert v1 is not None and "適用場景" in v1
    # a version that was never minted (would be VERSION_NOT_FOUND at the resource
    # layer) resolves to None at the service layer
    assert service._version("global", "gamma", 999) is None


def test_search_skills_filters(backend):
    """T015: case-insensitive substring over name+description+tags; scope filter;
    exact multi-value tags filter (all must match); all-empty returns full set
    (FR-009)."""
    _, service, _ = backend
    _seed(service, "global", "alpha", "Alpha deployment checklist", ["deploy", "alpha"])
    _seed(service, "global", "beta", "Beta rollback procedure", ["rollback", "beta"])
    _seed(service, "project", "gamma", "Gamma local check", ["local"])

    # all-empty → full set across enabled scopes (global 2 + project 1)
    all_res = service.search_skills()
    assert len(all_res) == 3

    # case-insensitive substring (matched via description)
    q = service.search_skills(query="DEPLOY")
    assert len(q) == 1 and q[0]["name"] == "alpha"

    # scope filter
    g = service.search_skills(scope="global")
    assert len(g) == 2 and all(r["scope"] == "global" for r in g)

    # exact multi-value tags — all must be present
    both = service.search_skills(tags=["deploy", "alpha"])
    assert len(both) == 1 and both[0]["name"] == "alpha"
    # no skill carries both tags
    assert service.search_skills(tags=["deploy", "rollback"]) == []

    # uri shape
    assert q[0]["uri"] == "skills://skill/global/alpha"


def test_propose_create_returns_merge_candidates(backend):
    """T016: propose(create) returns merge_candidates (required on create),
    flagging the duplicate as evidence (FR-008)."""
    _, service, _ = backend
    _seed(service, "global", "code-review", "Code review and bug finding",
          ["review", "security", "code"])

    proposed = build_skill_content("code-review-tool", "Code review and bug finding",
                                   ["review", "security", "code"], valid_skill_body(),
                                   scope="global")
    p = service.propose(action="create", scope="global", skill_id="code-review-tool",
                        content=proposed, reason="try dedupe")
    assert p["ok"], p

    mc = p["merge_candidates"]
    assert isinstance(mc, list)
    dup = next((c for c in mc if c["relation"] == "duplicate"), None)
    assert dup is not None
    assert dup["name"] == "code-review"
    assert set(dup) == {"scope", "name", "relation", "evidence", "suggestion"}


def test_propose_create_no_overlap_has_empty_merge_candidates(backend):
    """A create with no similar existing skill returns an empty merge list."""
    _, service, _ = backend
    proposed = build_skill_content("brand-new-thing", "Totally unique capability",
                                   ["novelty"], valid_skill_body(), scope="global")
    p = service.propose(action="create", scope="global", skill_id="brand-new-thing",
                        content=proposed, reason="unique")
    assert p["ok"], p
    assert p["merge_candidates"] == []
