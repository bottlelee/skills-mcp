"""T033 (US4) integration tests — FR-009 expired marking + no-premature-reclaim.

Spec scenarios seeded here (spec.md US4 acceptance list):

* US4-s2 — a pending whose ``expires`` lies past the grace boundary is marked
  ``expired`` by GC on BOTH backends (persisted literal). SC-004 tail, verbatim:
      pendings older than TTL + 7 days are reported expired by both backends after GC
* US4-s3 — protected pendings survive any GC activity, verbatim fragments:
      "it is never marked expired, invalidated, or pruned (no premature reclamation)"
      ... and the trigger framing "GC runs for unrelated reasons".

Binding formula (P-D ruling — do NOT re-litigate)
-------------------------------------------------
contracts/proposal-lifecycle-contracts.md §2 notation:

    grace window G = 7 days; `now` evaluated at GC run.

§2 row 1 pins the condition:

    mark a `pending` proposal `expired` ⟺ `now > expires + G` (equivalently: age-from-created > TTL + 7d)

The double-counted-TTL reading tension is honestly recorded and tie-broken in
research.md R9; per that record "The chosen arithmetic remains binding for
implement/tests; do not re-litigate from FR-009/US4-s2 wording." tasks.md Notes
(P-D prohibition): the FR-009 expired-marking formula `mark ⟺ now > expires + G`
(G=7d) is BINDING for implement/tests. This module tests THAT formula and
nothing else; data-model §1.1 carries the same arithmetic ("`pending → expired`
by GC when `now > expires + 7d` (both backends, D-06); within-validity and
in-grace pendings are never marked or reclaimed early (US4-s3). Lazy apply-time
marking of already-expired proposals is existing behavior, unchanged.").

Grace-boundary construction note (strict inequality ``>``)
----------------------------------------------------------
The acceptance core "grace-window boundary cases untouched" is pinned by
constructing seeds that fall EXACTLY on both sides of the binding formula:

* Equality side (t3a): ``now_iso`` passed to GC equals ``expires + G`` to the
  microsecond — under strict ``>`` this must NOT mark. This single case kills
  any ``>=``-flavoured implementation; it is derived from the record's own
  persisted ``expires`` field, so it never drifts with wall clock.
* Past side (t1/t3b): ``now`` strictly greater than ``expires + G`` by a
  documented margin of PAST_MARGIN_DAYS = 1 day. The margin exists for
  implementation-reading robustness only — an exact-datetime reading AND an
  integer-day-truncating reading of the binding formula both mark there, while
  the equality case above carries the full strictness burden. This is precision
  about WHERE the boundary sits (on ``expires + G``, not somewhere inside the
  grace window), not a relaxation: nothing in the contract fixes GC-internal
  arithmetic shape, and sub-day epsilons would test T035's implementation
  choices rather than its contract.

Marking fires under SHIPPED DEFAULT retention knobs — C-0 citation rule
-----------------------------------------------------------------------
Every default-knobs leg here runs with the fixture-built shipped configuration.
lifecycle §5 Defaults row defines the (0/0) pair this module leans on:

    `MCP_SKILLS_AUDIT_KEEP_DAYS` = 0, `MCP_SKILLS_PROPOSAL_KEEP_DAYS` = 0 ⇒ never pruned regardless of age ... GC `keep_days==0` early-return already exists both backends — no GC logic change for the default path; the early return gates retention-based pruning only; the FR-009 expired-marking duty (§2/§6) applies regardless of retention knobs

and §6 pins marking independence once more: "a `keep_days==0` early return
gates pruning only, never FR-009 expired-marking". The C-0 qualifier sentence
is quoted verbatim at each assertion site that documents this behavior. Note
the archive knob is NOT part of the (0/0) retention pair (it defaults to 180);
§5's Defaults row names exactly the audit/proposal knobs, so only those are
premise-guarded here.

Persisted state vs computed view — why every assertion reads raw backend APIs
-----------------------------------------------------------------------------
A9 ledger item 4 (plan.md) is explicit: the expired representation is "Not a
computed-only view: cap counting needs the persisted mark to distinguish
\"expired-marked-but-not-yet-pruned\" (counts as unresolved) from within-validity
pendings". The trap this module refuses to walk into: ``service.list_proposals``
runs records through ``_pending_view``, which DISPLAYS any pending whose
``expires`` has passed as "expired" at read time — a computed projection that
would make an unmarked record LOOK marked (and would turn the RED-first legs of
this module vacuously GREEN). All status/presence assertions therefore go
through ``backend.get_proposal`` / ``backend.list_proposals`` raw reads only.

Cap-accounting interaction — division with T031 (no duplicate drift)
---------------------------------------------------------------------
T031 acceptance #3: "expired-marked-unpruned pendings keep counting toward the
cap (data-model.md §4 row 2) asserted in interaction with T033."
T033 acceptance: "marking observable as persisted `status==\"expired\"` on both
backends under default knobs; grace-window boundary cases untouched;
cap-accounting interaction asserted together with T031."

The T031 implement record adjudicated the split explicitly: "acceptance #3's
cap-accounting half is authored COMPLETE in this module, not a partial anchor"
and "the MARKING half（GC duty ⟺ `now > expires + G`, lifecycle §2/§6）stays in
T033's module per its own acceptance text ... division recorded here so neither
task silently drops the interaction." Accordingly:

* THIS module (marking side) pins that GC marking persists exactly ``"expired"``
  and leaves the record present/unpruned under default retention — i.e. it stays
  a member of the unresolved class per data-model §4 row 2 ("`expired` but not
  yet pruned/discarded | **yes**"). data-model §3 adds: "expired-marked pendings
  become pruning-eligible only after GC marks them (§1.1) and only under positive
  retention; while unpruned they keep counting toward the pending cap (§4)."
* T031 t4 (counting side, already landed GREEN) owns the arithmetic proof: an
  expired-marked member keeps consuming quota so the N+1th propose is rejected
  with ``count == cap``. That rejection flow is deliberately NOT re-authored here
  — duplication across modules is how fixtures drift apart silently.

Vocabulary (A9 ledger item 4 / lifecycle §1, standing rule 2 — verbatim)
------------------------------------------------------------------------
"Recorded statuses are exactly: `pending`, `applied`, `discarded`,
`invalidated`, `expired`." and "No sixth status string may be introduced". The
persisted literal ``"expired"`` is asserted as an exact string in both backends'
instances (identical vocabulary = the same assertion runs unchanged under both
conftest parameters, NFR-004).

RED-first / GREEN-first classification (attribution: T035 lands GC marking)
---------------------------------------------------------------------------
HEAD's ``gc_expired_proposals`` skips pendings entirely — plan coverage-map FR-009
row: "currently skip pendings — the F3 root" — so:

* t1, t2-control-gate, t3b  → DESIGNED RED pre-hardening; every failure carries
  T035 attribution in its message. Unimplemented behavior asserted: GC pending→
  expired marking under ``now > expires + G`` regardless of retention knobs.
* t2 protected-member gates, t3a, t4 → GREEN-first by design (they pin shipped
  inertness / the untouched lazy refusal). Their value is regression detection:
  they must STAY green when T035 lands, and t2/t3a are exactly the mutation
  targets that turn red if T035 over-marks or implements ``>=`` instead of ``>``.

Out of scope here (route notes): GC lock/write discipline under contention is
T036's surface and the injected-GC-race fault test is T037 — this module
asserts observable persisted state only, never locking internals (§6 pins the
obligation; "statement-level lock order inside the GC refactor = implement
discretion"). Time simulation is record-timestamp manipulation only (no clock
mocking of the store layer), per lifecycle §5's zero-prune-proof method row.

Seed channel note: ``expires`` is rewritten through the SHIPPED status API
(``set_proposal_status(pid, "pending", expires=...)`` — whitelisted column on
sqlite, record extra locally; the exact pattern test_us2_propose_apply.py::
test_lazy_ttl_expiry uses); ``created`` has no whitelisted channel and is aged
with the T021-pattern record-timestamp surgery (test_retention_defaults_gc.py::
_age_proposal_created) so BOTH §2 row-1 formulations hold for every seed:
the binding ``now > expires + G`` anchors on ``expires``, while the invariant
``expires == created + TTL`` keeps the parenthetical age-from-created reading
true simultaneously — no seed can false-red a conforming implementation that
reads either formulation.

Overlap disclosure (drift guard): t4 complements existing shipped-behavior
coverage of the lazy refusal (test_us2_propose_apply.py::test_lazy_ttl_expiry,
test_crosscutting_shapes.py PROPOSAL_EXPIRED param). No legacy test is modified;
the §SC-002 Legacy-Test Register stays at exactly one entry. The co-located leg
exists because lifecycle §2 row 3 makes "refusal unchanged" a contractual
obligation OF THIS feature's blast radius — T035 must not disturb it, and the
FR-009 family should own a regression net for that clause next to the marking
duties it constrains.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from mcp_skills.service import ServiceError, iso, utcnow
from mcp_skills.store.local import LocalFSBackend

from tests.helpers import build_skill_content

SCOPE = "global"

# Contract §2 notation (verbatim): grace window G = 7 days. Binding formula:
# mark ⟺ now > expires + G — P-D ruling; do not re-litigate from other wording.
GRACE_DAYS = 7

# Documented margin for the strictly-past side (t1/t3b): 1 day keeps every seed
# unambiguously past `expires + G` under both an exact-datetime reading and an
# integer-day-truncating reading of the binding formula. The equality-side pin
# (t3a) carries the strictness burden; see module docstring §"Grace-boundary
# construction note". Deliberately NOT sub-day: contract fixes the boundary, not
# GC-internal arithmetic shape.
PAST_MARGIN_DAYS = 1

# Mid-grace age for t2's protected in-grace member: expires 2 days back sits
# strictly inside `expires < now <= expires + G` with a full day of slack on the
# far side — robust to wall-clock drift during the test run and to either
# arithmetic reading.
IN_GRACE_AGE_DAYS = 2

# t4 seeds past expiry but WITHIN grace (lazy refusal must fire regardless; GC
# marking must NOT fire in that window — same clause, two consumers).
LAZY_PAST_EXPIRY_DAYS = 1

# Repeated best-effort rounds: "never ... by GC run for unrelated reasons"
# (US4-s3) is a property of EVERY run, so the service-layer entry point is
# invoked more than once; t2 uses fewer rounds than t1 only because its
# protected-member gates are the burden, not repetition count.
BEST_EFFORT_ROUNDS_T1 = 3
BEST_EFFORT_ROUNDS_T2 = 2

# Persisted status literals — A9 ledger item 4 / lifecycle §1 (standing rule 2:
# verbatim, no re-derivation). VOCABULARY is the frozen five-status set; a sixth
# string anywhere in scope fails the vocabulary gate.
STATUS_PENDING = "pending"
STATUS_EXPIRED = "expired"
VOCABULARY = frozenset(
    {"pending", "applied", "discarded", "invalidated", "expired"})

C0_QUALIFIER = (
    "the early return gates retention-based pruning only; the FR-009 "
    "expired-marking duty (§2/§6) applies regardless of retention knobs")

T035_ATTRIBUTION = (
    "FR-009 GC expired-marking is not implemented at HEAD: gc_expired_proposals "
    "\"currently skip pendings — the F3 root\" (plan coverage-map FR-009 row); "
    "the marking behavior asserted here lands at T035")


# --- premise guards / seed + age helpers ------------------------------------

def _assert_default_retention_config(config):
    """SHIPPED-defaults premise guard for every GC leg in this module.

    Fails loudly if either retention knob of lifecycle §5's Defaults row is
    ambient-set or loaded non-zero — a default-knobs verdict misattributed to an
    operator override would poison the C-0 claim ("marking fires under the
    shipped 0/0 pair"). ``(0/0)`` = `MCP_SKILLS_AUDIT_KEEP_DAYS` and
    ``MCP_SKILLS_PROPOSAL_KEEP_DAYS`` per §5 verbatim; the archive knob is not
    part of that pair (default 180) and is deliberately not guarded here.
    """
    for var in ("MCP_SKILLS_AUDIT_KEEP_DAYS", "MCP_SKILLS_PROPOSAL_KEEP_DAYS"):
        assert var not in os.environ, (
            f"{var} is set in the environment — this module's GC legs run under "
            f"SHIPPED DEFAULT retention knobs (lifecycle §5 Defaults row: "
            f"`MCP_SKILLS_AUDIT_KEEP_DAYS` = 0, `MCP_SKILLS_PROPOSAL_KEEP_DAYS` "
            f"= 0); current value: {os.environ[var]!r}")
    assert config.audit_keep_days == 0 and config.proposal_keep_days == 0, (
        f"fixture-built config must carry the shipped retention defaults 0/0; "
        f"got audit={config.audit_keep_days!r} proposal={config.proposal_keep_days!r}")


def _propose_pending(service, slug: str, reason: str) -> str:
    """Seed one live-pending create-proposal through the shipped propose API."""
    resp = service.propose(
        action="create", scope=SCOPE, skill_id=slug,
        content=build_skill_content(slug, f"T033 marking seed {slug}", ["ops"],
                                    scope=SCOPE),
        reason=reason)
    assert isinstance(resp, dict) and resp.get("ok") is True, \
        f"seed proposal {slug!r} must be accepted; got {resp!r}"
    return resp["proposal_id"]


def _parse_ts(stamp: str) -> datetime:
    """Parse a stored ISO-8601 UTC stamp (same convention as the GC code paths)."""
    return datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def _rewrite_created(service, pid: str, stamp: str) -> None:
    """Rewrite a proposal record's ``created`` — T021-pattern record-timestamp
    surgery (test_retention_defaults_gc.py::_age_proposal_created), the only
    channel available for this field (sqlite's set_proposal_status whitelist
    covers status/applied_at/target_scope/expires but NOT created)."""
    backend = service.backend
    if isinstance(backend, LocalFSBackend):
        for root in (backend.home, backend.project):
            if root is None:
                continue
            path = Path(root) / "proposals" / f"{pid}.json"
            if path.is_file():
                data = json.loads(path.read_text(encoding="utf-8"))
                data["created"] = stamp
                path.write_text(json.dumps(data), encoding="utf-8")
                return
        raise AssertionError(f"proposal file for {pid} not found")
    backend._conn().execute(
        "UPDATE proposals SET created = ? WHERE id = ?", (stamp, pid))
    backend._conn().commit()


def _age_pending_expires(service, config, pid: str,
                         target_expires: datetime) -> str:
    """Backdate a pending's ``expires`` through the SHIPPED status API and age
    ``created`` consistently, preserving the record invariant
    ``expires == created + TTL`` so both §2 row-1 formulations hold for the seed.

    Returns the persisted ``expires`` string (ISO-8601 UTC). Status stays
    exactly `"pending"` throughout — this helper constructs AGE, never marking;
    the pending→expired transition under test is GC's job alone (contrast the
    T031-t4 fixture channel `set_proposal_status(pid, "expired", ...)` which
    seeds an ALREADY-marked state for cap accounting — different semantics,
    deliberately not reused here).
    """
    expires_iso = iso(target_expires)
    # shipped channel: whitelisted column sqlite-side / record-extra local-side;
    # same pattern as test_us2_propose_apply.py::test_lazy_ttl_expiry.
    service.backend.set_proposal_status(pid, STATUS_PENDING, expires=expires_iso)
    created_stamp = iso(target_expires - timedelta(hours=config.proposal_ttl_hours))
    _rewrite_created(service, pid, created_stamp)
    return expires_iso


def _raw_record(service, pid: str):
    """PERSISTED record read (backend raw API — NOT service.list_proposals /
    _pending_view, which compute a display-only "expired" for past-expiry
    pendings; see module docstring §"Persisted state vs computed view")."""
    rec = service.backend.get_proposal(pid)
    assert rec is not None, \
        f"proposal {pid} must remain retrievable through the raw backend read API"
    return rec


def _frozen_fields(rec: dict) -> dict:
    """The fields marking duties must never mutate on records they do not mark."""
    return {k: rec[k] for k in ("status", "created", "expires")}


# ===========================================================================
# t1 — US4-s2 core: GC marks a past-grace-boundary pending `expired`, persisted,
# under SHIPPED DEFAULT retention knobs (0/0). DESIGNED RED pre-hardening → T035.
# ===========================================================================

def test_gc_marks_pending_past_grace_boundary_under_default_knobs(backend):
    """US4-s2 / SC-004 tail: a pending whose expiry+grace boundary lies in the
    past is marked `expired` by best-effort GC on both backends, under the
    shipped default retention knobs — with the C-0 qualification carried at the
    gate (verbatim):

        "the early return gates retention-based pruning only; the FR-009
        expired-marking duty (§2/§6) applies regardless of retention knobs"

    GC rides the service's real entry point `_gc_best_effort` (lifecycle §6:
    "GC marking rides `_gc_best_effort`'s existing post-apply invocation
    (service.py L838–845); do NOT add propose-time/list-time triggers (A4).") —
    invoked here directly per the T021 default-config-leg precedent; cadence is
    NOT widened by this test.
    """
    config, service, _kind = backend
    _assert_default_retention_config(config)

    pid = _propose_pending(service, "marking-core", "t033 US4-s2 core marking seed")
    pre = _raw_record(service, pid)
    assert pre["status"] == STATUS_PENDING, \
        f"fixture gate: seeded proposal must start live-pending; got {pre['status']!r}"

    # Age past the binding boundary with the documented margin:
    # expires := now − (G + PAST_MARGIN_DAYS)  ⇒  expires + G ≈ yesterday < now.
    target = utcnow() - timedelta(
        days=GRACE_DAYS + PAST_MARGIN_DAYS)
    expires_iso = _age_pending_expires(service, config, pid, target)

    # Fixture-arithmetic gate (T032 precedent — the scenario must be provably
    # live before GC is blamed for it): the boundary derived from the record's
    # OWN persisted expires sits strictly in the past by ≥ PAST_MARGIN_DAYS.
    rec = _raw_record(service, pid)
    assert rec["expires"] == expires_iso and rec["status"] == STATUS_PENDING, \
        f"seed fixture drift: expires not persisted as seeded ({rec!r})"
    boundary = _parse_ts(rec["expires"]) + timedelta(days=GRACE_DAYS)
    now_gate = utcnow()
    assert (now_gate - boundary).total_seconds() >= PAST_MARGIN_DAYS * 86400 / 2, \
        f"fixture gate: boundary {boundary.isoformat()} must sit ≥ half a margin " \
        f"day in the past at GC time; got now={now_gate.isoformat()}"

    for _ in range(BEST_EFFORT_ROUNDS_T1):
        service._gc_best_effort()

    # --- marking gate (the designed red) ------------------------------------
    marked = service.backend.get_proposal(pid)
    assert marked is not None, f"marked proposal {pid} vanished from the store"
    assert marked["status"] == STATUS_EXPIRED, (
        f"US4-s2 FAIL: pending past `expires + G` was NOT marked — persisted "
        f"status is {marked['status']!r}, want exactly \"expired\" (A9 ledger "
        f"item 4 literal; lifecycle §1 vocabulary). {T035_ATTRIBUTION}. This leg "
        f"runs under the shipped default retention knobs (0/0); per lifecycle "
        f"§5, \"{C0_QUALIFIER}\" — a keep_days==0 early return must gate pruning "
        f"only and never this marking duty.")

    # Non-destructive marking: the transition writes status ONLY. Record stays
    # present/unpruned under default retention (§2 row 4: expired becomes
    # retention-prunable under POSITIVE settings only, "(default 0 ⇒ never)")
    # and keeps its timestamp fields intact — it therefore remains a member of
    # the unresolved counting class (data-model §4 row 2); the cap arithmetic
    # itself is T031 t4's landed proof and is deliberately not re-authored here.
    assert marked["expires"] == expires_iso, \
        f"marking must not mutate `expires`; got {marked['expires']!r}"
    assert _parse_ts(marked["created"]) < _parse_ts(marked["expires"]), \
        "marking must not disturb the created/expires invariant"

    records = service.backend.list_proposals(SCOPE)
    by_id = {r["id"]: r for r in records}
    assert pid in by_id, (
        f"expired-marked-but-unpruned record must still be listed (unpruned under "
        f"default retention ⇒ unresolved-class member per data-model §4 row 2); "
        f"ids present: {sorted(by_id)}")
    # Vocabulary gate — identical persisted vocabulary on both backends, no sixth
    # status string anywhere in scope (lifecycle §1; A9 ledger item 4).
    stray = {r["status"] for r in records} - VOCABULARY
    assert not stray, \
        f"sixth/unknown status string(s) observed: {sorted(stray)} — lifecycle §1 " \
        f"freezes the vocabulary to exactly pending/applied/discarded/invalidated/expired"
    assert by_id[pid]["status"] == STATUS_EXPIRED, \
        f"raw listing must show the persisted mark for {pid}; got " \
        f"{by_id[pid]['status']!r} — computed views are not evidence (A9 item 4)"


# ===========================================================================
# t2 — US4-s3: within-validity and in-grace pendings are NEVER marked,
# invalidated, or pruned early by GC runs for unrelated reasons. Mixed store with
# a past-boundary control so the family is non-vacuous post-T035. Gate order is
# load-bearing: protected gates FIRST (green-first today), control gate LAST
# (designed red → T035).
# ===========================================================================

def test_within_validity_and_in_grace_pendings_never_reclaimed_early(backend):
    """US4-s3 verbatim fragments pinned here: a pending that "was merely slow to
    be applied but is still within its validity" must never see GC activity turn
    into "it is never marked expired, invalidated, or pruned (no premature
    reclamation)" — including when "GC runs for unrelated reasons" (repeated
    best-effort rounds), and per lifecycle §2 row 2: "proposals within validity
    (`now ≤ expires`) or inside grace (`expires < now ≤ expires + G`) are never
    marked, invalidated, or pruned by GC".

    GREEN-first legs today (shipped GC skips pendings wholesale); regression net
    for T035 — if marking lands without the age condition honored precisely, the
    protected gates below turn red. The control member proves the very same GC
    invocation DOES act on a genuinely past-boundary sibling in this store shape
    (that leg is the designed red → T035 pre-hardening).
    """
    config, service, _kind = backend
    _assert_default_retention_config(config)

    fresh_pid = _propose_pending(service, "protect-within-validity",
                                 "t033 US4-s3 within-validity protected seed")
    grace_pid = _propose_pending(service, "protect-in-grace",
                                 "t033 US4-s3 in-grace protected seed")
    ctrl_pid = _propose_pending(service, "reclaim-control",
                                "t033 US4-s3 past-boundary control seed")

    # Age ONLY the grace + control members; the fresh member keeps its shipped
    # propose-time expiry (≈ now + TTL) untouched — within validity by
    # construction. Margins: in-grace age 2d vs G=7d leaves a full day of slack
    # on the boundary side; control carries PAST_MARGIN_DAYS like t1.
    _age_pending_expires(service, config, grace_pid,
                         utcnow() - timedelta(days=IN_GRACE_AGE_DAYS))
    _age_pending_expires(service, config, ctrl_pid,
                         utcnow() - timedelta(days=GRACE_DAYS + PAST_MARGIN_DAYS))

    # --- fixture-arithmetic gates: each member's scenario is provably live -----
    now_gate = utcnow()
    fresh_rec = _raw_record(service, fresh_pid)
    assert fresh_rec["status"] == STATUS_PENDING \
        and _parse_ts(fresh_rec["expires"]) > now_gate, (
            f"fixture gate: within-validity seed must be pending with future "
            f"expiry; got {fresh_rec!r}")

    grace_rec = _raw_record(service, grace_pid)
    g_exp = _parse_ts(grace_rec["expires"])
    assert grace_rec["status"] == STATUS_PENDING \
        and g_exp < now_gate <= g_exp + timedelta(days=GRACE_DAYS), (
            f"fixture gate: in-grace seed must satisfy `expires < now <= expires "
            f"+ G`; got expires={grace_rec['expires']!r} vs now={now_gate.isoformat()}")

    ctrl_rec = _raw_record(service, ctrl_pid)
    c_bound = _parse_ts(ctrl_rec["expires"]) + timedelta(days=GRACE_DAYS)
    assert (now_gate - c_bound).total_seconds() >= PAST_MARGIN_DAYS * 86400 / 2, \
        f"fixture gate: control boundary {c_bound.isoformat()} must sit in the " \
        f"past at GC time; got now={now_gate.isoformat()}"

    frozen_before = {p: _frozen_fields(_raw_record(service, p))
                     for p in (fresh_pid, grace_pid)}

    for _ in range(BEST_EFFORT_ROUNDS_T2):
        service._gc_best_effort()

    # --- protected gates FIRST — green-first today; T035 over-marking detector --
    records = {r["id"]: r for r in service.backend.list_proposals(SCOPE)}
    for pid, before in frozen_before.items():
        assert pid in records, (
            f"protected proposal {pid} was PRUNED by GC — lifecycle §2 row 2 "
            f"forbids pruning within-validity/in-grace pendings at any knob "
            f"setting; ids present: {sorted(records)}")
        after = _frozen_fields(_raw_record(service, pid))
        assert after == before, (
            f"US4-s3 FAIL: protected proposal {pid} changed under GC runs for "
            f"unrelated reasons — before={before!r} after={after!r}. Within-validity "
            f"and in-grace pendings are never marked, invalidated, or pruned by GC "
            f"(lifecycle §2 row 2; FR-009 tail: \"Proposals still within validity "
            f"or within the grace window remain fully actionable and are never "
            f"reclaimed early.\"). If this fires on the marked/invalidated side, "
            f"T035's marking leaked past its age condition.")

    # --- control gate LAST — designed red pre-hardening → T035 -----------------
    ctrl = service.backend.get_proposal(ctrl_pid)
    assert ctrl is not None and ctrl["status"] == STATUS_EXPIRED, (
        f"US4-s2 control FAIL: the past-boundary sibling in this very store was "
        f"not marked (persisted status "
        f"{ctrl['status'] if ctrl else '<record missing>'!r}) — without a live "
        f"control this family could not distinguish 'protected members survived' "
        f"from 'GC did nothing at all'. {T035_ATTRIBUTION}. Runs under shipped "
        f"default knobs (0/0): \"{C0_QUALIFIER}\".")


# ===========================================================================
# t3a — grace-window boundary EQUALITY: now == expires + G must NOT mark
# (strict `>`). GREEN-first today; the strictness pin T035 must keep green.
# Direct backend call with an EXPLICIT now_iso — wall clock cannot drift this
# case, which is precisely why _gc_best_effort's real-time entry point cannot
# express it.
# ===========================================================================

def test_grace_window_boundary_equality_not_marked(backend):
    """The binding formula marks ⟺ `now > expires + G` — STRICTLY greater. At
    exact equality the record sits ON the boundary and must remain pending:
    this case is "grace-window boundary cases untouched" (T033 acceptance) in
    its most literal form, and it kills any ``>=``-flavoured implementation of
    T035's marking condition.

    now_iso is derived from the record's OWN persisted ``expires`` field plus
    exactly GRACE_DAYS — deterministic at microsecond resolution under either
    backend's stored ISO string (uniform UTC, no rounding in the comparison
    path). The GC call rides the shipped default knob value
    (config.proposal_keep_days == 0, premise-guarded) so the leg simultaneously
    exercises C-0: at keep_days==0 marking is still what runs — and here its
    correct verdict for THIS seed is "no mark".
    """
    config, service, _kind = backend
    _assert_default_retention_config(config)

    pid = _propose_pending(service, "boundary-equality",
                           "t033 grace-boundary equality seed")
    rec = _raw_record(service, pid)
    boundary_iso = iso(_parse_ts(rec["expires"]) + timedelta(days=GRACE_DAYS))
    assert _parse_ts(boundary_iso) - _parse_ts(rec["expires"]) == \
        timedelta(days=GRACE_DAYS), "boundary derivation sanity: now_iso must sit" \
        " exactly GRACE_DAYS past the record's own persisted expires"

    service.backend.gc_expired_proposals(config.proposal_keep_days, boundary_iso)

    after = _raw_record(service, pid)
    assert after["status"] == STATUS_PENDING, (
        f"grace-boundary EQUALITY marked the record: now == expires + G must "
        f"satisfy NEITHER side of strict `now > expires + G` — persisted status "
        f"{after['status']!r}, want exactly \"pending\". If T035 implements ≥ (or "
        f"any non-strict variant) this gate is the designed detector; today it "
        f"is green because HEAD's GC skips pendings entirely.")
    assert after["expires"] == rec["expires"] and \
        _parse_ts(after["created"]) < _parse_ts(after["expires"]), (
            f"boundary-equality record must be untouched byte-wise in its "
            f"timestamp fields; got {after!r}")


# ===========================================================================
# t3b — strictly PAST the grace boundary via direct backend call: marks.
# DESIGNED RED pre-hardening → T035. Complement to t1 (real-time entry point):
# this leg pins the formula at stored-field precision — now_iso = expires + G
# + documented margin, everything derived from the record's own expires.
# ===========================================================================

def test_time_strictly_past_grace_boundary_marked_direct_gc_call(backend):
    """now strictly greater than ``expires + G`` ⇒ mark ⟺ fires (binding
    formula; P-D). Margin rationale in module docstring: 1 day past the boundary
    keeps the seed unambiguously on the far side under both plausible arithmetic
    readings while the equality case (t3a) carries strictness — this pair pins
    BOTH sides of the binding relation exactly where the contract puts them.

    The retention knob passed is the shipped default value (0), so a GREEN here
    also re-proves C-0 at direct-call precision: "the early return gates
    retention-based pruning only; the FR-009 expired-marking duty (§2/§6)
    applies regardless of retention knobs" — with keep_days==0 there is no
    pruning to confuse the verdict (data-model §3: marked pendings become
    pruning-eligible "only under positive retention").
    """
    config, service, _kind = backend
    _assert_default_retention_config(config)

    pid = _propose_pending(service, "boundary-past",
                           "t033 grace-boundary strictly-past seed")
    rec = _raw_record(service, pid)
    past_iso = iso(_parse_ts(rec["expires"])
                   + timedelta(days=GRACE_DAYS + PAST_MARGIN_DAYS))

    service.backend.gc_expired_proposals(config.proposal_keep_days, past_iso)

    after = service.backend.get_proposal(pid)
    assert after is not None, "marked record vanished — marking must not prune"
    assert after["status"] == STATUS_EXPIRED, (
        f"FAIL: now strictly past `expires + G` was NOT marked by the direct GC "
        f"call — persisted status {after['status']!r}, want exactly \"expired\". "
        f"{T035_ATTRIBUTION}. Knob passed = shipped default 0; per lifecycle §5, "
        f"\"{C0_QUALIFIER}\".")
    assert after["expires"] == rec["expires"], \
        f"marking must not mutate `expires`; got {after['expires']!r}"


# ===========================================================================
# t4 — lazy apply-time PROPOSAL_EXPIRED refusal UNCHANGED (lifecycle §2 row 3).
# GREEN-first by design: regression net for T035's blast radius. Seed sits past
# expiry but WITHIN grace on purpose — one seed exercising both clauses: the GC
# marking duty must NOT fire there (t2/t3a pin that side), while the pre-existing
# lazy refusal MUST still fire regardless of the grace window — per lifecycle §2
# row 3, "FR-009 governs GC marking + pruning eligibility, not this pre-existing refusal". No GC call
# anywhere in this test — pure lazy-path isolation.
# ===========================================================================

def test_lazy_apply_proposal_expired_refusal_unchanged(backend):
    """Existing `PROPOSAL_EXPIRED` path stays exactly as shipped (lifecycle §2
    row 3: the lazy expiry refusal "stays exactly as shipped"; §6 bullet: "an
    expired-on-read record still refuses apply with `PROPOSAL_EXPIRED` exactly
    as today"). Grace-window semantics per research R9: the window "affects only
    GC marking and downstream pruning eligibility" — it does NOT soften the
    apply-time refusal, which fires from ``expires`` alone.

    The shipped lazy channel PERSISTS the flip before raising (service.py:
    set_proposal_status → raise) — that store WRITE is part of what "unchanged"
    pins (A9 ledger item 4 writer (a), distinct from T035's new GC writer (b));
    it is asserted through the raw read API, never a computed view.
    """
    config, service, _kind = backend
    _assert_default_retention_config(config)

    pid = _propose_pending(service, "lazy-refusal",
                           "t033 lazy PROPOSAL_EXPIRED unchanged seed")
    # Past expiry (1 day back) but well inside grace (G=7d): GC must leave this
    # record alone; apply must still refuse it. expires via the shipped channel
    # only — no _gc_best_effort invocation in this test, by design.
    past = utcnow() - timedelta(
        days=LAZY_PAST_EXPIRY_DAYS)
    service.backend.set_proposal_status(pid, STATUS_PENDING, expires=iso(past))

    with pytest.raises(ServiceError) as ei:
        service.apply(pid)
    assert ei.value.code == "PROPOSAL_EXPIRED", (
        f"lazy refusal code drifted: got {ei.value.code!r}, want verbatim "
        f"\"PROPOSAL_EXPIRED\" (lifecycle §2 row 3 — stays exactly as shipped)")

    rec = _raw_record(service, pid)
    assert rec["status"] == STATUS_EXPIRED, (
        f"the shipped LAZY channel must persist the expired flip before raising "
        f"(A9 ledger item 4 writer (a)); raw persisted status got {rec['status']!r}")
    frozen_after_lazy = _frozen_fields(rec)

    # Second apply: idempotent refusal through the terminal-status branch, zero
    # further state change — "exactly as today" includes stability under repeat.
    with pytest.raises(ServiceError) as ei2:
        service.apply(pid)
    assert ei2.value.code == "PROPOSAL_EXPIRED", \
        f"repeat refusal drifted: got {ei2.value.code!r}"
    assert _frozen_fields(_raw_record(service, pid)) == frozen_after_lazy, \
        "a refused apply must not mutate the record beyond the shipped lazy flip"