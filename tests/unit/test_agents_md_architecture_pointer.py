"""T003 — AGENTS.md discoverability pointer to the architecture map (FR-005, US1).

Provenance
----------
* tasks.md T003 (US1, P1): "Add a discoverability pointer to ``AGENTS.md``
  (repo-root agent-guidance entry point): a one-hop reference to
  ``ARCHITECTURE.md`` as the system-level context reference ... so a task
  executor finds it without prior knowledge (FR-005; plan D1 — root placement
  makes the pointer one-hop; research E11 — AGENTS.md is repo-owned guidance,
  NOT a Spec Kit official asset, so the edit is inside guardrails)."
  測面 (段 A): "``grep -n ARCHITECTURE AGENTS.md`` non-empty post-edit (RED
  pre-edit: absent). Mechanical presence check; wording quality
  reviewer-owned."
* spec FR-005: "The artifact MUST be discoverable from the repo's
  agent-guidance entry point (``AGENTS.md``), so a task executor finds it
  without prior knowledge."

Adjudication: pytest, not phase-fallback
----------------------------------------
T003 carries a defined mechanical 測面 and is NOT marked "phase-fallback
expected" in tasks.md (that marker is reserved for tasks without a
testable surface: T001/T006/T008/T010/T013). The grep-style doc-surface
audit is an established ``tests/unit/`` pattern in this repo (T022/T050
precedent: ``test_retention_doc_surfaces.py``,
``test_governance_limitation_docs.py``), so the presence check ships as a
permanent gate member rather than a one-off grep.

Assertion scope — exactly the pinned 測面, nothing more
------------------------------------------------------
This module asserts ONLY that at least one line of ``AGENTS.md`` contains the
literal token ``ARCHITECTURE`` (the 測面 is verbatim
``grep -n ARCHITECTURE AGENTS.md`` non-empty). Wording, phrasing, and
placement are task-level discretion, reviewer-owned (tasks.md T003:
"suggested placement: beside the README pointer in 'What this repo is'" —
a suggestion, not a contract); nothing beyond the token is pinned, so any
faithful pointer wording passes and removing the pointer reds the module.
The existence of ``ARCHITECTURE.md`` itself is deliberately NOT asserted
here — that is T002's surface (and T004 Check B enforces it mechanically);
T002 ∥ T003 per tasks.md Dependencies, so reds stay attributed to T003.

Container composition — skip-with-reason, never silent-pass
-----------------------------------------------------------
The delivery image ships only the Dockerfile COPY set (pyproject.toml /
README.md / src/ / templates/ / tests/ / vendor/) — ``AGENTS.md`` is NOT in
it, and plan D4/T006 add only ``ARCHITECTURE.md`` to the image. The leg is
therefore skip-guarded with a reason naming that condition inside the
container (T050/T022 precedent) and stays ACTIVE on a host checkout, where
it is RED until T003 lands the pointer. Not parametrized over the conftest
``backend`` fixture: static repo-file audit, no store behaviour touched
(same adjudication as the T022/T025 doc legs).

Status: RED-first (rule 12a) — RED pre-edit for the intended reason
("token absent from AGENTS.md"), green once T003 lands the pointer, and a
permanent gate member thereafter (pointer drift reds the host-side suite).
"""
from __future__ import annotations

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

AGENTS_REL = "AGENTS.md"
# The pinned 測面 token — verbatim the `grep -n ARCHITECTURE AGENTS.md` probe.
POINTER_TOKEN = "ARCHITECTURE"


def test_agents_md_carries_architecture_pointer() -> None:
    """FR-005: AGENTS.md must carry a discoverability pointer to the map.

    RED pre-edit: no line of AGENTS.md contains ``ARCHITECTURE`` (verified at
    authoring time — grep exit 1). GREEN post-T003: at least one line names
    the architecture artifact, so a task executor finds the system-level
    context reference without prior knowledge.
    """
    path = REPO / AGENTS_REL
    if not path.exists():
        pytest.skip(
            f"AGENTS.md not present in this environment (delivery image ships only "
            "the Dockerfile COPY set — pyproject.toml / README.md / src/ / templates/ / "
            "tests/ / vendor/; AGENTS.md absent in-container). Leg active on host "
            "checkout — skip-with-reason per T050/T022 precedent, never silent-pass; "
            "see module docstring."
        )

    text = path.read_text(encoding="utf-8")
    hits = [
        (lineno, line)
        for lineno, line in enumerate(text.splitlines(), start=1)
        if POINTER_TOKEN in line
    ]

    assert hits, (
        "FR-005 / T003: AGENTS.md carries no discoverability pointer to the "
        "architecture map — no line contains the token "
        f"{POINTER_TOKEN!r} (the 測面: `grep -n {POINTER_TOKEN} {AGENTS_REL}` "
        "must be non-empty post-edit; RED pre-edit: absent). Wording/placement "
        "is reviewer-owned; this leg pins presence only."
    )