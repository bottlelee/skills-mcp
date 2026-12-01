"""US2 validation unit tests (T025).

The pre-apply validation-gate assessment (:func:`validation_assessment`) is a pure
function so it can be pinned in isolation; it decides whether an update proposal is
surfaced as *validated* or *unvalidated* (secrets/warnings) before the user consents
(FR-007 / FR-016).
"""
from __future__ import annotations

import pytest

from mcp_skills.service import validation_assessment
from mcp_skills.store.skill import scan_secrets, validate_update
from mcp_skills.store.skill import ParsedSkill


@pytest.mark.parametrize("text,patterns", [
    ("sk-abcdef1234567890abcd", ["sk-"]),                 # OpenAI-style key
    ("AKIAABCDEFGHIJKLMNOP", ["AKIA"]),                   # AWS access key id
    ("api_key=supersecretvalue123", ["api_key"]),         # api key assignment
    ("password=hunter2xyz", ["password"]),                # password assignment
    ("-----BEGIN RSA PRIVATE KEY-----", ["PEM"]),         # PEM private key
])
def test_scan_secrets_detects_known_patterns(text, patterns):
    """FR-016: scan_secrets warns (does not block) on the documented secret shapes."""
    hits = scan_secrets(text)
    assert hits, f"expected a secret hit for {patterns}"


def test_assessment_flags_secrets_as_unvalidated():
    """A warning (e.g. a secret) makes the proposal unvalidated — no silent apply."""
    assessment = validation_assessment(["potential secret detected: sk-…"])
    assert assessment["validated"] is False
    assert assessment["has_secrets"] is True
    assert assessment["warnings"]


def test_assessment_clean_is_validated():
    """No warnings → validated True; still a well-formed assessment object."""
    assessment = validation_assessment([])
    assert assessment["validated"] is True
    assert assessment["has_secrets"] is False
    assert assessment["warnings"] == []


def test_update_with_secret_produces_warning():
    """An update proposal whose body contains a secret surfaces a secret warning
    via validate_update (the same warnings fed into the validation assessment)."""
    body = "## 適用場景\nx\n\n## 步驟\n1. token = 'sk-abcdef1234567890abcd'\n"
    res = validate_update(slug="svc", parsed=ParsedSkill(
        frontmatter={"name": "svc", "description": "d", "tags": []}, body=body))
    assert any("secret" in w.lower() for w in res.warnings)
    assert validation_assessment(res.warnings)["has_secrets"] is True
