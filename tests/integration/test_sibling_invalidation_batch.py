"""T026 — SC-006 core family: sibling invalidation failure isolation + batch.

Governing text (frozen sources, consumed verbatim):

* spec FR-011: "Invalidation of sibling pending proposals for the same skill
  MUST occur only after the applied proposal has committed successfully, and
  must land atomically together with its applied-status transition as one
  all-or-nothing batch. Any apply failure (including ``PROPOSAL_STALE``) MUST
  leave every other proposal's status byte-identical, on both local and sqlite
  backends; observable behavior across backends MUST be identical for this
  guarantee."
* spec SC-006: "After any failed apply with sibling pendings present, 100% of
  other proposals' stored state is byte-identical to before the attempt on both
  backends; a corrected retry then succeeds cleanly."
* contracts/proposal-lifecycle-contracts.md §4 Ordering row: sibling pending
  proposals are invalidated "**only after** the applied proposal has committed
  successfully inside ``_do_apply`` — never before, regardless of action type";
  §4 Failure-isolation row: "any apply failure (``PROPOSAL_STALE`` or otherwise)
  leaves **every other proposal's stored state byte-identical** to before the
  attempt" — both backends, 100%; corrected retry succeeds cleanly.
* spec Edge L152 "Partial sibling batches": the status-transition batch that
  accompanies a successful apply must itself be all-or-nothing — no torn state
  where some siblings are invalidated and the applied status is not.
* boxer-findings F5 (the defect under test): ``_invalidate_siblings`` runs
  BEFORE ``_do_apply`` inside the locks; local's ``transaction()`` is a no-op
  with zero rollback on exception, so a failed apply still flips siblings to
  ``invalidated`` — "用户另一份待审提案蒸发". SQLite rolls the flip back with
  its single BEGIN IMMEDIATE, hence today's defect (and these tests' REDs) are
  local-side; post-fix both legs must be observably identical (NFR-004).

RED-first attribution: the three failed-apply isolation/replay tests below are
RED on ``local-backend`` TODAY (invalidation lands pre-outcome — the F5
defect) and GREEN after T028 (ordering move) + T029 (staged-commit flush).
The success-batch test is GREEN-first by nature: it pins the end-state batch
coherence that T028/T029 must preserve (a torn implementation turns it red).

Scope boundary vs T027 (tasks.md): this module carries ONLY the SC-006 core
family — sibling/skill proposal-record byte-identity through the public read
surfaces plus raw stored-state snapshots. The C-2 audit-store end-state
fault-injection family (pinned ``status-batch-then-audit`` order, OQ-006
worst-case assertions) EXTENDS this file at T027 and is deliberately absent
here so the two tasks' RED accounting stays separable.

Dual-backend — 100% of trials: every test rides ``tests/conftest.py::backend``
(local + sqlite); observable divergence between the legs would itself be a
defect (NFR-004). Byte-identity coverage spans status AND content fields of
the sibling records (T026 acceptance) via two layers per checkpoint:
(1) raw stored-state snapshot — local proposal JSON file bytes across both
scope roots / sqlite full ``proposals`` rows; (2) field-level record dicts so
a divergence names the exact changed fields in the failure message.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from mcp_skills.service import ServiceError
from tests.helpers import build_skill_content, valid_skill_body


# --- seeding helpers (house pattern: everything through the service API) ----

def _seed(service, scope: str, slug: str, **fm_overrides):
    """Create + apply a skill so later proposals have a live stored base."""
    content = build_skill_content(
        slug, f"description of {slug}", [], valid_skill_body(),
        scope=scope, **fm_overrides)
    p = service.propose(action="create", scope=scope, skill_id=slug,
                        content=content, reason=f"seed {slug}")
    assert p["ok"], p
    res = service.apply(p["proposal_id"], session="seed")
    assert res["ok"], res


def _propose_update(service, slug: str, desc: str, **fm_overrides) -> dict:
    content = build_skill_content(slug, desc, [], valid_skill_body(),
                                  scope="global", **fm_overrides)
    p = service.propose(action="update", scope="global", skill_id=slug,
                        content=content, reason=f"upd {desc}")
    assert p["ok"], p
    return p


def _move_base_out_of_band(service, kind: str, slug: str, desc: str) -> None:
    """Proxy for the boxer-F5 trigger (「base sha 失效」): the stored base moves
    between propose and apply while sibling pendings stay live.

    Done through the product's own ``put_skill`` API (the T006 house pattern —
    never raw file/SQL surgery) with an explicit fm ``version: 2`` so the
    version chain stays coherent for any later service-side mint (apply reads
    ``cur_version`` from frontmatter): seed v1 → moved content stored as v2 →
    a corrected retry mints v3. No duplicate-version hazard on either backend.
    """
    moved = build_skill_content(slug, desc, [], valid_skill_body(),
                                scope="global", version=2)
    service.backend.put_skill("global", slug, moved, 2,
                              "2026-01-01T00:00:00+00:00",
                              "2026-01-01T00:00:00+00:00")


# --- stored-state snapshot layers -------------------------------------------

def _snapshot(service, kind: str) -> dict:
    """Full committed-proposal-storage snapshot for byte-identity checks.

    ``records`` = per-pid field dicts (local: parsed proposal JSON; sqlite:
    full ``proposals`` row) covering status AND content fields of every record.
    ``raw_local_bytes`` = literal file bytes (local only — sqlite rows are
    compared field-wise, the storage-native form of its byte identity).
    """
    records: dict[str, dict] = {}
    raw_files: dict[str, bytes] = {}
    if kind == "local":
        b = service.backend
        for root in (b.home, b.project):
            if root is None:
                continue
            pdir = Path(root) / "proposals"
            if not pdir.is_dir():
                continue
            for path in sorted(pdir.glob("*.json")):
                blob = path.read_bytes()
                raw_files[path.stem] = blob
                records[path.stem] = json.loads(blob)
    else:
        conn = service.backend._conn()
        rows = conn.execute("SELECT * FROM proposals ORDER BY id").fetchall()
        for r in rows:
            records[r["id"]] = dict(r)
    return {"records": records, "raw_local_bytes": raw_files}


def _field_changes(before: dict | None, after: dict | None) -> dict:
    keys = set(before or {}) | set(after or {})
    return {k: ((before or {}).get(k), (after or {}).get(k))
            for k in sorted(keys) if (before or {}).get(k) != (after or {}).get(k)}


def _assert_store_untouched(before: dict, service, kind: str, *, event: str,
                            sibling_pids: tuple[str, ...] = ()) -> None:
    """Assert a refused apply wrote NOTHING to proposal storage.

    Two layers, both reported with per-pid changed-field lists so a RED names
    the diverging fields (status/content/…) — T026 acceptance requires the
    byte-identity assertions to cover status AND content fields of sibling
    records explicitly.
    """
    after = _snapshot(service, kind)

    problems: list[str] = []
    pids = sorted(set(before["records"]) | set(after["records"]))
    for pid in pids:
        b, a = before["records"].get(pid), after["records"].get(pid)
        if b != a:
            changes = _field_changes(b, a)
            tag = " (sibling)" if pid in sibling_pids else ""
            problems.append(f"{pid}{tag}: {changes}")
    for pid, blob in before["raw_local_bytes"].items():
        if after["raw_local_bytes"].get(pid) != blob:
            problems.append(f"{pid}: raw stored bytes diverged")
    missing = set(before["records"]) - set(after["records"])
    extra = set(after["records"]) - set(before["records"])
    assert not (problems or missing or extra), (
        f"{event} must leave every proposal's stored state byte-identical "
        f"(FR-011 / lifecycle §4 Failure-isolation) but: "
        f"changed=[{'; '.join(problems)}] vanished={sorted(missing)} "
        f"appeared={sorted(extra)}")


def _record(service, pid: str) -> dict:
    rec = service.get_proposal(pid)
    assert rec is not None, f"proposal {pid} disappeared from the store"
    return copy.deepcopy(rec)


# --- 1. F5 replay core: PROPOSAL_STALE failure isolation --------------------

def test_failed_apply_stale_base_leaves_siblings_byte_identical(backend):
    """quickstart §2 F5 row / boxer trigger, verbatim shape: two pending
    updates u1/u2 for one skill; u1's base goes stale; apply(u1) fails with
    ``PROPOSAL_STALE`` ⇒ every other proposal's stored state is byte-identical
    before/after — status AND content fields — on BOTH backends.

    RED today on local (F5: the pre-outcome invalidation sweep flips u2 to
    ``invalidated`` before ``_do_apply`` raises; local ``transaction()`` is a
    no-op so the flip is committed). GREEN on sqlite today (the single BEGIN
    IMMEDIATE rolls the flip back) and must stay green after T028/T029 — the
    fix makes the two legs observably identical instead of accidentally
    divergent."""
    config, service, kind = backend
    _seed(service, "global", "svc")

    u1 = _propose_update(service, "svc", "doomed u1")
    u2 = _propose_update(service, "svc", "bystander u2")

    # Base moves out from under u1 while both pendings stay live.
    _move_base_out_of_band(service, kind, "svc", "moved by other writer")

    before = _snapshot(service, kind)
    u2_before = _record(service, u2["proposal_id"])
    u1_before = _record(service, u1["proposal_id"])

    with pytest.raises(ServiceError) as ei:
        service.apply(u1["proposal_id"], session="t")
    assert ei.value.code == "PROPOSAL_STALE", ei.value.code

    # F5 core assertion — the FAILED apply invalidated nobody.
    _assert_store_untouched(before, service, kind,
                            event="refused apply(PROPOSAL_STALE)",
                            sibling_pids=(u2["proposal_id"],))
    u2_after = _record(service, u2["proposal_id"])
    assert u2_after == u2_before and set(_field_changes(u2_before, u2_after)) == set(), (
        f"sibling record churned by a refused apply: {_field_changes(u2_before, u2_after)}")
    assert u2_after["status"] == "pending", (
        f"failed apply destroyed the sibling pending (F5): {u2_after['status']!r}")
    # The failed proposal itself stays pending too (US3 Independent Test:
    # 「apply(u1) fails ⇒ u1 仍 pending」) — its refusal wrote nothing either.
    assert _record(service, u1["proposal_id"]) == u1_before


# --- 2. "or any other error": DEPENDENCY_UNRESOLVED family ------------------

def test_failed_apply_other_error_family_leaves_siblings_byte_identical(backend):
    """T026 text: the failure is ``PROPOSAL_STALE`` **or any other error** —
    here the FR-004 apply-time dependency refusal (a pending create/update
    whose declared dep was deleted before apply ⇒ ``DEPENDENCY_UNRESOLVED``
    naming it, zero writes per contracts/dependency-validation.md §7). The
    same F5 sweep runs before that raise inside the transaction block, so on
    local TODAY the sibling flip escapes exactly like in test 1; sqlite rolls
    it back. Post-T028/T029 both legs must be green and identical."""
    config, service, kind = backend
    _seed(service, "global", "svc")
    _seed(service, "global", "dep-skill")

    # u1 declares a dep that exists at propose time (C1 passes)…
    u1 = _propose_update(service, "svc", "u1 depends on dep-skill",
                         depends_on=["dep-skill"])
    # …and a plain bystander sibling for the same skill.
    u2 = _propose_update(service, "svc", "bystander u2")

    # …then the dep is deleted through the ordinary service path (no active
    # skill depends on it — pendings are not skills — so no force needed).
    d = service.propose(action="delete", scope="global", skill_id="dep-skill",
                        reason="drop dep")
    assert d["ok"], d
    assert service.apply(d["proposal_id"], session="t")["ok"]

    before = _snapshot(service, kind)
    u2_before = _record(service, u2["proposal_id"])

    with pytest.raises(ServiceError) as ei:
        service.apply(u1["proposal_id"], session="t")
    assert ei.value.code == "DEPENDENCY_UNRESOLVED", ei.value.code
    assert "dep-skill" in str(ei.value), (
        f"refusal must name the missing id verbatim: {ei.value}")

    # The non-stale refusal is held to the identical byte-identity bar.
    _assert_store_untouched(before, service, kind,
                            event="refused apply(DEPENDENCY_UNRESOLVED)",
                            sibling_pids=(u2["proposal_id"],))
    u2_after = _record(service, u2["proposal_id"])
    assert u2_after == u2_before, (
        f"non-stale refusal churned the sibling: {_field_changes(u2_before, u2_after)}")
    assert u2_after["status"] == "pending"


# --- 3. success path: ONE all-or-nothing batch (Edge L152) ------------------

def test_success_batch_lands_invalidation_and_applied_together(backend):
    """Success path ⇒ invalidations + applied-status land as ONE all-or-nothing
    batch; no torn state where some siblings are invalidated but the applied
    status is not (Edge L152 / lifecycle §4 Atomic-batch row).

    API-level pin: after apply(u1) succeeds with TWO pending siblings, the
    observable end state must be exactly the intended batch — u1 ``applied``
    (+``applied_at``), both siblings ``invalidated``, every other field of
    every record untouched, and the reported ``invalidated`` list agreeing
    with what actually landed. A torn implementation (partial sibling set, or
    invalidations landing without the applied transition) fails here.

    GREEN-first by design: today's success path already completes coherently
    on both backends; this test is the regression net proving T028/T029 do not
    tear the batch when they move/stage it. (The deeper in-block fault-
    injection end-state family incl. the audit store is T027's extension of
    this file — deliberately not duplicated here.)"""
    config, service, kind = backend
    _seed(service, "global", "svc")

    u1 = _propose_update(service, "svc", "u1 text")
    u2 = _propose_update(service, "svc", "u2 text")
    u3 = _propose_update(service, "svc", "u3 text")

    before = {pid: _record(service, pid)
              for pid in (u1["proposal_id"], u2["proposal_id"], u3["proposal_id"])}

    res = service.apply(u1["proposal_id"], session="t")
    assert res["ok"], res

    r1 = _record(service, u1["proposal_id"])
    # The applied-status transition landed, with its timestamp.
    assert r1["status"] == "applied", f"applied-status missing from the batch: {r1!r}"
    assert r1["applied_at"], "applied_at not recorded with the applied status"
    allowed_u1 = {"status", "applied_at"}
    changed_u1 = set(_field_changes(before[u1["proposal_id"]], r1))
    assert changed_u1 <= allowed_u1, (
        f"batch churned unexpected fields on the applied record: {changed_u1}")

    # BOTH siblings invalidated by the same batch — no partial set (a torn
    # batch invalidating only some siblings fails exactly here).
    for pid, rec_before in ((u2["proposal_id"], before[u2["proposal_id"]]),
                            (u3["proposal_id"], before[u3["proposal_id"]])):
        r = _record(service, pid)
        assert r["status"] == "invalidated", (
            f"sibling not invalidated by the success batch: {pid} → {r['status']!r}")
        unexpected = set(_field_changes(rec_before, r)) - {"status"}
        assert not unexpected, (
            f"batch churned content fields of sibling {pid}: {unexpected}")

    # Reported-vs-landed agreement: the batch's own invalidated list matches
    # the persisted reality — no phantom or missing entries.
    assert set(res.get("invalidated") or []) == {u2["proposal_id"], u3["proposal_id"]}, (
        f"reported invalidated list disagrees with landed batch: {res.get('invalidated')!r}")

    # The applied proposal's skill write committed in the same window.
    row = service.backend.get_skill("global", "svc")
    assert row is not None and row.version == 2, (
        f"_do_apply did not commit with the status batch: {row!r}")


# --- 4. corrected retry succeeds cleanly (US3 Independent Test tail) --------

def test_corrected_retry_after_failed_apply_succeeds_cleanly(backend):
    """The full US3 independent-test sequence on both backends: two pending
    updates u1/u2 for one skill; invalidate u1's base; apply(u1) fails ⇒ u1
    still pending and u2 byte-identical (asserted in the failure phase — RED
    today on local via F5); a corrected retry against the NEW base then
    succeeds cleanly, its success batch landing applied-status + sibling
    invalidation together."""
    config, service, kind = backend
    _seed(service, "global", "svc")

    u1 = _propose_update(service, "svc", "doomed u1")
    u2 = _propose_update(service, "svc", "bystander u2")

    _move_base_out_of_band(service, kind, "svc", "moved out of band")

    before = _snapshot(service, kind)
    with pytest.raises(ServiceError) as ei:
        service.apply(u1["proposal_id"], session="t")
    assert ei.value.code == "PROPOSAL_STALE", ei.value.code

    # Failure phase containment (SC-006 first half; today's local F5 red):
    _assert_store_untouched(before, service, kind,
                            event="failed apply(u1)",
                            sibling_pids=(u2["proposal_id"],))
    assert _record(service, u2["proposal_id"])["status"] == "pending", (
        "bystander sibling must survive the failed apply pending")

    # Corrected retry against the CURRENT stored base applies cleanly…
    retry = _propose_update(service, "svc", "corrected retry")
    res = service.apply(retry["proposal_id"], session="t")
    assert res["ok"], res

    # …and its success batch is coherent: applied status landed and EVERY
    # other pending for the skill was invalidated by THIS apply — u2 (the
    # bystander) and also u1, which the failed apply correctly left pending
    # (FR-011 unconditional trigger: sibling invalidation keys on live-pending
    # status, not on apply history; a doomed-but-pending proposal turns
    # terminal only via its own application or a sibling's success batch).
    r_retry = _record(service, retry["proposal_id"])
    assert r_retry["status"] == "applied" and r_retry["applied_at"], r_retry
    assert set(res.get("invalidated") or []) == {u1["proposal_id"], u2["proposal_id"]}, (
        f"retry batch must invalidate every surviving sibling pending: "
        f"{res.get('invalidated')!r}")
    assert _record(service, u2["proposal_id"])["status"] == "invalidated"
    assert _record(service, u1["proposal_id"])["status"] == "invalidated"


# ============================================================================
# T027 / C-2 — audit-store end-state assertion family (SC-006 extension)
# ============================================================================
#
# Governing text (frozen sources, consumed verbatim):
#
# * tasks.md T027: fault-injection tests assert the END STATE INCLUDING THE
#   AUDIT STORE on both backends; pinned batch order **status-batch-then-audit**;
#   OQ-006 worst-case assertion — "a crash between status-flush and audit-append
#   yields 'apply landed without its audit row — recoverable from history/runs
#   records', while 'a recorded-but-not-landed commit can never occur'".
# * contracts/proposal-lifecycle-contracts.md §4 Audit-coupling row (binding):
#   "The hoisted apply-audit append is itself part of this atomic batch, never an
#   independent immediate write: sqlite writes it inside the same single BEGIN
#   IMMEDIATE transaction (a failure rolls the audit record back with everything
#   else); LocalFS stages the audit append in the staged-commit buffer alongside
#   the proposal-status mutations and flushes it under held locks at clean exit,
#   in the pinned order **status-batch-then-audit**. The residual crash window
#   between status-flush and audit-append is covered by the OQ-006 documented
#   prefix-window disclosure (worst case: an apply landed without its audit row —
#   recoverable from history/runs records; a recorded-but-not-landed commit can
#   never occur). SC-006 fault-injection tests MUST assert end state including
#   the audit store on both backends."
# * plan.md D-02 / research.md R2 fix-design (order phrase consistency verified
#   pre-authoring per T027 — all three artifacts read ``status-batch-then-audit``;
#   R2 additionally records that the residual flush-phase prefix window is
#   "unobservable to any API-level assertion", which is why the worst-case shape
#   below is pinned via a constructed window state + oracle rather than a live
#   kill, and why the injection seams here assert only engine-shared surfaces).
# * triage-log r4 FP-P1 verdict: ``status-batch-then-audit`` pinned for
#   one-sided crash safety — worst case = apply landed but audit row missing
#   (recoverable via history/runs + OQ-006 honest disclosure), never a phantom-
#   commit record. Frozen v2.0 C-item 2 / B-table P-A carry the same obligation.
#
# The invariant that makes "a recorded-but-not-landed commit can never occur"
# true **by assertion design** (T027 acceptance) is ``_assert_no_phantom_commit_
# records``: every end state produced by this family is swept with a full-store
# scan asserting that each ``op=apply`` audit row's claims are backed by landed
# store reality — the claimed proposal record shows ``applied`` (+``applied_at``),
# any version claim is present in the active skill, and every listed sibling
# actually persisted ``invalidated``. A missing audit row is NEVER a violation
# (that direction is the disclosed OQ-006 window: landed-without-row ⇒ must stay
# recoverable from history/runs records — asserted positively below); only a
# false claim would fail the sweep. The scan's non-vacuity is itself proven in
# test 4 by planting a fabricated claim and requiring the oracle to catch it.
#
# RED-accounting separation vs T026 (module docstring): the sibling-status
# dimension of injected failures belongs to T026's t1/t2/t4 local legs (RED
# today, attributed to T028 ordering move / T029 staged commit). This family
# therefore asserts only engine-shared end-state surfaces that are GREEN today
# on BOTH legs and must stay green through T028/T029 — audit-store content
# identity on every failure path, own-record containment (u1 stays ``pending``),
# the coupled success row, and the OQ-006 window classification. Zero skip/
# skipif markers; dual-backend via conftest::backend (NFR-004).


def _audit_store_snapshot(service, kind: str) -> dict:
    """Full audit-store snapshot in each backend's storage-native form.

    local  — every ``<scope_root>/audit.jsonl`` parsed into normalized row
             dicts plus the literal file bytes per root (append-only byte
             identity per Constitution III); sqlite — full ``audit`` table dump
             ordered by rowid with ``invalidated_json`` decoded back into the
             canonical ``invalidated`` list so rows compare engine-agnostically
             (the two engines' normalized key sets match 1:1). Mirrors the
             T026 ``_snapshot`` two-layer house pattern.
    """
    rows: list[dict] = []
    raw_files: dict[str, bytes] = {}
    if kind == "local":
        b = service.backend
        for label, root in (("global", b.home), ("project", b.project)):
            if root is None:
                continue
            path = Path(root) / "audit.jsonl"
            if not path.is_file():
                continue
            blob = path.read_bytes()
            raw_files[label] = blob
            for line in blob.decode("utf-8").splitlines():
                if line.strip():
                    rows.append(json.loads(line))
    else:
        conn = service.backend._conn()
        for r in conn.execute("SELECT * FROM audit ORDER BY rowid"):
            d = dict(r)
            d["invalidated"] = json.loads(d.pop("invalidated_json", None) or "[]")
            rows.append(d)
    return {"rows": rows, "raw_local_bytes": raw_files}


def _assert_audit_store_unchanged(before: dict, service, kind: str, *,
                                  event: str) -> None:
    """Assert an operation appended NOTHING to the audit store (both backends).

    local compares literal file bytes per scope root AND parsed rows; sqlite
    compares full table rows field-wise — its storage-native byte identity. A
    violation names whether rows appeared, vanished, or mutated.
    """
    after = _audit_store_snapshot(service, kind)
    problems: list[str] = []
    if len(after["rows"]) != len(before["rows"]):
        problems.append(f"row count {len(before['rows'])} → "
                        f"{len(after['rows'])}")
    n = min(len(before["rows"]), len(after["rows"]))
    for i in range(n):
        if before["rows"][i] != after["rows"][i]:
            problems.append(f"row[{i}] mutated: "
                            f"{_field_changes(before['rows'][i], after['rows'][i])}")
    for extra_i in range(n, len(after["rows"])):
        problems.append(f"appended row[{extra_i}]: {after['rows'][extra_i]!r}")
    for pid, blob in before["raw_local_bytes"].items():
        if after["raw_local_bytes"].get(pid) != blob:
            problems.append(f"{pid}/audit.jsonl raw bytes diverged")
    assert not problems, (
        f"{event} must append nothing to the audit store "
        f"(lifecycle §4 Audit-coupling / zero-write discipline), but: "
        f"{'; '.join(problems)}")


def _assert_no_phantom_commit_records(service, kind: str, *, event: str) -> None:
    """Full-store phantom-commit sweep — the executable encoding of
    "a recorded-but-not-landed commit can never occur" (T027 acceptance;
    triage r4 FP-P1 one-sided safety).

    For EVERY ``op=apply`` audit row currently stored, the claims it records
    must be backed by landed store reality:

    1. the claimed proposal record exists and shows status ``applied`` with a
       recorded ``applied_at`` (the commit the audit attests actually landed);
    2. when the row carries a version claim (create/update/rollback family),
       the active skill exists at ≥ that version;
    3. every proposal id in the row's ``invalidated`` list persisted
       ``invalidated`` — the coupled batch report agrees with what is stored.

    Evaluated over the family's controlled end-state windows (no later ops may
    mutate these records). A MISSING audit row never fails this sweep — that
    direction is the disclosed OQ-006 window and is pinned positively instead;
    only a recorded claim without its landing would be a phantom commit.
    """
    snap = _audit_store_snapshot(service, kind)
    for i, r in enumerate(snap["rows"]):
        if r.get("op") != "apply":
            continue
        where = f"row[{i}] (proposal_id={r.get('proposal_id')!r})"
        pid = r.get("proposal_id")
        assert pid is not None, f"phantom-sweep: apply row {where} lacks a proposal id"
        rec = service.get_proposal(pid)
        assert rec is not None and rec["status"] == "applied" \
            and rec.get("applied_at"), (
            f"PHANTOM COMMIT in the audit store at {event}: apply row {where} "
            f"records a commit the proposal store does not show as landed — "
            f"record={rec!r} (lifecycle §4 Audit-coupling: "
            f"'a recorded-but-not-landed commit can never occur')")
        nv = r.get("new_version")
        if nv is not None:
            sk = service.backend.get_skill(r["scope"], r["skill_id"])
            assert sk is not None and sk.version >= nv, (
                f"phantom version claim at {event}: row {where} claims "
                f"version {nv!r} but the active skill shows "
                f"{getattr(sk, 'version', None)!r}")
        for qid in r.get("invalidated") or []:
            q = service.get_proposal(qid)
            assert q is not None and q["status"] == "invalidated", (
                f"phantom batch claim at {event}: row {where} lists sibling "
                f"{qid!r} as invalidated but the store shows "
                f"{q['status'] if q else 'missing'!r}")


# --- 5. refusal with siblings present: zero audit rows, u1 contained --------

def test_refused_apply_appends_no_audit_row_with_siblings_present(backend):
    """T027 leg 1 — the PROPOSAL_STALE refusal with sibling pendings present,
    end state asserted INCLUDING THE AUDIT STORE on both backends: the failed
    apply appends nothing to either backend's audit store (sqlite rolls any
    batch-internal write back with its single BEGIN IMMEDIATE; local never
    reaches the per-branch ``_write_audit`` because the base check raises
    first), the refused proposal itself stays ``pending``, and the full-store
    phantom sweep passes over the resulting end state.

    GREEN-first by design on both legs today and durable through T028/T029:
    with the D-02 ordering move + staged commit, a failed apply flushes nothing
    anywhere — including the audit store (T029 acceptance names this family).
    The sibling-status dimension of the same scenario is T026 t1's signature
    (local RED today, F5) and is deliberately not re-asserted here so the two
    tasks' RED accounting stays separable."""
    config, service, kind = backend
    _seed(service, "global", "svc")

    u1 = _propose_update(service, "svc", "doomed u1 — audit leg")
    u2 = _propose_update(service, "svc", "bystander u2 — audit leg")

    # Base moves out from under u1 while both pendings stay live (the quickstart
    # §2 F5 row shape via the T026 house helper — product API only).
    _move_base_out_of_band(service, kind, "svc", "moved by other writer")

    audit_before = _audit_store_snapshot(service, kind)
    u1_before = _record(service, u1["proposal_id"])

    with pytest.raises(ServiceError) as ei:
        service.apply(u1["proposal_id"], session="t")
    assert ei.value.code == "PROPOSAL_STALE", ei.value.code  # A9 verbatim code

    _assert_audit_store_unchanged(audit_before, service, kind,
                                  event="refused apply(PROPOSAL_STALE) with siblings present")
    assert not [r for r in _audit_store_snapshot(service, kind)["rows"]
                if r.get("proposal_id") == u1["proposal_id"]], (
        "the refused proposal must have ZERO audit rows — it never committed")

    # Own-record containment: the refusal wrote nothing about u1 either.
    assert _record(service, u1["proposal_id"]) == u1_before and \
        _record(service, u1["proposal_id"])["status"] == "pending", (
        "refused apply mutated its own proposal record")

    _assert_no_phantom_commit_records(
        service, kind, event="post-refusal(PROPOSAL_STALE) end state")


# --- 6. injected failure at the audit boundary: nothing is recorded ----------

def test_injected_audit_boundary_failure_records_nothing(backend, monkeypatch):
    """T027 leg 2 — fault injection exactly AT the status-batch↔audit-append
    boundary (the seam that defines the OQ-006 window): ``_write_audit`` raises
    when it is handed u1's apply record, simulating the audit append failing /
    the process dying at that point. End state asserted INCLUDING THE AUDIT
    STORE on both backends:

    * zero new audit rows anywhere — sqlite rolls its whole BEGIN IMMEDIATE
      block back ("a failure rolls the audit record back with everything
      else"); local never persists a partial/torn row (the injection fires at
      method entry, before any atomic append);
    * u1 stays ``pending`` on both engines — no recorded claim, no terminal
      transition for a batch that did not complete;
    * the full-store phantom sweep passes: with nothing recorded there is by
      definition nothing recorded-but-not-landed.

    Injection-efficacy counter (standing-rule-7 pattern): ``fired >= 1`` — a
    run where the injection never reached the audit boundary FAILS, never
    silently passes. The seam is patched at the service-level ``_write_audit``
    funnel matched on the proposal id inside the call arguments, so it stays
    effective when T028 hoists the per-branch calls into one post-invalidation
    write (the task text names ``_write_audit`` as the hoisted unit) and works
    against either backend's staging internals.

    Scope note: engine-DIVERGENT surfaces are deliberately not asserted here —
    today (and after T029 on local) a failure past ``put_skill``/history leaves
    the substance landed while sqlite rolls it back; that asymmetry is the
    FS-inherent residual OQ-006 documents ("unobservable to any API-level
    assertion" — research R2), and its tolerated classification is pinned in
    test 8 below. The sibling-status dimension of this seam is T026 t1/t2's RED
    signature (local, F5) — not re-asserted here for accounting separation."""
    config, service, kind = backend
    _seed(service, "global", "svc")

    u1 = _propose_update(service, "svc", "boom payload — audit boundary")
    u2 = _propose_update(service, "svc", "bystander u2 — audit boundary")

    real_write_audit = service._write_audit
    fired = {"n": 0}

    def exploding_write_audit(*args, **kwargs):
        # Match on the proposal id wherever it appears in the call (robust to
        # argument reshuffling); only u1's apply record detonates — seed rows
        # and other proposals pass through to the real funnel.
        haystack = " ".join(map(repr, args)) + " " + repr(kwargs)
        if u1["proposal_id"] in haystack:
            fired["n"] += 1
            raise RuntimeError("injected audit-boundary failure (OQ-006 window)")
        return real_write_audit(*args, **kwargs)

    # Fixture-scoped patch (auto-restored at teardown; the post-failure
    # assertions below only read store state, never write through the funnel).
    monkeypatch.setattr(service, "_write_audit", exploding_write_audit)
    audit_before = _audit_store_snapshot(service, kind)
    with pytest.raises(RuntimeError, match="audit-boundary failure"):
        service.apply(u1["proposal_id"], session="t")

    assert fired["n"] >= 1, (
        "the injection never reached the audit boundary — this run proves "
        "nothing about the OQ-006 window and must FAIL, not pass silently")

    _assert_audit_store_unchanged(audit_before, service, kind,
                                  event="audit-boundary-injected apply failure")
    assert not [r for r in _audit_store_snapshot(service, kind)["rows"]
                if r.get("proposal_id") == u1["proposal_id"]], (
        "a failed audit append must leave ZERO recorded claim for u1 — "
        "'a recorded-but-not-landed commit can never occur'")

    rec = _record(service, u1["proposal_id"])
    assert rec["status"] == "pending" and not rec.get("applied_at"), (
        f"in-block audit failure must leave the proposal pending: {rec!r}")

    _assert_no_phantom_commit_records(
        service, kind, event="post-injection(audit-boundary) end state")


# --- 7. success path: the coupled audit row tells the truth ------------------

def test_success_audit_row_couples_real_invalidated_batch(backend):
    """T027 leg 3 — observable consequence of the Audit-coupling guarantee on
    the happy path, both backends: a successful apply with sibling pendings
    lands EXACTLY ONE new audit row for the applied proposal, appended after
    an untouched prior store (append-only prefix identity — Constitution III),
    and that row's content matches landed reality field-for-field:

    * ``invalidated`` == the real batch {u2, u3} AND each listed sibling
      actually persisted ``invalidated`` in the proposal store (the coupled
      report agrees with what is stored — no phantom or missing entries);
    * the version claim lands (active skill at v2) and the history/recovery
      surface independently carries it (version-2 row digest == the proposal's
      declared ``content_sha256``) — the "recoverable from history/runs
      records" half of the OQ-006 disclosure stays true by construction;
    * field-level audit content asserted explicitly (op/action/scope/skill/
      version/reason/session), T = timestamp excluded from strict equality.

    GREEN-first regression net on both legs today (the current flow already
    writes the real list through ``_write_audit``) that stays green through
    T028/T029 — their hoisted single audit write "receives the real
    ``invalidated`` list" with unchanged shape, flushed status-batch-then-audit."""
    config, service, kind = backend
    _seed(service, "global", "svc")

    u1 = _propose_update(service, "svc", "u1 audit-coupled payload")
    u2 = _propose_update(service, "svc", "u2 bystander")
    u3 = _propose_update(service, "svc", "u3 bystander")

    rec_u1 = service.get_proposal(u1["proposal_id"])
    audit_before = _audit_store_snapshot(service, kind)

    res = service.apply(u1["proposal_id"], session="audit-couple-t")
    assert res["ok"], res

    after = _audit_store_snapshot(service, kind)

    # Append-only prefix identity: every pre-existing row survives byte/field-
    # identical, in order; exactly one new row was appended for this apply.
    assert len(after["rows"]) == len(audit_before["rows"]) + 1, (
        f"expected exactly ONE new audit row for the successful apply: "
        f"{len(audit_before['rows'])} → {len(after['rows'])}")
    assert after["rows"][:-1] == audit_before["rows"], (
        "a successful apply must not mutate or reorder pre-existing audit rows")

    added = dict(after["rows"][-1])
    ts = added.pop("ts", None)
    assert ts, f"audit row lacks a timestamp: {added!r}"
    expected_invalidated = {u2["proposal_id"], u3["proposal_id"]}
    landed_invalidated = set(added.pop("invalidated") or [])
    assert landed_invalidated == expected_invalidated, (
        f"coupled audit row must carry the REAL invalidated batch: "
        f"{sorted(landed_invalidated)} != {sorted(expected_invalidated)}")

    # Explicit field-level content assertions (audit shape unchanged per T028).
    assert added["op"] == "apply", added
    assert added["action"] == "update", added
    assert added["proposal_id"] == u1["proposal_id"], added
    assert added["scope"] == "global" and added["skill_id"] == "svc", added
    assert added["new_version"] == 2, f"version claim wrong: {added!r}"
    assert added["reason"] == rec_u1["reason"], added
    assert added["session"] == "audit-couple-t", added

    # The claims land in the store: version present at the claimed level …
    row = service.backend.get_skill("global", "svc")
    assert row is not None and row.version >= 2, (
        f"version claim did not land with the batch: {row!r}")
    # … and the recovery surface independently carries it — OQ-006's
    # "recoverable from history/runs records" half, asserted positively so a
    # future refactor that drops the history write alongside an audit hoist is
    # caught even while the audit row itself looks fine.
    hist = service.backend.get_history("global", "svc")
    assert any(h["version"] == 2 and
               h["content_sha256"] == rec_u1["content_sha256"] for h in hist), (
        f"history recovery evidence missing for the landed version: {hist!r}")

    # Full-store phantom sweep over the success end state: every recorded
    # claim — including this new coupled row's — is backed by landed reality.
    _assert_no_phantom_commit_records(
        service, kind, event="post-success(audit-coupled) end state")


# --- 8. OQ-006 worst case: the window shape is tolerated and recoverable -----

def test_oq006_window_shape_is_recoverable_and_never_phantom(backend):
    """T027 leg 4 — the OQ-006 worst-case assertion itself, executable on both
    backends today. Contract §4 Audit-coupling row, verbatim: *"The residual
    crash window between status-flush and audit-append is covered by the OQ-006
    documented prefix-window disclosure (worst case: an apply landed without its
    audit row — recoverable from history/runs records; a recorded-but-not-landed
    commit can never occur)."*

    research R2 records that this flush-phase residual is "unobservable to any
    API-level assertion" on today's per-call-commit local backend (it becomes
    the T029 staged-flush prefix window after D-02 lands) — so the state a kill
    -9 between status-flush and audit-append would leave behind is CONSTRUCTED
    here through the product's own store APIs, faithfully: substance landed at
    the claimed version + history row carrying the proposal's declared digest +
    the full status batch flushed (u2 invalidated, u1 applied+applied_at) +
    ZERO new audit rows. Then both oracle legs are asserted over that end state:

    1. tolerated-shape classification — the append-only store gained nothing
       and nothing was torn (atomic-append discipline holds even inside the
       window), and the full-store phantom sweep PASSES: a landed apply with a
       missing audit row is never flagged; only false claims would be. That is
       precisely "a recorded-but-not-landed commit can never occur" while the
       opposite direction stays within the disclosed, recoverable window;
    2. recoverability — from history/runs surfaces alone the landing fully
       reconstructs: version-2 history row with the proposal's ``content_sha256``,
       active skill at v2 carrying the applied content, and both proposal
       records showing their flushed statuses. No audit row is needed to prove
       WHAT landed — which is what makes the window recoverable per OQ-006.

    A non-vacuity leg closes the test: a fabricated ``op=apply`` claim for a
    record that did NOT land must make the sweep raise — proving the oracle
    actively enforces impossibility instead of passing vacuously."""
    config, service, kind = backend
    _seed(service, "global", "svc")

    u1 = _propose_update(service, "svc", "window payload u1")
    u2 = _propose_update(service, "svc", "bystander u2 — window state")
    rec_u1 = service.get_proposal(u1["proposal_id"])

    audit_before = _audit_store_snapshot(service, kind)

    # --- construct the exact post-crash residue (product store APIs only) ----
    # What apply's batch would have made durable BEFORE reaching the audit
    # append: substance at v2 …
    service.backend.put_skill(
        "global", "svc", rec_u1["content"], 2,
        "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00")
    # … the history row that carries the recovery evidence (the same record
    # shape ``_append_history`` writes inside every versioned apply branch) …
    service.backend.append_history("global", "svc", {
        "version": 2, "ts": "2026-01-01T00:00:01+00:00", "action": "update",
        "reason": rec_u1["reason"], "source": "agent", "session": "",
        "prev_sha256": rec_u1["base_sha256"],
        "content_sha256": rec_u1["content_sha256"],
        "content": rec_u1["content"],
    })
    # … and the full status batch flushed (the pinned order's FIRST phase).
    service.backend.set_proposal_status(u2["proposal_id"], "invalidated")
    service.backend.set_proposal_status(
        u1["proposal_id"], "applied", applied_at="2026-01-01T00:00:02+00:00")
    # … the crash hits HERE, before any audit append. Zero audit rows added —
    # that absence IS the disclosed OQ-006 window state under test.

    # Oracle leg 1 — tolerated-shape classification over the end state.
    _assert_audit_store_unchanged(audit_before, service, kind,
                                  event="constructed OQ-006 window state")
    assert not [r for r in _audit_store_snapshot(service, kind)["rows"]
                if r.get("proposal_id") == u1["proposal_id"]], (
        "the constructed window must contain no audit row for the landed-but-"
        "unrecorded apply — that absence is the OQ-006 disclosure, not a defect")

    # The sweep PASSES on this state: missing-row direction never flagged.
    _assert_no_phantom_commit_records(
        service, kind, event="constructed OQ-006 window (landed, unrecorded)")

    # Oracle leg 2 — recoverability from history/runs surfaces alone.
    hist = service.backend.get_history("global", "svc")
    assert any(h["version"] == 2 and
               h["content_sha256"] == rec_u1["content_sha256"] for h in hist), (
        f"OQ-006 recoverability broken: history no longer reconstructs the "
        f"landed version without its audit row: {hist!r}")
    row = service.backend.get_skill("global", "svc")
    assert row is not None and row.version == 2 \
        and row.content == rec_u1["content"], (
        f"OQ-006 recoverability broken: active skill no longer carries the "
        f"landed content: {row!r}")
    r_u1 = _record(service, u1["proposal_id"])
    assert r_u1["status"] == "applied" and r_u1.get("applied_at"), (
        f"window construction lost its flushed status batch: {r_u1!r}")
    assert _record(service, u2["proposal_id"])["status"] == "invalidated", (
        "window construction lost the sibling invalidation flush")

    # Non-vacuity leg — prove the oracle CATCHES a recorded-but-not-landed
    # claim instead of passing vacuously: fabricate an apply row for u2, whose
    # record shows ``invalidated`` (never landed an apply), and require the
    # sweep to flag it. Deliberately last; store state is test-scoped only.
    service.backend.append_audit([{
        "ts": "2026-01-01T00:00:03+00:00", "op": "apply", "action": "update",
        "proposal_id": u2["proposal_id"], "scope": "global", "skill_id": "svc",
        "new_version": 9, "reason": "fabricated phantom for oracle probe",
        "session": "", "invalidated": [],
    }])
    with pytest.raises(AssertionError) as caught:
        _assert_no_phantom_commit_records(
            service, kind, event="oracle non-vacuity probe (planted phantom)")
    assert u2["proposal_id"] in str(caught.value), (
        f"the planted phantom claim was not named by the sweep: {caught.value}")
