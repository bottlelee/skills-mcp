"""Workflow-root canonicalization and containment resolution (004/T006; FR-009).

Pure path logic — ZERO filesystem writes on every path (acceptance or
refusal). Data-model §8 L159: a refusal creates/modifies NOTHING; L160:
feature-directory creation belongs to append time INSIDE the serialization
boundary — never to resolution. Consequently a non-existent path UNDER the
canonical root is a legal candidate (existence is not a containment refusal
object), while a non-existent path that ESCAPES is refused like any other
escape.

Normative sources
-----------------
- ``specs/004-mcp-workflow-tools/data-model.md`` §8:
  * L158 — effective root: ``MCP_SKILLS_WORKFLOW_ROOT`` env, default = the
    server-process cwd at config load (A4/OQ-008); canonicalized (symlinks
    resolved) ONCE at config load and frozen in ``Config.workflow_root`` —
    :func:`canonicalize_root` is the pure function behind that frozen value,
    aligned 1:1 with ``config.load_config()``'s knob semantics (unset/empty ⇒
    cwd; non-strict ``Path.resolve()``).
  * L159 — ledger path resolution: caller-supplied ``feature`` (relative to
    root, or absolute inside it — ledger-contract.md §1) → ``realpath``
    (non-strict: resolves symlinked existing prefixes) → containment check
    ``resolved.is_relative_to(canonical_root)``; failure ⇒
    ``WORKFLOW_ROOT_ESCAPE``, no file created/modified (US1-AS9: traversal,
    absolute escape, symlink escape).
- ``contracts/workflow-surface-contracts.md`` §3 (every refusal carries the
  offending field/value in its message; ``WORKFLOW_ROOT_ESCAPE`` covers
  traversal / absolute / symlink escape) and §4 (env knob; unset ⇒ cwd).
- ``spec.md`` FR-009: "The workflow root MUST be canonicalized (symlinks
  resolved) before the containment check, and ledger paths MUST be compared
  against that canonical root, so symlink escapes cannot bypass containment"
  — the comparison is CANONICAL (post-realpath), never lexical: a symlink
  inside the root pointing outside resolves OUT and dies at the check, even
  though the unresolved path sits lexically inside.

Scenario coverage (tests/unit/test_workflow_paths.py, T004 matrix)
------------------------------------------------------------------
  a. relative traversal     → refused (containment)
  b. absolute escape        → refused (containment)
  c. symlink escape         → refused (CANONICAL comparison — the trap:
                              lexical containment holds for the unresolved
                              path; only realpath-then-compare catches it)
  d. non-existent path      → accepted under root (zero creation) / refused
                              when escaping (non-existence cannot rescue)
  e. root-unset cwd default → aligned with T001's frozen ``Config`` field
  f. valid inside-root      → accepted (relative, absolute, in-root symlink
                              → canonical target), zero creation

This module never imports ``mcp_skills.store`` (FR-024 — containment is pure
path logic with zero skills-store involvement), so local/sqlite parity holds
by construction.
"""
from __future__ import annotations

import os
from pathlib import Path

__all__ = [
    "WorkflowRootEscapeError",
    "canonicalize_root",
    "resolve_feature_path",
]


class WorkflowRootEscapeError(Exception):
    """A caller-supplied ``feature`` path resolved outside the canonical
    workflow root — catalog code ``WORKFLOW_ROOT_ESCAPE``
    (workflow-surface-contracts.md §3; FR-009 / US1-AS9: traversal, absolute
    escape, symlink escape).

    Per §3 the refusal message carries the offending feature value; raising
    this exception creates/modifies NOTHING on the filesystem (data-model §8
    L159: "no file created/modified").
    """


def canonicalize_root(raw: str | os.PathLike | None) -> Path:
    """Canonicalize the workflow root ONCE (data-model.md §8 L158).

    ``None``/empty ⇒ ``Path.cwd()`` (A4/OQ-008: unset ⇒ the server-process
    cwd at config load — aligned with ``config.load_config().workflow_root``,
    whose knob semantics treat unset AND empty string alike). Otherwise
    ``Path(raw)`` with symlinks resolved via NON-STRICT ``resolve()`` —
    the containment comparison in :func:`resolve_feature_path` runs against
    this canonical form, so a symlinked root cannot drift the boundary.

    PURE — no fs writes; ``resolve()`` only reads the filesystem.
    """
    if raw is None or raw == "":
        return Path.cwd().resolve()
    return Path(raw).resolve()


def resolve_feature_path(canonical_root: Path,
                         feature: str | os.PathLike) -> Path:
    """Containment resolution for a caller-supplied ``feature`` (data-model
    §8 L159; FR-009).

    Absolute ``feature`` is used as-is (legal inside the root —
    ledger-contract.md §1); relative ``feature`` is joined under
    ``canonical_root``. The candidate then goes through non-strict ``realpath``
    (``Path.resolve()``: symlinked existing prefixes are resolved first;
    missing trailing components are kept as-is) and the CONTAINMENT check runs
    on the RESOLVED path: ``resolved.is_relative_to(canonical_root)``.
    Failure ⇒ :class:`WorkflowRootEscapeError` naming the offending feature.

    ``canonical_root`` is re-resolved defensively before the comparison —
    FR-009 mandates the check against a CANONICAL root, and the re-resolution
    is a no-op for an already-canonical root (idempotent), so a caller cannot
    accidentally hand the check an unresolved root.

    PURE — creates/modifies NOTHING on ANY path: acceptance returns the
    canonical path untouched (directory creation belongs to append time,
    §8 L160); refusal raises before any fs effect. A non-existent path under
    the root is a LEGAL candidate (existence is not a refusal object).
    """
    root = Path(canonical_root).resolve()
    candidate = Path(feature)
    joined = candidate if candidate.is_absolute() else root / candidate
    resolved = joined.resolve()
    if not resolved.is_relative_to(root):
        raise WorkflowRootEscapeError(
            f"feature path {feature!r} resolves to {resolved}, outside the "
            f"canonical workflow root {root} (WORKFLOW_ROOT_ESCAPE)"
        )
    return resolved