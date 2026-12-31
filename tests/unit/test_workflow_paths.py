"""RED containment-test matrix for ``mcp_skills.workflow.paths`` (004/T004; FR-009, US1-AS9).

RED discipline (hyperdrive rule 12a)
------------------------------------
``src/mcp_skills/workflow/paths.py`` does not exist until Wave C (T006). The
top-level import below is the intended red: pytest fails collection of this
file with ``ModuleNotFoundError`` — that collection error IS the T004 delivery
evidence. T006 implements the module to these tests and flips them green; the
tests themselves are not touched (RED-first contract: this file pins the
acceptance surface, the implementer only writes ``paths.py``).

Normative sources (assertions encode these, nothing invented)
-------------------------------------------------------------
- ``specs/004-mcp-workflow-tools/data-model.md`` §8 (lines 156–161):
  * L158 — effective root: ``MCP_SKILLS_WORKFLOW_ROOT`` env, default = the
    server-process cwd at config load; canonicalized (symlinks resolved) once
    at config load; frozen in ``Config``.
  * L159 — ledger path resolution: caller-supplied ``feature`` (relative to
    root, or absolute) → ``realpath`` (non-strict: resolves symlinked existing
    prefixes) → containment check ``resolved.is_relative_to(canonical_root)``;
    failure ⇒ ``WORKFLOW_ROOT_ESCAPE``, no file created/modified (US1-AS9:
    traversal, absolute escape, symlink escape).
  * L160 — feature directories are created under the canonical root as needed
    — at append time INSIDE the serialization boundary. Consequences pinned by
    the tests below: (1) containment resolution itself NEVER creates anything;
    (2) existence is NOT a containment refusal object — a non-existent path
    UNDER the root is a legal candidate.
- ``contracts/workflow-surface-contracts.md`` §4 (env knob: unset ⇒ cwd;
  canonicalized once at config load; frozen ``Config.workflow_root``) and §3
  (every refusal carries the offending value in its message; the
  ``WORKFLOW_ROOT_ESCAPE`` family covers traversal / absolute / symlink).
- ``contracts/ledger-contract.md`` §1 (``feature``: "relative to the workflow
  root (or absolute inside it)") — absolute-inside-root is legal.
- ``spec.md`` FR-009 (containment is mandatory; the root is canonicalized
  before the check and paths are compared against that canonical root, so
  symlink escapes cannot bypass containment) and the "Workflow root unset"
  edge case ("refusal applies only to paths that are unresolvable under the
  effective root or that escape it").

Pinned public surface (T006 implements exactly this — names/signatures are the
contract this file asserts against)
-----------------------------------
    class WorkflowRootEscapeError(Exception):
        # Raised when a caller-supplied feature resolves outside the canonical
        # workflow root (catalog code ``WORKFLOW_ROOT_ESCAPE`` —
        # workflow-surface-contracts.md §3). The message carries the offending
        # feature value (§3: refusals name the offending field/value).

    def canonicalize_root(raw):  # str | os.PathLike | None -> Path
        # Canonicalize the workflow root ONCE (data-model §8 L158).
        # ``None``/empty ⇒ ``Path.cwd()`` (A4/OQ-008; aligned with the frozen
        # cwd default of T001's ``config.load_config``); otherwise ``Path(raw)``
        # with symlinks resolved (non-strict). PURE — no fs writes.

    def resolve_feature_path(canonical_root, feature):  # Path, str -> Path
        # Containment resolution (data-model §8 L159). Absolute ``feature``
        # is used as-is; relative ``feature`` is joined under ``canonical_root``;
        # then ``realpath`` (non-strict) ⇒ ``is_relative_to(canonical_root)`` ⇒
        # return the resolved ``Path``; otherwise raise
        # ``WorkflowRootEscapeError``. PURE — creates/modifies nothing on any
        # path (L159 refusal: "no file created/modified"; L160: creation belongs
        # to append time, not resolution).

Scenario → test mapping (dispatch matrix)
-----------------------------------------
  a. relative traversal     → test_relative_traversal_escaping_root_is_refused
  b. absolute escape        → test_absolute_path_outside_root_is_refused
  c. symlink escape         → test_symlink_inside_root_pointing_outside_is_refused
  d. non-existent path      → test_nonexistent_inside_root_path_is_accepted_by_containment
                              test_nonexistent_outside_root_path_is_refused
  e. root-unset cwd default → test_unset_root_defaults_to_cwd_aligned_with_t001
  f. valid inside-root      → test_valid_inside_root_paths_are_accepted
                              test_inside_root_symlink_resolves_to_canonical_equivalence

Backend parametrization: intentionally NONE. Containment is pure path logic
with zero skills-store involvement (FR-024 — ``workflow/`` never imports
``store/``), so ``local``/``sqlite`` parity holds by construction; dual-backend
parity is proven at the service layer by the conftest ``workflow`` fixture
(T002). This file builds its own tmp fs + symlinks for precision.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

# --- RED (rule 12a): intended collection error until Wave C T006 lands -------
# ``mcp_skills.workflow.paths`` does not exist yet — this ModuleNotFoundError
# IS the T004 delivery evidence. T006 implements the module (pinned surface in
# the module docstring) and flips this file green.
from mcp_skills.workflow.paths import (  # noqa: F401
    WorkflowRootEscapeError,
    canonicalize_root,
    resolve_feature_path,
)

# T001 already landed (``Config.workflow_root`` frozen field) — importing the
# config machinery is NOT a red source; only the paths import above is.
from mcp_skills.config import load_config


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    """Hermetic env: no ambient MCP_SKILLS_* knobs leak into any test
    (mirrors tests/unit/test_config_workflow_root.py)."""
    for key in ("MCP_SKILLS_STORE", "MCP_SKILLS_HOME", "MCP_SKILLS_PROJECT",
                "MCP_SKILLS_DATA", "MCP_SKILLS_PROJECT_SLUG",
                "MCP_SKILLS_WORKFLOW_ROOT"):
        monkeypatch.delenv(key, raising=False)


def _tree_snapshot(base: Path) -> list[tuple[str, str]]:
    """Deterministic fs inventory ``(relpath, kind)`` for zero-write assertions.

    ``followlinks=False``: symlinked directories are recorded (as
    ``symlink-dir``) but not recursed into, so the snapshot is stable no
    matter where links point.
    """
    entries: list[tuple[str, str]] = []
    for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
        here = Path(dirpath)
        for name in dirnames:
            p = here / name
            entries.append((str(p.relative_to(base)),
                            "symlink-dir" if p.is_symlink() else "dir"))
        for name in filenames:
            p = here / name
            kind = "symlink" if p.is_symlink() else "file"
            entries.append((str(p.relative_to(base)), kind))
    return sorted(entries)


# --- (a) relative traversal → refused ----------------------------------------

@pytest.mark.parametrize("feature", [
    "../sibling/feature",   # parent traversal into an existing sibling dir
    "../../etc/passwd",     # classic traversal — refusal must not depend on
                            # target existence (non-strict realpath, §8 L159)
])
def test_relative_traversal_escaping_root_is_refused(tmp_path, feature):
    """FR-009/US1-AS9: relative traversal past the root ⇒ WORKFLOW_ROOT_ESCAPE.

    data-model §8 L159: realpath (non-strict) → containment check; failure ⇒
    refusal with the offending value named, and NOTHING created/modified.
    """
    base = tmp_path.resolve()
    root = base / "root"
    root.mkdir()
    (base / "sibling").mkdir()   # traversal target prefix exists (not required)

    before = _tree_snapshot(tmp_path)
    with pytest.raises(WorkflowRootEscapeError) as excinfo:
        resolve_feature_path(root, feature)
    # §3: the refusal carries the offending value in the message.
    assert feature in str(excinfo.value)
    # data-model §8 L159: refusal paths create NOTHING.
    assert _tree_snapshot(tmp_path) == before


# --- (b) absolute escape → refused -------------------------------------------

def test_absolute_path_outside_root_is_refused(tmp_path):
    """FR-009/US1-AS9: absolute path outside the root ⇒ WORKFLOW_ROOT_ESCAPE.

    Absolute is legal INSIDE the root (ledger-contract §1); outside is a
    containment failure regardless of target existence (non-strict realpath).
    """
    base = tmp_path.resolve()
    root = base / "root"
    root.mkdir()
    outside = base / "outside"
    outside.mkdir()

    for feature in (str(outside / "feature"),   # absolute, tmp fs, outside root
                    "/etc/passwd"):             # absolute, system path
        before = _tree_snapshot(tmp_path)
        with pytest.raises(WorkflowRootEscapeError) as excinfo:
            resolve_feature_path(root, feature)
        assert feature in str(excinfo.value)
        assert _tree_snapshot(tmp_path) == before


# --- (c) symlink escape → refused (technical core: canonical comparison) -----

@pytest.mark.parametrize("feature", [
    "escape/feature",          # through the escape symlink, one level
    "escape/nested/feature",   # deeper — still resolved through the same link
])
def test_symlink_inside_root_pointing_outside_is_refused(tmp_path, feature):
    """FR-009's core: symlink escape dies at the CANONICAL (realpath) comparison.

    spec.md FR-009: "The workflow root MUST be canonicalized (symlinks
    resolved) before the containment check, and ledger paths MUST be compared
    against that canonical root, so symlink escapes cannot bypass containment."
    The unresolved path ``<root>/escape/feature`` sits LEXICALLY inside root —
    a naive string/prefix check would PASS it. Only realpath-then-compare
    (non-strict prefix resolution: the symlinked existing prefix is resolved
    FIRST, the containment check runs on the RESOLVED path) reveals the escape.
    data-model §8 L159.
    """
    base = tmp_path.resolve()
    root = base / "root"
    root.mkdir()
    outside = base / "outside"
    outside.mkdir()
    secret = outside / "events.jsonl"
    secret.write_text('{"event_id":"e0001"}\n')

    escape_link = root / "escape"
    escape_link.symlink_to(outside, target_is_directory=True)

    # The trap, asserted explicitly: LEXICAL containment holds for the
    # unresolved path — only the canonical comparison catches the escape.
    assert (root / feature).is_relative_to(root)
    # …while the link target is genuinely outside the root:
    assert escape_link.resolve() == outside.resolve()
    assert not outside.resolve().is_relative_to(root.resolve())

    before = _tree_snapshot(tmp_path)
    with pytest.raises(WorkflowRootEscapeError) as excinfo:
        resolve_feature_path(root, feature)
    assert feature in str(excinfo.value)
    # Zero writes on the refusal path — including the outside target's bytes.
    assert _tree_snapshot(tmp_path) == before
    assert secret.read_text() == '{"event_id":"e0001"}\n'


# --- (d) non-existent path → contract ruling (data-model §8) -----------------
#
# RULING (source: data-model.md §8 L159–L160, quoted in the module docstring):
# existence is NOT a containment refusal object. Containment is exactly
# realpath → is_relative_to(canonical_root); a non-existent path UNDER the root
# is a legal candidate because feature directories are created as needed AT
# APPEND TIME (L160), and [ASSUMPTION P5] (surface contracts §2.1 step 2): a
# feature's first query legitimately precedes any dispatch. A non-existent path
# that ESCAPES the root is refused like any other escape — non-existence
# cannot rescue it. (Existence checking of the ledger file itself is a
# DIFFERENT concern — ``WORKFLOW_NOT_FOUND`` at the ledger layer, T17.)

def test_nonexistent_inside_root_path_is_accepted_by_containment(tmp_path):
    """Non-existent UNDER root ⇒ accepted by containment; nothing created."""
    base = tmp_path.resolve()
    root = base / "root"
    root.mkdir()
    feature = "specs/005-brand-new/deep/nested"   # nothing exists here
    assert not (root / feature).exists()          # premise: non-existent

    before = _tree_snapshot(tmp_path)
    resolved = resolve_feature_path(root, feature)   # must NOT raise

    assert resolved == root / feature
    assert resolved.is_relative_to(root)
    # Resolution itself creates NOTHING (L160: creation belongs to append time).
    assert _tree_snapshot(tmp_path) == before


def test_nonexistent_outside_root_path_is_refused(tmp_path):
    """Non-existent but ESCAPING ⇒ refused — non-existence cannot rescue."""
    base = tmp_path.resolve()
    root = base / "root"
    root.mkdir()
    assert not (base / "no-such-sibling").exists()   # premise: non-existent
    assert not (base / "no-such-abs").exists()       # premise: non-existent

    cases = (
        "../no-such-sibling/feature",           # relative traversal, non-existent
        str(base / "no-such-abs" / "feature"),  # absolute, non-existent
    )
    for feature in cases:
        before = _tree_snapshot(tmp_path)
        with pytest.raises(WorkflowRootEscapeError) as excinfo:
            resolve_feature_path(root, feature)
        assert feature in str(excinfo.value)
        assert _tree_snapshot(tmp_path) == before


# --- (e) root-unset cwd default → aligned with T001 ---------------------------

def test_unset_root_defaults_to_cwd_aligned_with_t001(tmp_path, monkeypatch):
    """Env unset ⇒ cwd is the root — aligned with T001's frozen cwd default.

    data-model §8 L158 / surface contracts §4 / A4-OQ-008: effective root =
    ``MCP_SKILLS_WORKFLOW_ROOT`` env, default = server-process cwd at config
    load, canonicalized once. ``canonicalize_root`` receives the raw env value
    (``None`` when unset — the autouse fixture cleans ambient knobs) and
    canonicalizes the cwd at call time (= config-load time in production).
    Aligned with T001 (already landed): tests/unit/test_config_workflow_root.py
    pins ``load_config().workflow_root`` == resolved cwd when the knob is
    unset/empty.
    """
    target = tmp_path / "cwd-at-load"
    target.mkdir()
    monkeypatch.chdir(target)

    raw = os.environ.get("MCP_SKILLS_WORKFLOW_ROOT")
    assert raw is None    # premise: env unset (autouse-cleaned)

    root = canonicalize_root(raw)
    assert root == target.resolve()
    assert root == Path(os.getcwd()).resolve()   # cwd at (simulated) load time

    # The derived root is fully functional for containment:
    before = _tree_snapshot(tmp_path)
    resolved = resolve_feature_path(root, "specs/004-mcp-workflow-tools")
    assert resolved == root / "specs/004-mcp-workflow-tools"
    assert resolved.is_relative_to(root)
    assert _tree_snapshot(tmp_path) == before

    # Empty string behaves as unset — T001's knob semantics (config._get_str:
    # "" ⇒ default; pinned in
    # tests/unit/test_config_workflow_root.py::test_empty_env_falls_back_to_default_cwd).
    assert canonicalize_root("") == target.resolve()

    # Cross-check against the frozen Config field (T001): same canonicalization,
    # same result — the containment boundary cannot drift between the env knob
    # and the pure function.
    cfg = load_config()
    assert cfg.workflow_root == root


# --- (f) valid inside-root path → accepted ------------------------------------

def test_valid_inside_root_paths_are_accepted(tmp_path):
    """Legal feature paths resolve inside the canonical root; nothing created.

    Both legal forms per ledger-contract §1 (``feature``: "relative to the
    workflow root (or absolute inside it)"):
      (i)  root-relative nested path;
      (ii) absolute path inside the root.
    data-model §8 L160: creation belongs to append time — resolution returns
    the canonical path and creates NOTHING on acceptance either.
    """
    base = tmp_path.resolve()
    root = base / "root"
    root.mkdir()
    feature_dir = root / "specs" / "004-mcp-workflow-tools"
    feature_dir.mkdir(parents=True)

    before = _tree_snapshot(tmp_path)

    # (i) root-relative nested path
    resolved_rel = resolve_feature_path(root, "specs/004-mcp-workflow-tools")
    assert resolved_rel == feature_dir
    assert resolved_rel.is_relative_to(root)

    # (ii) absolute path inside the root
    resolved_abs = resolve_feature_path(root, str(feature_dir))
    assert resolved_abs == feature_dir
    assert resolved_abs.is_relative_to(root)

    # Acceptance paths create NOTHING either (L160: creation at append time).
    assert _tree_snapshot(tmp_path) == before


def test_inside_root_symlink_resolves_to_canonical_equivalence(tmp_path):
    """Canonical-equivalence leg of (f): in-root symlink ⇒ ACCEPTED.

    A symlink inside the root pointing at ANOTHER path inside the root stays
    inside after realpath — containment holds (data-model §8 L159: the check
    runs on the resolved path). The returned path is the canonical (target)
    one, not the link path.
    """
    base = tmp_path.resolve()
    root = base / "root"
    root.mkdir()
    real = root / "specs" / "004-real"
    real.mkdir(parents=True)
    alias = root / "specs" / "004-alias"
    alias.symlink_to(real, target_is_directory=True)

    before = _tree_snapshot(tmp_path)
    resolved = resolve_feature_path(root, "specs/004-alias")
    assert _tree_snapshot(tmp_path) == before

    assert resolved == real                # canonical equivalence — the link target
    assert resolved.is_relative_to(root)   # still contained — NOT an escape

# ============================================================================
# T24/F7 + T24/F8 — resolution-boundary hardening (r088 A5 batch)
# ============================================================================
# Post-delivery findings (triage-log T24). These pin the fixed contract;
# they import ``WorkflowPathError`` LOCALLY (the class lands with the fix)
# so the file's existing green legs stay green during the RED phase —
# pre-fix, the local import fails and each new test is RED on its own.


def test_t24_f7_null_byte_feature_typed_not_raw(tmp_path):
    """T24/F7 (unit): a feature path carrying an embedded null byte makes
    ``Path.resolve()`` raise ``ValueError`` — pre-fix the raw ValueError
    escaped the service layer (wire-safe via ``_wrap``'s blanket branch,
    but UNTYPED: no catalog code for clients to branch on — FR-021
    compliant only by the blanket, not by design). Post-fix the resolution
    boundary maps OS-level resolution failures to ``WorkflowPathError``
    (mapped to WORKFLOW_VALIDATION_ERROR at the service boundary).

    Version note (measured r088, host 3.14 / container 3.12-slim / 3.11):
    ``ValueError`` is the null-byte signal on all three.
    """
    from mcp_skills.workflow.paths import WorkflowPathError

    root = tmp_path.resolve() / "root"
    root.mkdir()
    with pytest.raises(WorkflowPathError):
        resolve_feature_path(root, "bad\0feature")


def test_t24_f7_symlink_loop_typed_where_runtime_surfaces_it(tmp_path):
    """T24/F7 (unit): a symlink loop inside the root (a→b, b→a).

    Version skew (measured r088): ≤3.12 raise ``RuntimeError("Symlink
    loop")`` from the non-strict resolve — that IS the raw-escape surface
    the fix maps to ``WorkflowPathError``; 3.14+ returns the contained
    link path (no exception — containment holds, the loop cannot be
    traversed, nothing raw to map). Both legs are asserted, each against
    the behavior the RUNNING runtime actually has — determinism within a
    runtime is structural (same input ⇒ same branch). The container gate
    (3.12-slim) exercises the raises leg; the host exercises the
    acceptance leg.
    """
    from mcp_skills.workflow.paths import WorkflowPathError

    root = tmp_path.resolve() / "root"
    root.mkdir()
    (root / "a").symlink_to(root / "b")
    (root / "b").symlink_to(root / "a")

    try:
        (root / "a").resolve()
    except Exception:
        # this runtime surfaces the loop at resolve (≤3.12: RuntimeError)
        # ⇒ the boundary MUST map it — never let it escape raw.
        with pytest.raises(WorkflowPathError):
            resolve_feature_path(root, "a")
    else:
        # 3.14+: non-strict resolve returns the contained path — the
        # boundary accepts it (containment holds; no raw exception).
        resolved = resolve_feature_path(root, "a")
        assert resolved.is_relative_to(root)


def test_t24_f8_empty_and_dot_features_refused(tmp_path):
    """T24/F8 (unit): an empty-string or ``.`` feature resolves to the
    workflow root ITSELF (``Path("") == Path(".")``; measured on 3.12 and
    3.14 alike) — pre-fix that was ACCEPTED and the ledger would be
    written at the root, outside any feature directory (the root is not a
    feature). Post-fix: degenerate features (empty / ``.`` / anything
    resolving to the root itself — ``sub/..`` included, same
    root-equivalence class) are refused with ``WorkflowPathError``
    (WORKFLOW_VALIDATION_ERROR at the service boundary), creating NOTHING.
    """
    from mcp_skills.workflow.paths import WorkflowPathError

    root = tmp_path.resolve() / "root"
    root.mkdir()
    before = _tree_snapshot(tmp_path)

    for feature in ("", ".", "sub/.."):
        with pytest.raises(WorkflowPathError):
            resolve_feature_path(root, feature)

    assert _tree_snapshot(tmp_path) == before   # zero creation on refusal
