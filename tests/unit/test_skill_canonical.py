"""Unit tests for ``store/skill.py`` (T010–T012).

Pure functions — canonicalisation, hashing and slug validation. Backend-agnostic;
no store instance required.
"""
from __future__ import annotations

import pytest

from mcp_skills.store.skill import (
    FM_ORDER, build_canonical, compute_sha256, split_markdown, validate_slug,
)
from tests.helpers import valid_skill_body


_BODY = valid_skill_body()


def _canonical() -> str:
    return build_canonical(
        scope="global", version=3,
        created="2026-01-01T00:00:00+00:00", updated="2026-01-02T00:00:00+00:00",
        name="my-skill", description="a description", tags=["a", "b"],
        body=_BODY,
    )


def test_split_markdown_roundtrip_and_fm_order():
    """T010: build_canonical → split_markdown round-trips; FM_ORDER preserved."""
    canonical = _canonical()
    parsed = split_markdown(canonical)

    # values survive the round-trip
    assert parsed.frontmatter == {
        "scope": "global", "version": 3,
        "created": "2026-01-01T00:00:00+00:00", "updated": "2026-01-02T00:00:00+00:00",
        "name": "my-skill", "description": "a description", "tags": ["a", "b"],
    }
    assert parsed.body.lstrip("\n").startswith("## 適用場景")
    assert "步驟" in parsed.body

    # frontmatter key order == FM_ORDER (server-owned keys first)
    fm_block = canonical.split("---\n", 1)[1].split("\n---", 1)[0]
    keys = [line.split(":", 1)[0].strip() for line in fm_block.splitlines() if ":" in line]
    assert keys == FM_ORDER


def test_compute_sha256_deterministic():
    """T011a: identical canonical bytes → identical hash; different → different."""
    assert compute_sha256(_canonical()) == compute_sha256(_canonical())
    assert compute_sha256(_canonical()) != compute_sha256(_canonical() + " \n")


def test_server_owned_frontmatter_rewrite_does_not_change_hash():
    """T011b: agent-supplied scope/version/created/updated are rewritten, so they
    do not change the canonical hash."""
    agent_v1 = build_skill_content_like(version=1, created="2026-01-01T00:00:00+00:00",
                                        updated="2026-01-01T00:00:00+00:00")
    agent_v999 = build_skill_content_like(version=999, created="1999-01-01T00:00:00+00:00",
                                          updated="1999-01-01T00:00:00+00:00")

    def canonicalise(raw):
        p = split_markdown(raw)
        return build_canonical(
            scope="global", version=1, created="2026-01-01T00:00:00+00:00",
            updated="2026-01-01T00:00:00+00:00",
            name=p.frontmatter["name"], description=p.frontmatter["description"],
            tags=p.frontmatter["tags"], body=p.body,
        )

    # The two agent inputs differ only in server-owned frontmatter; after
    # canonicalisation (which forces the same server-owned values) the hashes
    # must be identical.
    assert compute_sha256(canonicalise(agent_v1)) == compute_sha256(canonicalise(agent_v999))


def test_agent_owned_values_do_change_hash():
    """The agent-owned description genuinely changes the hash."""
    a = canonicalise_desc("first description")
    b = canonicalise_desc("second description")
    assert compute_sha256(a) != compute_sha256(b)


# --- small builders for the hashing cases ---------------------------------
from tests.helpers import build_skill_content  # noqa: E402


def build_skill_content_like(version, created, updated):
    return build_skill_content(
        "dup-skill", "same description", ["tag"], _BODY,
        scope="global", version=version, created=created, updated=updated,
    )


def canonicalise_desc(description):
    raw = build_skill_content("dup-skill", description, ["tag"], _BODY, scope="global")
    p = split_markdown(raw)
    return build_canonical(
        scope="global", version=1, created="2026-01-01T00:00:00+00:00",
        updated="2026-01-01T00:00:00+00:00",
        name=p.frontmatter["name"], description=p.frontmatter["description"],
        tags=p.frontmatter["tags"], body=p.body,
    )


@pytest.mark.parametrize("slug,expected", [
    ("a", True),                       # single char
    ("abc", True),
    ("my-skill", True),
    ("a1-b2-c3", True),
    ("a" * 64, True),                  # max length (1 + 62 + 1)
    ("", False),                       # empty
    ("-abc", False),                   # leading dash
    ("abc-", False),                  # trailing dash
    ("ABC", False),                    # uppercase
    ("a_b", False),                    # underscore
    ("a b", False),                    # space
    ("a" * 65, False),                 # too long
])
def test_validate_slug(slug, expected):
    """T012: slug matches ^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$."""
    assert validate_slug(slug) is expected
