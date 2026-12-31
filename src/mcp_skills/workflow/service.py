"""WorkflowService — the tool-facing workflow surface (004/T010).

plan.md L89 (Project Structure): ``service.py  # WorkflowService: 3 tool
methods, error mapping, envelope shaping``. T010 lands the first of the
three tool methods (``record_event``); ``workflow_parse_gate`` (T015) and
``workflow_query_metrics`` (T019) extend this module in later runs
(tasks.md L171: this file is the sequential tail T010 → T015 → T019).

Responsibilities (tasks.md L87 / T010)
--------------------------------------
1. ``__init__(workflow_root)`` — SIDE-EFFECT-FREE (D-16 hermeticity pin,
   plan L192; r037's ``test_constructor_hermeticity_d16``): construction
   creates NO directory, writes NO file, touches NO store. FR-011's
   ledger/directory creation happens ONLY at ``run_dispatched`` append,
   inside the serialization boundary (data-model §8 L160 — the feature
   directory and its ``.workflow-events.lock`` are LedgerIO's to create,
   never the constructor's). Root canonicalization already happened at
   config load (data-model §8 L158 — ``Config.workflow_root`` is frozen
   canonical); the constructor does PURE path resolution only
   (``paths.canonicalize_root`` — ``resolve()`` reads the fs, never
   writes; idempotent on an already-canonical root).
2. ``record_event(feature, run_id, stage, type, payload)`` — the five
   wire params per workflow-surface-contracts.md §1 L11 /
   ledger-contract.md §1 L9–L15. The wire contract has NO channel for
   ``event_id``/``at`` — envelope identity is server-owned (FR-003,
   US1-AS10). Pipeline:
   * pure shape validation — runs PRE-boundary (ledger-contract §7 step
     3: shape validation is pure and MAY run before acquisition). The
     contract validators (contract.py: type/stage enums, run_id format,
     per-type payload shapes, META_MAX_BYTES bounds) are the SINGLE
     source and live in ``LedgerIO``'s pre-lock pure sequence — the
     service delegates instead of duplicating them (zero-invention: a
     single validation source — refusal messages can never diverge).
   * delegation into the ``LedgerIO`` serialization boundary (ledger.py,
     T009): containment → validation → pre-lock stat → ONE blocking
     flock → corrupt scan → idempotency lookup → enforcement hooks → id
     derivation → atomic temp+rename append.
   * error mapping to the §3 catalog — every refusal already arrives as
     ``ServiceError`` carrying a ``WORKFLOW_*`` code (validation /
     root-escape / not-found / state-conflict / dep-unmet / round-
     violation / id-exhausted / ledger-corrupt) whose message names the
     offending field/line/value + the repair path (surface-contracts §3
     L90) — the service passes typed refusals through UNCHANGED. The
     unknown-run code specificity (r037 adjudication, pinned by the T007
     matrix): ``state_transition`` + unknown run ⇒ WORKFLOW_STATE_
     CONFLICT (ledger-contract §6's state-machine row governs); other
     lifecycle types + unknown run ⇒ WORKFLOW_NOT_FOUND (§6's
     run-existence row) — both decided at the boundary, passed through.
     Unexpected internal failures are contained exactly as the existing
     surface does (FR-021): ``server._wrap``'s blanket branch
     (server-side diagnostics + genericized INTERNAL_ERROR) applies
     verbatim once T011 registers the tool — the service adds NO second
     containment layer (``SkillsService`` sets the precedent: typed
     refusals only at the service layer; the blanket containment lives
     at the wiring boundary).
   * envelope shaping — the data-model §1.2 success dict (item 3),
     reusing the existing ``_ok``/``_fail`` discipline: return the plain
     dict on success, raise ``ServiceError`` on refusal; the wiring
     layer serializes both.
3. Success envelope (data-model.md §1.2 L34–L51) — EXACTLY the ten keys
   ``ok``/``appended``/``event_id``/``at``/``run_id``/``stage``/``type``/
   ``ledger``/``duplicate``/``warnings``: ``ok: true`` + ``ledger`` (the
   feature path) are the service's two additions per the FR-021
   envelope discipline; every other key rides through verbatim from
   ``LedgerIO.register``'s return contract. Idempotent hit ⇒
   ``appended: false``, envelope fields = the EXISTING record's,
   ``duplicate`` block per §1.2 L51 (FR-004).
4. FR-024 structural guarantee: the ``workflow/`` package NEVER imports
   ``store/`` — workflow data lives exclusively in feature-directory
   files, so ``local``/``sqlite`` parity holds by construction (every
   test here rides both backends via the T002 ``workflow`` fixture).

Executable spec (written to, never edited): tests/integration/
test_workflow_ledger_lifecycle.py (T007 — the US1-AS1–AS10 matrix) +
tests/integration/test_workflow_concurrency.py (T008 — FR-008/US1-AS8
races + the D-04 flock legs). T010's delivery evidence is green-flipping
both without touching them.
"""
from __future__ import annotations

from .ledger import LedgerIO
from .paths import canonicalize_root

__all__ = ["WorkflowService"]


class WorkflowService:
    """Tool-facing workflow surface: hermetic construction + envelope-
    shaped registration (module docstring carries the full contract map).

    Deployment shape (pinned by the T008 matrix): ONE instance is built
    in ``build_server()`` (T011) and shared by every concurrent tool call
    — thread-safety rides the boundary itself (``LedgerIO`` holds no
    per-call mutable state and opens a FRESH lock file descriptor per
    registration, so per-open-file-description flock semantics serialize
    same-process threads AND cross-process, ledger-contract §7 L85).
    """

    def __init__(self, workflow_root):
        # D-16 hermeticity pin (tasks.md L87; plan L192): PURE — canonical
        # path resolution + boundary reference only. Creates NO directory,
        # writes NO file, touches NO store. Config froze the canonical root
        # at load (data-model §8 L158); canonicalize_root is an idempotent
        # pure re-resolution (paths.py) — never a creation. FR-011's
        # ledger/dir/lock creation happens ONLY at run_dispatched append,
        # inside LedgerIO's boundary (data-model §8 L160).
        self.root = canonicalize_root(workflow_root)
        self._ledger = LedgerIO(self.root)

    def record_event(self, feature, run_id, stage, type, payload) -> dict:
        """One ledger registration — the ``workflow_record_event`` tool's
        service method (T011 wires it; the five wire params per
        workflow-surface-contracts.md §1 L11).

        Returns the data-model §1.2 success envelope on success. Refusals
        raise ``mcp_skills.service.ServiceError`` carrying a surface-
        contracts §3 ``WORKFLOW_*`` catalog code (message names the
        offending field/line/value + the repair path); unexpected internal
        failures propagate to the wiring layer's blanket containment
        (FR-021 — ``server._wrap``, reused verbatim at T011). Every
        refusal path writes ZERO ledger bytes; pre-lock refusals create
        NOTHING (T17), in-boundary refusals leave the expected dir+lock
        residue (R2-F1 — no rollback, explicitly forbidden).
        """
        # Delegation into the serialization boundary (T009): the pre-lock
        # pure sequence (containment → shape validation → non-dispatch
        # stat) runs BEFORE any fs effect inside register(); the flock
        # critical section (read → corrupt scan → idempotency →
        # enforcement → id derivation → atomic append) owns every typed
        # refusal as a catalog ServiceError — passed through unchanged.
        facts = self._ledger.register(feature, run_id, stage, type, payload)
        # FR-021 envelope discipline: this plain dict is what
        # ``server._ok`` serializes; refusals ride ``_fail`` via
        # ServiceError. ``ok``/``ledger`` are the service's two additions
        # per data-model §1.2; the rest rides verbatim from LedgerIO's
        # return contract (on an idempotent hit the envelope fields are
        # the EXISTING record's — §5 L51).
        return {
            "ok": True,
            "appended": facts["appended"],
            "event_id": facts["event_id"],
            "at": facts["at"],
            "run_id": facts["run_id"],
            "stage": facts["stage"],
            "type": facts["type"],
            "ledger": feature,
            "duplicate": facts["duplicate"],
            "warnings": facts["warnings"],
        }