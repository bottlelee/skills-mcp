"""Unit tests for the ``depends_on`` frontmatter support (FR-001 / FR-002).

Covers: parsing/extraction of ``depends_on``, canonical preservation,
and create/update validation of the ``depends_on`` value.
"""
from __future__ import annotations

import pytest

from mcp_skills.store.skill import (
    ParsedSkill, ValidationResult, build_canonical, extract_depends_on,
    parse_depends_on_value, split_markdown, validate_create, validate_update,
)
from tests.helpers import build_skill_content, valid_skill_body


# --- parse_depends_on_value / extract_depends_on -------------------------

def test_parse_depends_on_value_valid_list():
    assert parse_depends_on_value(["b", "c"]) == ["b", "c"]
    assert parse_depends_on_value([]) == []
    assert parse_depends_on_value(None) == []


def test_parse_depends_on_value_rejects_non_list():
    with pytest.raises(ValueError):
        parse_depends_on_value("b")
    with pytest.raises(ValueError):
        parse_depends_on_value({"b"})


def test_parse_depends_on_value_rejects_bad_entries():
    with pytest.raises(ValueError):
        parse_depends_on_value([123])
    with pytest.raises(ValueError):
        parse_depends_on_value(["B"])          # uppercase -> invalid slug
    with pytest.raises(ValueError):
        parse_depends_on_value(["b", "not a slug"])


def test_extract_depends_on_absent():
    parsed = split_markdown(build_skill_content("a", "d", [], valid_skill_body()))
    assert extract_depends_on(parsed) == []


def test_extract_depends_on_present_and_deduped():
    content = build_skill_content(
        "a", "d", [], valid_skill_body(), depends_on=["b", "c", "b"])
    parsed = split_markdown(content)
    assert extract_depends_on(parsed) == ["b", "c"]


def test_extract_depends_on_invalid_raises():
    content = build_skill_content(
        "a", "d", [], valid_skill_body(), depends_on=["B"])
    parsed = split_markdown(content)
    with pytest.raises(ValueError):
        extract_depends_on(parsed)


# --- build_canonical preserves depends_on ---------------------------------

def test_build_canonical_preserves_depends_on():
    canonical = build_canonical(
        scope="global", version=1,
        created="2026-01-01T00:00:00+00:00", updated="2026-01-01T00:00:00+00:00",
        name="a", description="d", tags=[], body=valid_skill_body(),
        depends_on=["b", "c"])
    parsed = split_markdown(canonical)
    assert parsed.frontmatter["depends_on"] == ["b", "c"]


def test_build_canonical_omits_depends_on_when_none():
    canonical = build_canonical(
        scope="global", version=1,
        created="2026-01-01T00:00:00+00:00", updated="2026-01-01T00:00:00+00:00",
        name="a", description="d", tags=[], body=valid_skill_body())
    parsed = split_markdown(canonical)
    assert "depends_on" not in parsed.frontmatter


# --- validation ------------------------------------------------------------

def _create_parsed(fm_overrides: dict) -> ParsedSkill:
    content = build_skill_content(
        "a", "d", [], valid_skill_body(), **fm_overrides)
    return split_markdown(content)


def test_validate_create_accepts_valid_depends_on():
    res = validate_create(
        slug="a", scope="global",
        parsed=_create_parsed({"depends_on": ["b"]}))
    assert res.ok, res.errors


def test_validate_create_rejects_non_list_depends_on():
    res = validate_create(
        slug="a", scope="global",
        parsed=_create_parsed({"depends_on": "b"}))
    assert not res.ok
    assert any("must be a list" in e for e in res.errors)


def test_validate_create_rejects_non_string_entry():
    res = validate_create(
        slug="a", scope="global",
        parsed=_create_parsed({"depends_on": [123]}))
    assert not res.ok
    assert any("must be strings" in e for e in res.errors)


def test_validate_create_rejects_invalid_slug_entry():
    res = validate_create(
        slug="a", scope="global",
        parsed=_create_parsed({"depends_on": ["B"]}))
    assert not res.ok
    assert any("not a valid skill id" in e for e in res.errors)


def test_validate_create_rejects_self_reference():
    res = validate_create(
        slug="a", scope="global",
        parsed=_create_parsed({"depends_on": ["a"]}))
    assert not res.ok
    assert any("own id" in e for e in res.errors)


def test_validate_update_rejects_invalid_depends_on():
    content = build_skill_content(
        "a", "d", [], valid_skill_body(), depends_on=["b"])
    parsed = split_markdown(content)
    res = validate_update(slug="a", parsed=parsed)
    assert res.ok, res.errors
    bad = split_markdown(
        build_skill_content("a", "d", [], valid_skill_body(), depends_on="b"))
    res2 = validate_update(slug="a", parsed=bad)
    assert not res2.ok
