"""WorkflowService — the tool-facing workflow surface (004/T010).

plan.md L89 (Project Structure): ``service.py  # WorkflowService: 3 tool
methods, error mapping, envelope shaping``. T010 landed the first of the
three tool methods (``record_event``); T015 added the second
(``parse_gate``); T019 lands the third (``query_metrics`` — the
sequential tail T010 → T015 → T019, tasks.md L171, is complete).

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
5. ``parse_gate(report)`` (T015) — PURE delegation to the canonical
   parser ``gate.parse_gate`` (T014) + result passthrough. Zero
   routing/advancement/halting/recording (FR-015 — the tool only
   CLASSIFIES; the policy stays with the orchestrator); no ledger
   access, no fs effects, no state mutation, no skills-store touch.
   The gate-verdict-contract §3 result dict rides VERBATIM as the
   success envelope — it is self-enveloping (``ok: true`` ALWAYS for
   in-bound input; a malformed verdict is a RESULT, not a tool error;
   clients branch on ``valid``, never ``ok``), so NO ``data`` nesting
   and NO service-added keys (contrast item 3's ``ok``/``ledger``).
   The oversized-input refusal arrives as the parser's typed
   ``ServiceError(WORKFLOW_VALIDATION_ERROR)`` BEFORE parsing (contract
   §1 L11) and passes through unchanged to ``server._fail`` (surface-
   contracts §3 catalog); unexpected internal failures ride
   ``server._wrap``'s blanket branch verbatim (FR-021/FR-022 — the
   service adds NO second containment layer, the record_event
   precedent).
6. ``query_metrics(feature, top_n)`` (T019) — the read-side fold query
   (surface §2.1 steps 1–7): containment resolution (FR-009 —
   ``WORKFLOW_ROOT_ESCAPE``, the SAME ``paths.resolve_feature_path``
   mapping the registration boundary uses) → ledger-presence decision
   (P5: absent ``events.jsonl`` ⇒ ``ledger_present: false`` + empty
   runs/unresolved + ZEROED aggregates — an empty result, NOT an error;
   containment still enforced) → whole-file read WITHOUT lock (FR-008:
   rename atomicity guarantees a complete file) → pure
   ``fold.fold_ledger`` replay. STRICTLY READ-ONLY (FR-018): no query
   path creates, modifies, or deletes any file — the opposite of
   ``record_event``'s append boundary (no mkdir, no touch, no append).
   ANY corrupt line ⇒ ``WORKFLOW_LEDGER_CORRUPT`` fail-closed
   (FR-020 — fold's scan raises; the typed refusal passes through
   UNCHANGED, never a silently-skipped result); ``top_n`` out of
   1..100 ⇒ ``WORKFLOW_VALIDATION_ERROR`` — fold's ``_refuse_top_n`` is
   the SINGLE bound-check source (zero duplication; the check runs on
   BOTH paths, the P5 empty path included, because the zeroed shape
   itself rides ``fold_ledger([], top_n)``). Envelope shaping adds ONLY
   ``ok``/``feature``/``ledger_present``/``warnings`` to fold's four
   core keys (fold.py's docstring assigns those envelope keys to the
   service); ``warnings`` is ALWAYS ``[]`` on a successful query — a
   corrupt line is a typed refusal (FR-020), never a proceed-with-
   warning (the A12 warning path is registration-only).

Executable spec (written to, never edited): tests/integration/
test_workflow_ledger_lifecycle.py (T007 — the US1-AS1–AS10 matrix) +
tests/integration/test_workflow_concurrency.py (T008 — FR-008/US1-AS8
races + the D-04 flock legs). T010's delivery evidence is green-flipping
both without touching them.
"""
from __future__ import annotations

from mcp_skills.service import ServiceError

from .fold import fold_ledger
from .gate import parse_gate
from .ledger import (
    CODE_ROOT_ESCAPE,
    CODE_VALIDATION_ERROR,
    LEDGER_NAME,
    LedgerIO,
    # T24/F7 addendum (r090) — package-internal shared typed-stat helper:
    # service.py is LedgerIO's sole consumer, and ONE source of the
    # ENAMETOOLONG discipline beats a second copy of the wrap here.
    _stat_typed,
)
from .paths import (
    WorkflowPathError,
    WorkflowRootEscapeError,
    canonicalize_root,
    resolve_feature_path,
)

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

    def parse_gate(self, report) -> dict:
        """Canonical gate-verdict parse — the ``workflow_parse_gate``
        tool's service method (T015 wires it; the single wire param
        ``report`` per gate-verdict-contract.md §1 L9, sentinel-required
        at the server boundary).

        PURE delegation to ``gate.parse_gate`` (T014's canonical parser):
        zero routing/advancement/halting/recording anywhere (FR-015 —
        the tool only CLASSIFIES; the policy stays with the
        orchestrator). No ledger access, no fs effects, no state
        mutation, no skills-store touch — the parser consumes only the
        input string (contract §6 independence guarantees), so
        local/sqlite parity is structural (FR-024). Omission/type
        enforcement of ``report`` lives at the server boundary (param_spec
        + the FR-021 sentinel) — the service does not re-validate
        (zero-invention; the record_event precedent).

        Envelope shaping: the contract §3 result dict rides VERBATIM —
        it is self-enveloping per workflow-surface-contracts §1's
        ``{ "ok": true, … }`` shape (``ok`` is ALWAYS true for in-bound
        input; a malformed verdict is a successful parse carrying a
        FAIL-equivalent RESULT, contract §3 L70 — clients branch on
        ``valid``, never ``ok``). No ``data`` nesting, no service-added
        keys (contrast record_event's ``ok``/``ledger`` additions — the
        gate result already carries its own envelope).

        Error mapping (surface-contracts §3 catalog): oversized input
        (``GATE_REPORT_MAX_BYTES``) is refused by the parser BEFORE
        parsing as ``ServiceError(WORKFLOW_VALIDATION_ERROR)`` — a typed
        tool error, NOT a verdict (contract §1 L11) — passed through
        UNCHANGED to ``server._fail``; unexpected internal failures are
        contained exactly as the existing surface does (FR-021/FR-022 —
        ``server._wrap``'s blanket branch, reused verbatim at T015).
        """
        return parse_gate(report)

    def query_metrics(self, feature, top_n=3) -> dict:
        """Folded metrics view of a feature's ledger — the
        ``workflow_query_metrics`` tool's service method (T019 wires it;
        wire params per workflow-surface-contracts.md §1 L13:
        ``feature`` (str, required) + ``top_n`` (int|null, default 3,
        bound 1..100)).

        Pipeline (surface §2.1 steps 1–7):

        1. CONTAINMENT (FR-009 — §2.1 step 1): ``feature`` resolves via
           the SAME ``paths.resolve_feature_path`` mapping the
           registration boundary uses (ledger.py step 0-i — reuse, not
           reimplementation); escape ⇒ ``ServiceError(WORKFLOW_ROOT_ESCAPE)``.
           PURE — a non-existent path under the root is a legal candidate
           (existence is not a containment object), so the P5 empty-result
           path works for features that have never been dispatched.
        2. LEDGER PRESENCE (P5 — §2.1 step 2): absent ``events.jsonl`` ⇒
           ``ledger_present: false`` + empty runs/unresolved + ZEROED
           aggregates — an empty result, NOT an error (a feature's first
           query legitimately precedes any dispatch). The zeroed shape
           rides ``fold_ledger([], top_n)`` — fold's pinned empty-ledger
           output (T017 ``test_empty_ledger_zeroed_aggregates``) is the
           SINGLE source of the zeroed form, and fold's own ``top_n``
           bound check runs FIRST inside that call, so the bound is
           enforced on this path too (no duplicated check anywhere).
        3. WHOLE-FILE READ (FR-008 — §2.1 step 3): NO lock — rename
           atomicity guarantees a complete file. utf-8 decode with
           REPLACEMENT: invalid bytes become U+FFFD ⇒ the line fails JSON
           parse ⇒ fold's corrupt class 1 — the SAME classification the
           registration boundary's bytes-scan gives invalid utf-8
           (ledger.py ``_classify_line``); strict decoding would instead
           surface an unexpected ``UnicodeDecodeError`` → INTERNAL_ERROR,
           inconsistent with the corrupt-line contract. ``splitlines()``
           semantics — no trailing-newline artifacts (fold.py's
           documented read contract for T019).
        4. FOLD + CORRUPT FAIL-CLOSED (FR-016/FR-017/FR-019/FR-020 —
           §2.1 steps 4–6): ``fold_ledger(lines, top_n)`` owns the
           corrupt scan — ANY corrupt line ⇒ ``WORKFLOW_LEDGER_CORRUPT``
           naming the line (number + byte offset + excerpt), fail-closed,
           never a silently-skipped result; the typed refusal passes
           through UNCHANGED. ``top_n`` out of 1..100 ⇒
           ``WORKFLOW_VALIDATION_ERROR`` (fold's ``_refuse_top_n`` — the
           single bound-check source).

        Wire semantics "int|null default 3": the server boundary
        (param_spec ``(int | None, 3)`` + ``_register_tool``'s existing
        null-fill) resolves omission AND explicit null to 3 before this
        method runs; the ``None`` guard below additionally covers direct
        (non-wire) calls. The bound itself is NEVER re-checked here —
        fold owns it (zero invention; the record_event delegation
        precedent: the service validates nothing the boundary already
        owns).

        STRICTLY READ-ONLY (FR-018 — §2.1 step 7): resolve/exists/read
        only — no query path creates, modifies, or deletes ANY file (no
        mkdir, no touch, no append — the opposite of ``record_event``'s
        boundary); byte-identity after queries is asserted by tests
        (US3-AS5).

        Envelope shaping (surface §2.2): fold's four core keys ride
        VERBATIM + the service's four envelope keys (``ok``/``feature``/
        ``ledger_present``/``warnings`` — fold.py's docstring assigns
        them to the service). ``warnings`` is ALWAYS ``[]`` on success:
        a corrupt line is a typed refusal (FR-020), never a
        proceed-with-warning — the A12 warning path is registration-
        only. ``feature`` echoes the caller-supplied value verbatim
        (record_event's ``ledger`` discipline). Key order per §2.2's
        example.

        Error mapping: every refusal arrives as a ``ServiceError``
        carrying a §3 catalog code — ROOT_ESCAPE mapped here (and the
        presence stat's ENAMETOOLONG, ≤3.12, T24/F7 addendum r090 —
        same caller-input discipline, typed via ``_stat_typed``);
        VALIDATION_ERROR/LEDGER_CORRUPT raised by fold — passed through
        UNCHANGED to ``server._fail``; unexpected internal failures ride
        ``server._wrap``'s blanket branch verbatim (FR-021/FR-022 — the
        record_event/parse_gate precedent; NO second containment layer).
        """
        # §2.1 step 1 — containment (FR-009): the SAME mapping the
        # registration boundary uses; PURE resolution, a refusal creates
        # nothing (data-model §8 L159).
        try:
            feature_dir = resolve_feature_path(self.root, feature)
        except WorkflowRootEscapeError as exc:
            raise ServiceError(CODE_ROOT_ESCAPE, str(exc)) from exc
        except WorkflowPathError as exc:
            # T24/F7/F8 — same typed mapping as the registration boundary
            # (WORKFLOW_VALIDATION_ERROR for unresolvable/degenerate
            # features; never raw, never a root write).
            raise ServiceError(CODE_VALIDATION_ERROR, str(exc)) from exc

        # Wire semantics "int|null default 3": omission/null are already
        # resolved to 3 by the boundary; the None guard covers direct
        # calls. The 1..100 bound is fold's single source — never
        # re-checked here.
        if top_n is None:
            top_n = 3

        ledger_path = feature_dir / LEDGER_NAME
        # T24/F7 addendum (r090): the presence stat is typed — ≤3.12
        # ``Path.exists()`` raises ENAMETOOLONG for an over-long feature
        # (ancestor chain existing — measured r090; 3.14+ returns False
        # and the P5 empty-result path below runs EXACTLY as before).
        # Same caller-input class as F7 ⇒ WorkflowPathError + the SAME
        # mapping as the containment step above; other errnos stay raw
        # (FR-021 blanket — environment failures are not caller input).
        try:
            ledger_present = _stat_typed(ledger_path, feature)
        except WorkflowPathError as exc:
            raise ServiceError(CODE_VALIDATION_ERROR, str(exc)) from exc
        if not ledger_present:
            # P5 (§2.1 step 2): absent ledger ⇒ empty result, NOT an
            # error. fold_ledger([], top_n) IS the zeroed shape (pinned
            # by T017) and validates top_n first — one validation
            # source, both paths. Containment was already enforced
            # above: an escaping feature refuses here regardless of
            # ledger presence.
            folded = fold_ledger([], top_n)
        else:
            # §2.1 step 3 — whole-file read WITHOUT lock (FR-008:
            # rename atomicity guarantees a complete file). Read-only
            # (FR-018): bytes read + in-memory decode/split only.
            raw = ledger_path.read_bytes()
            lines = raw.decode("utf-8", errors="replace").splitlines()
            # §2.1 steps 4–6 — fold owns the corrupt scan (ANY corrupt
            # line ⇒ WORKFLOW_LEDGER_CORRUPT fail-closed, FR-020) +
            # fold + aggregation; typed refusals pass through unchanged.
            folded = fold_ledger(lines, top_n)

        # §2.2 envelope: fold's four core keys verbatim + the service's
        # four envelope keys; key order per the contract example.
        return {
            "ok": True,
            "feature": feature,
            "ledger_present": ledger_present,
            "runs": folded["runs"],
            "unresolved": folded["unresolved"],
            "aggregates": folded["aggregates"],
            "degraded_backfills": folded["degraded_backfills"],
            "warnings": [],
        }
