"""Cross-cutting unit tests (T041/T042).

* T041 — ``scan_secrets`` warns (does not block) on the documented secret shapes,
  incl. the cloud/SSO formats widened by the boxer review (GitHub / GitLab /
  Slack / Google / Bearer / Stripe live).
* T042 — body size gates: warn > ``BODY_WARN_BYTES`` (32 KB default),
  reject > ``BODY_REJECT_BYTES`` (50 KB default), for both ``validate_create``
  and ``validate_update`` (data-model.md ``Skill`` validation rules).
  Thresholds are overridable per call (``body_warn_bytes`` /
  ``body_reject_bytes``) and via config
  (``MCP_SKILLS_BODY_WARN_BYTES`` / ``MCP_SKILLS_BODY_REJECT_BYTES``;
  design §3.11 item 3).
"""
from __future__ import annotations

import pytest

from mcp_skills.config import load_config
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


# --- T042b: configurable body size gates (design §3.11 item 3) -------------

def test_validate_create_overrides_warn_threshold():
    """Explicit ``body_warn_bytes`` overrides the module default: a 200-byte
    body warns (and still passes) when the warn threshold is lowered to 100."""
    res = validate_create(slug="svc", scope="global",
                          parsed=_parsed("x" * 200),
                          body_warn_bytes=100)
    assert res.ok is True
    assert any("body large" in w and "> 100" in w for w in res.warnings)
    assert not any("too large" in e for e in res.errors)


def test_validate_update_overrides_both_thresholds():
    """``validate_update`` honours both overrides: 200 bytes > reject=150 is
    a hard error; the same body under the defaults is merely fine."""
    res = validate_update(slug="svc", parsed=_parsed("x" * 200),
                          body_warn_bytes=100, body_reject_bytes=150)
    assert res.ok is False
    assert any("body too large" in e and "> 150" in e for e in res.errors)

    # Without overrides the same 200-byte body is under both defaults.
    default_res = validate_update(slug="svc", parsed=_parsed("x" * 200))
    assert default_res.ok is True
    assert not any("body large" in w for w in default_res.warnings)
    assert not any("too large" in e for e in default_res.errors)


def _hermetic_body_env(monkeypatch):
    """Drop ambient body-gate knobs so defaults are observable."""
    monkeypatch.delenv("MCP_SKILLS_BODY_WARN_BYTES", raising=False)
    monkeypatch.delenv("MCP_SKILLS_BODY_REJECT_BYTES", raising=False)


def test_config_body_gate_defaults(monkeypatch):
    """Unset knobs ⇒ the documented defaults (warn 32 KB, reject 50 KB),
    matching the module constants."""
    _hermetic_body_env(monkeypatch)
    cfg = load_config()
    assert cfg.body_warn_bytes == BODY_WARN_BYTES == 32 * 1024
    assert cfg.body_reject_bytes == BODY_REJECT_BYTES == 50 * 1024


def test_config_body_gate_env_override(monkeypatch):
    """``MCP_SKILLS_BODY_WARN_BYTES`` / ``MCP_SKILLS_BODY_REJECT_BYTES``
    override the frozen ``Config`` fields."""
    _hermetic_body_env(monkeypatch)
    monkeypatch.setenv("MCP_SKILLS_BODY_WARN_BYTES", "4096")
    monkeypatch.setenv("MCP_SKILLS_BODY_REJECT_BYTES", "8192")

    cfg = load_config()

    assert cfg.body_warn_bytes == 4096
    assert cfg.body_reject_bytes == 8192


def test_config_body_gate_lo_clamps(monkeypatch):
    """Sub-1024 values clamp to ``lo=1024`` (a zero warn threshold would
    warn on every body; a zero reject threshold would store nothing)."""
    _hermetic_body_env(monkeypatch)
    monkeypatch.setenv("MCP_SKILLS_BODY_WARN_BYTES", "7")
    monkeypatch.setenv("MCP_SKILLS_BODY_REJECT_BYTES", "-5")

    cfg = load_config()

    assert cfg.body_warn_bytes == 1024
    assert cfg.body_reject_bytes == 1024


def test_config_body_gate_warn_above_reject_fails(monkeypatch):
    """warn > reject is self-contradictory ⇒ fail-closed at load (same
    style as the unknown-STORE check)."""
    _hermetic_body_env(monkeypatch)
    monkeypatch.setenv("MCP_SKILLS_BODY_WARN_BYTES", "4096")
    monkeypatch.setenv("MCP_SKILLS_BODY_REJECT_BYTES", "2048")

    with pytest.raises(ValueError, match="BODY_WARN_BYTES"):
        load_config()
