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
