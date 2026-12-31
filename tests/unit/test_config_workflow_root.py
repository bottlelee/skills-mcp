"""Unit tests for the ``workflow_root`` config knob (004/T001; FR-009/FR-025).

Covers data-model.md §8 (Workflow root) and workflow-surface-contracts.md §4:
``MCP_SKILLS_WORKFLOW_ROOT`` is canonicalized (symlinks resolved, non-strict)
ONCE at ``load_config()`` time and frozen in ``Config`` — a mid-life cwd
change can never move the containment boundary. Unset (or empty) ⇒ the
server-process cwd at config load.
"""
from __future__ import annotations

import os
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from mcp_skills.config import load_config


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    """Hermetic ``load_config``: no ambient MCP_SKILLS_* knobs leak in."""
    for key in ("MCP_SKILLS_STORE", "MCP_SKILLS_HOME", "MCP_SKILLS_PROJECT",
                "MCP_SKILLS_DATA", "MCP_SKILLS_PROJECT_SLUG",
                "MCP_SKILLS_WORKFLOW_ROOT"):
        monkeypatch.delenv(key, raising=False)


def test_env_set_is_canonicalized_at_load(tmp_path, monkeypatch):
    """FR-025: the env value is canonicalized (symlinks resolved) at load."""
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    monkeypatch.setenv("MCP_SKILLS_WORKFLOW_ROOT", str(link))

    cfg = load_config()

    assert cfg.workflow_root == real.resolve()
    assert cfg.workflow_root.is_absolute()


def test_unset_defaults_to_cwd_at_load(tmp_path, monkeypatch):
    """FR-009/A4: unset knob ⇒ server-process cwd at config load."""
    target = tmp_path / "cwd-at-load"
    target.mkdir()
    monkeypatch.chdir(target)

    cfg = load_config()

    assert cfg.workflow_root == Path(os.getcwd()).resolve()
    assert cfg.workflow_root == target.resolve()


def test_empty_env_falls_back_to_default_cwd(tmp_path, monkeypatch):
    """Empty string behaves as unset (established ``_get_str`` knob semantics)."""
    target = tmp_path / "cwd-empty"
    target.mkdir()
    monkeypatch.chdir(target)
    monkeypatch.setenv("MCP_SKILLS_WORKFLOW_ROOT", "")

    cfg = load_config()

    assert cfg.workflow_root == target.resolve()


def test_frozen_against_mid_life_cwd_change(tmp_path, monkeypatch):
    """FR-009: canonicalize-once + frozen — a later cwd change cannot move it."""
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    monkeypatch.chdir(first)

    cfg = load_config()
    boundary = cfg.workflow_root
    assert boundary == first.resolve()

    # Mid-life cwd change: the containment boundary must NOT follow.
    monkeypatch.chdir(second)
    assert cfg.workflow_root == boundary
    assert cfg.workflow_root != second.resolve()

    # And the field itself is immutable (frozen dataclass).
    with pytest.raises(FrozenInstanceError):
        cfg.workflow_root = second.resolve()

    # A fresh load re-reads the (new) cwd — canonicalization is per load_config.
    cfg2 = load_config()
    assert cfg2.workflow_root == second.resolve()
    assert cfg2.workflow_root != boundary


def test_relative_env_value_is_made_absolute(tmp_path, monkeypatch):
    """A relative env value is resolved against the load-time cwd."""
    target = tmp_path / "relcwd"
    target.mkdir()
    monkeypatch.chdir(target)
    monkeypatch.setenv("MCP_SKILLS_WORKFLOW_ROOT", "ledgers")

    cfg = load_config()

    assert cfg.workflow_root == (target / "ledgers").resolve()