"""T002 — fixture-usability probe for the dual-backend ``workflow`` fixture.

Rule-12a evidence (r022): the ``workflow`` fixture in ``tests/conftest.py``
must (a) yield a workflow root that is a ``tmp_path`` subdirectory, (b) inject
``MCP_SKILLS_WORKFLOW_ROOT`` carrying that root's exact value, and (c) reuse
the ``backend`` fixture's env verbatim — FR-024 parity by construction (the
store env vars are exactly the ones ``backend`` set, and the workflow root
lives in an isolated tmp subtree, never beneath a store dir).

Dual-backend parametrization rides in via ``workflow`` → ``backend``: every leg
below runs twice (``local-backend``, ``sqlite-backend``) with no parameterization
declared here.
"""
from __future__ import annotations

import os
from pathlib import Path


def test_workflow_root_under_tmp_path_env_injected(workflow, tmp_path):
    """(a)+(b): root is a tmp_path subdirectory; the env var carries its value."""
    root, kind = workflow
    assert kind in ("local", "sqlite"), kind
    assert root.is_relative_to(tmp_path), f"{root} is not under {tmp_path}"
    # Side-effect-free fixture (D-16/T010 hermeticity): pointing the knob at a
    # path must NOT create anything — the ledger layer creates dirs at
    # run_dispatched time only.
    assert not root.exists(), (
        f"workflow fixture created {root}; construction must stay side-effect-free"
    )
    assert os.environ.get("MCP_SKILLS_WORKFLOW_ROOT") == str(root), (
        f"MCP_SKILLS_WORKFLOW_ROOT env drifted: "
        f"{os.environ.get('MCP_SKILLS_WORKFLOW_ROOT')!r} != {str(root)!r}"
    )


def test_workflow_reuses_backend_env(workflow, backend):
    """(c): the store env is exactly the ``backend`` fixture's (FR-024 parity)."""
    root, kind = workflow
    config, _service, backend_kind = backend
    # Parity by construction: same parametrization, same kind.
    assert kind == backend_kind == config.store

    # Store env == what backend set == what load_config() read.
    assert os.environ["MCP_SKILLS_STORE"] == config.store == kind
    assert Path(os.environ["MCP_SKILLS_HOME"]) == config.home
    assert Path(os.environ["MCP_SKILLS_DATA"]) == config.data
    if kind == "local":
        assert Path(os.environ["MCP_SKILLS_PROJECT"]) == config.project
        assert "MCP_SKILLS_PROJECT_SLUG" not in os.environ
    else:
        assert config.project is None
        assert "MCP_SKILLS_PROJECT" not in os.environ
        assert os.environ["MCP_SKILLS_PROJECT_SLUG"] == "proj"

    # Isolation: the workflow root is never beneath a store dir (FR-024 —
    # workflow data lives exclusively under its own root).
    assert not root.is_relative_to(config.home), (
        f"workflow root {root} is inside store home {config.home}"
    )
    if config.project is not None:
        assert not root.is_relative_to(config.project), (
            f"workflow root {root} is inside store project {config.project}"
        )
