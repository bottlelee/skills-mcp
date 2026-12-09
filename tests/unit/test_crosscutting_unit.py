"""Cross-cutting unit tests (T041/T042).

* T041 — ``scan_secrets`` warns (does not block) on the documented secret shapes,
  incl. the cloud/SSO formats widened by the boxer review (GitHub / GitLab /
  Slack / Google / Bearer / Stripe live).
* T042 — body size gates: warn > ``BODY_WARN_BYTES`` (20 KB), reject >
  ``BODY_REJECT_BYTES`` (50 KB), for both ``validate_create`` and
  ``validate_update`` (data-model.md ``Skill`` validation rules).
"""
from __future__ import annotations

import pytest

from mcp_skills.store.skill import (
    ParsedSkill,
    BODY_WARN_BYTES,
    BODY_REJECT_BYTES,
    scan_secrets,
    validate_create,
    validate_update,
)

from tests.helpers import valid_skill_body


# --- T041: scan_secrets (FR-016) ------------------------------------------

@pytest.mark.parametrize("text", [
    "key = sk-abcdef1234567890abcd",          # OpenAI-style key
    "AKIAABCDEFGHIJKLMNOP",                    # AWS access key id
    "api_key=supersecretvalue123",             # api key assignment
    "api-key: anothersecretvalue99",           # dash variant
    "password=hunter2xyz",                     # password assignment
    "-----BEGIN RSA PRIVATE KEY-----",         # PEM private key
    "-----BEGIN OPENSSH PRIVATE KEY-----",     # openssh private key
    "ghp_012345678901234567890123456789012345",  # GitHub token (boxer #4)
    "glpat-abcdef0123456789abcd",              # GitLab token (boxer #4)
    "xoxb-1234567890-abcdefABCDEF",            # Slack token (boxer #4)
    "AIza0123456789012345678901234567890ABCD", # Google API key (boxer #4)
    "sk_liv" "e_abcdefghijklmnopqrstuvwx",      # Stripe live key (boxer #4)
    "Authorization: Bearer abcdefghij01234567890123",  # Bearer (boxer #4)
])
def test_scan_secrets_detects_known_patterns(text):
    """FR-016: scan_secrets returns at least one hit for each documented shape."""
    hits = scan_secrets(text)
    assert hits, f"expected a secret hit for {text!r}"


def test_scan_secrets_clean_text_has_no_hits():
    """A benign body produces no secret warnings (no false positives)."""
    assert scan_secrets("## 適用場景\n適合在壓縮服務時使用。") == []


# --- T042: body size gates ------------------------------------------------

def _parsed(body: str) -> ParsedSkill:
    return ParsedSkill(
        frontmatter={"name": "svc", "description": "d", "tags": []},
        body=body,
    )


def test_validate_create_warns_above_warn_threshold():
    """A body between the warn and reject thresholds is *allowed* (ok=True) but
    carries a size warning."""
    body = "x" * (BODY_WARN_BYTES + 1)
    res = validate_create(slug="svc", scope="global", parsed=_parsed(body))
    assert res.ok is True
    assert any("body large" in w for w in res.warnings)
    assert not any("too large" in e for e in res.errors)


def test_validate_create_rejects_above_reject_threshold():
    """A body over the reject threshold fails validation (ok=False, error)."""
    body = "x" * (BODY_REJECT_BYTES + 1)
    res = validate_create(slug="svc", scope="global", parsed=_parsed(body))
    assert res.ok is False
    assert any("body too large" in e for e in res.errors)


def test_validate_create_under_threshold_is_clean():
    """A small body passes with no size warning."""
    res = validate_create(slug="svc", scope="global",
                          parsed=_parsed(valid_skill_body()))
    assert res.ok is True
    assert not any("body large" in w or "too large" in w
                   for w in res.warnings + res.errors)


def test_validate_update_respects_same_gates():
    """``validate_update`` applies the identical warn/reject thresholds."""
    warn_body = "y" * (BODY_WARN_BYTES + 1)
    warn_res = validate_update(slug="svc", parsed=_parsed(warn_body))
    assert warn_res.ok is True and any("body large" in w for w in warn_res.warnings)

    reject_body = "y" * (BODY_REJECT_BYTES + 1)
    reject_res = validate_update(slug="svc", parsed=_parsed(reject_body))
    assert reject_res.ok is False and any("body too large" in e for e in reject_res.errors)
