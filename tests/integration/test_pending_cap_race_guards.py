"""T032 (US4) integration tests — C-1 racing-propose cap guards.

Authority chain — machine-matchable strings (code/knob/field names, status
literals) are copied BYTE-FAITHFULLY from the cited sources per standing rule
2 / the FP-R2L2 lesson; prose quotes preserve source wording exactly modulo
docstring line-wrap (house convention per test_retention_defaults_gc.py):

* contracts/proposal-lifecycle-contracts.md §3 Atomic-unit rule, verbatim:

      one propose call computes `existing_unresolved(scope) + len(new_records_this_call)` inside the serialization boundary — sqlite: single `BEGIN IMMEDIATE` transaction formed by `scope_write_lock(scope)` + `backend.transaction()` (count and inserts share the transaction; autocommit connections prevent implicit-txn races); local: scope flock held across count+writes. If the sum exceeds the cap ⇒ reject the **whole call** with `PENDING_CAP_REACHED` (error-and-config contract §1.1), storing nothing. Forced-delete companion sets are one unit: any part exceeding ⇒ nothing of delete-proposal + companions is stored (FR-010 fail-before-store; preserves the no-half-created-set invariant).

* contracts/proposal-lifecycle-contracts.md §3 Guard-obligation row
  (frozen #1 acceptance), verbatim — THE clause this module instantiates:

      because HEAD contains no cap logic to test, tasks ship racing-propose guard tests on both backends — with cap N and concurrent propose attempts pushing past N: exactly N accepted, remainder rejected `PENDING_CAP_REACHED`, zero extra records stored; pairs with spec Edge Case L147 serialization-boundary enumeration (which now explicitly lists pending-cap counting).

* contracts/proposal-lifecycle-contracts.md §3 Counting class, verbatim —
  the predicate behind ``UNRESOLVED_STATUSES`` below:

      **Counting class ("unresolved")**: live-pending records **plus** expired-marked-but-not-yet-pruned pendings; applied/discarded/invalidated are resolved and never count (Key Entities L236 verbatim intent).

* spec.md Edge Case "TOCTOU windows everywhere" (L147), verbatim — the
  pairing anchor named by T032's task text:

      - **TOCTOU windows everywhere**: every check introduced or hardened by this feature (delete-dependents, dependency existence, pending-cap counting (FR-010), restore identity/presence/digest) MUST execute inside the per-operation serialization boundary — a check performed outside lock/transaction does not satisfy its requirement (this is precisely how F1/F2 were proven).

* spec.md FR-010 fail-before-store sentence, verbatim (companion-set
  half-group grounding):

      Cap counting comprises the scope's existing unresolved proposals plus the ones the current call would create, and each propose is a fail-before-store atomic unit: this includes a forced delete's companion update set, where if any part of that set would exceed the cap nothing in the set is stored — preserving the no-half-created-proposal-set invariant.

* tasks.md T032 acceptance, verbatim on the obligations this module carries
  (including the harness-efficacy clause):

      exactly-N invariant holds under concurrency on BOTH backends (local via scope flock across count+writes; sqlite via single BEGIN IMMEDIATE — the unresolved-count is computed INSIDE the boundary, never pre-computed outside); rejection stores nothing, including half companion sets. Harness efficacy proof required (triage-r6 · boxer-check-tasks r1 F1-①): barrier-synchronized trials — assert IN-TEST that concurrent propose attempts actually overlapped inside the count/insert window before end-state assertions are meaningful; a zero-overlap or serialized run FAILS, never passes. Record iteration/trial counts in implement notes. No skip/skipif markers permitted on this module.

  The task text's own boundary formula is asserted arithmetically in t3:
  ``existing_unresolved + len(new_set) > cap`` ⇒ reject whole call.

* Standing rule 7 (tasks.md Notes — concurrency-test efficacy), verbatim:

      every test whose evidentiary value depends on real contention occurring inside a guarded window must prove contention-occurrence in-test (injection counter / barrier-synchronized trials) before its end-state assertions count; zero-injection/zero-overlap runs FAIL, never pass; no skip/skipif markers. Instantiated at T037/T032/T025 per their acceptance text; any future concurrency-proving task inherits this rule.

* plan.md UV-a row (D-01), verbatim — the inside-boundary counting clause
  t2 pins and the companion-set unit rule t3/t4 consume:

      HEAD has **no pending cap at all** (FR-010 unimplemented; `propose()` takes no lock/txn — service.py L237–295). ... **Design conclusion: D-01 mandates count+insert inside ONE atomic unit** = `scope_write_lock(scope)` + `backend.transaction()`; the unresolved-count is computed *inside* that boundary, never pre-computed outside. Forced-delete companion set counts as one unit (`existing + len(set) > cap` → reject whole set).

RED-first disclosure (tasks.md Phase 6 header "Tests for User Story 4
(RED-first unless noted)"; T034: "(RED-first via T031/T032.)"): HEAD contains
NO pending-cap logic at all — plan UV-a enumeration quoted above. The racing
assertions therefore FAIL against pre-hardening src on BOTH backends (the
over-cap proposers are simply accepted, and the over-cap forced-delete set is
simply stored whole) and flip GREEN when T034 lands knob registration + the
propose critical section in ``src/mcp_skills/config.py`` / ``service.py``.
Exception, disclosed per leg: **t3-A is GREEN-first by construction** — it
asserts only ALREADY-SHIPPED behavior (the FR-002 forced-delete companion-set
mechanics landed with T017) plus the equality side of t3's boundary formula,
so it pins shipped mechanics and constrains T034's boundary choice against
over-rejection at ``existing_unresolved + len(new_set) == cap`` (the task
text's formula uses strict ``>``). Its value is regression detection for
later changes; every other leg below attributes its red to the unimplemented
T034 behavior explicitly in the gate message. Zero skip/skipif markers, no
environment-conditional exits anywhere in this module.

Harness efficacy construction (standing rule 7 / triage-r6 F1-③): every race
test runs ONE barrier-synchronized wave — all proposers released together on
a ``threading.Barrier`` against the SAME store object, each recording its
[enter, exit] monotonic window around the PUBLIC ``service.propose`` call
before any end-state assertion is evaluated; ``_require_overlap`` computes
the peak number of simultaneously in-flight windows (sweep-line) and FAILS
the test at peak < 2 — a zero-overlap or serialized run never passes as a
vacuous green. Why the window is the public call: HEAD has no cap logic yet,
so no count/insert window exists to instrument directly, and wrapping future
internals would presuppose T034's locking shape; the serialization boundary
T034 lands lives strictly INSIDE the propose call (lifecycle §3), so
overlapping call windows prove the guarded work was genuinely contended for,
under whichever locking shape implement picks. Post-hardening this gate only
gets EASIER to satisfy: lock-blocked waiters keep their windows open across
the serialization boundary, widening measured overlap. The harness itself
acquires no lock, wraps no backend machinery, and touches no store internal
beyond the product's own shipped read APIs — the cap guard counting under
the lock IS the behavior under test (Constitution III concurrency boundary;
observation happens strictly outside it).

Trial counts (design constants; per implement notes): t1 = 1 wave × 9
proposers on a fresh store; t2 = 2 single-threaded pre-seeds + 1 wave × 7
proposers over the seeded boundary state; t3 legs A/B = deterministic single
calls (the whole-set invariant is a property of ONE call's arithmetic —
contention adds no observable surface beyond the racing tests' proofs);
t4 = 1 seeded target group + 1 wave × 5 same-target forced-delete racers.

Scope notes:
* Response-FIXTURE depth is T031 t1 territory (error catalog §1.1 row 1 full
  field-set pin, already enforced there — ``test_pending_cap_enforcement.py``);
  this module pins the C-1 RACING obligation only — dict-return channel +
  ``ok:false`` + the A9 code string verbatim per rejection — and documents
  that boundary here so fixture assertions are not silently duplicated or
  drifted between modules.
* Zero-write discipline (standing rule 4): the deterministic whole-rejection
  leg (t3-B) asserts FULL-STORE byte/logical snapshot identity around the
  rejected call; the racing waves prove fail-before-store at end state —
  exact unresolved id-set equality plus a byte-level marker scan over every
  committed record surface on both backends (a rejected proposer's unique
  marker must appear NOWHERE stored, parsed records or raw files/rows).
* C-0 citation rule NOT engaged: this module cites lifecycle §3 counting /
  atomic-unit semantics only — it never invokes GC and discusses no §5
  default-path/early-return behavior.
* Dual-backend: every test rides conftest ``backend`` for its ``kind`` and
  builds its own knob-pinned config via the ``tests.helpers.make_config``
  house pattern (T031 precedent) — observable behavior must be identical on
  local and sqlite (NFR-004); divergence = defect. The unresolved class is
  lifecycle §3: live-pending ∪ expired-marked-unpruned (this module only
  produces ``pending`` records; the class predicate still consults both).
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from pathlib import Path

from mcp_skills.service import SkillsService
from mcp_skills.store import make_backend

from tests.helpers import build_skill_content, make_config, valid_skill_body

# --- machine-matchable constants (A9 names — standing rule 2: verbatim) -----

KNOB = "MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE"   # error catalog §3.1 row 1
CODE = "PENDING_CAP_REACHED"                          # error catalog §1.1 row 1
CAP = 3                                               # quickstart §4 gated scenario
SCOPE = "global"          # scope under test for every cap/counting claim

# lifecycle §3 counting class: live-pending ∪ expired-marked-unpruned.
UNRESOLVED_STATUSES = frozenset({"pending", "expired"})

# FR-002 marker/field names asserted verbatim on companion-set records (A9).
FORCED_FIELD = "forced"
COMPANION_FIELD = "companion_proposal_ids"

# Wave-harness timing bounds: a hung wave must FAIL loudly, never hang the
# container gate; an unsatisfied barrier is itself a fixture violation and
# surfaces as a worker error at the no-worker-errors gate below.
BARRIER_TIMEOUT = 60.0
WAVE_JOIN_TIMEOUT = 120.0

# Racing-create payload size (bytes): each proposer's body carries real work
# (validation + merge-candidate scan + canonicalization + committed write) so
# barrier-released windows genuinely interleave, while a whole wave stays far
# below one second. The contention gate FAILS the test if overlap nonetheless
# fails to materialize — nothing here is tuned to make an assertion pass by
# construction (standing rule 7 / FP-T1 discipline).
RACE_BODY = 24_000

# Seed bodies stay small (they are fixtures, not payload subjects); markers
# ride inside them so derived records (delete-record diff text, companion
# update contents) carry the byte-level leak surface on both backends.
SEED_BODY = 1_500

_PAD_LINE = "承載測試填充段落，用於撐起尺寸量級；本行無業務語義。\n"


def _body_with(target_bytes: int, marker: str) -> str:
    """Deterministic filler body reaching ``target_bytes`` (utf-8) carrying a
    unique in-body ``marker`` line — the byte-level fail-before-store token."""
    parts = [valid_skill_body(), marker]
    total = len("\n".join(parts).encode("utf-8"))
    while total < target_bytes:
        parts.append(_PAD_LINE.rstrip("\n"))
        total += len(_PAD_LINE.encode("utf-8"))
    return "\n".join(parts) + "\n"


def _content_for(slug: str, body: str) -> str:
    return build_skill_content(slug, f"T032 race seed {slug}", ["ops"],
                               scope=SCOPE, body=body)


# --- fixture construction (house pattern: T031/_make_capped precedent) -------

def _make_capped(backend_fixture, monkeypatch, tmp_path_factory):
    """``(config, service, kind)`` with the quickstart §4 gated env override.

    Dual-backend parametrization rides conftest::backend (``kind``); each call
    yields an INDEPENDENT fresh store (make_config mktemps its own workdir),
    so every test below races against a clean slate it fully owns.
    """
    kind = backend_fixture[2]
    config = make_config(
        monkeypatch, tmp_path_factory, kind=kind, **{KNOB: str(CAP)})
    service = SkillsService(config, make_backend(config))
    return config, service, kind


# --- store-state readers (SHIPPED read APIs only — both backends identical) --

def _all_records(service):
    """Every committed proposal record in the scope under test.

    Read through the product's own ``backend.list_proposals(scope)`` channel —
    full record dicts with extras rehydrated identically on both backends
    (local: parsed proposal-record JSON files; sqlite: ``proposals`` rows with
    their ``extra_json`` merged back). Torn/unparsable local records are
    skipped by the shipped reader's T-6 rule; the raw-text scans below close
    that hole for stray-artifact detection.
    """
    return service.backend.list_proposals(SCOPE)


def _unresolved(records):
    """The lifecycle §3 counting class: live-pending ∪ expired-marked-unpruned."""
    return [r for r in records if r.get("status") in UNRESOLVED_STATUSES]


def _record_blob(record: dict) -> str:
    """Full-record JSON blob — every string field (content, diff, reason,
    extras incl. ``companion_proposal_ids``) is scan surface for markers."""
    return json.dumps(record, ensure_ascii=False, default=str, sort_keys=True)


def _scope_roots(service):
    """Enabled scope roots of the local backend (empty tuple on sqlite)."""
    backend = service.backend
    if not hasattr(backend, "home"):     # sqlite leg has no file tree
        return ()
    return tuple(Path(r) for r in (getattr(backend, "home", None),
                                   getattr(backend, "project", None))
                 if r is not None)


def _committed_scans(service):
    """(all_ids, unresolved_records, raw_surface_text) for end-state proofs.

    ``raw_surface_text`` covers bytes OUTSIDE the parsed-record view: local leg
    = every file under each enabled scope's proposals dir (catches torn/partial
    records the shipped reader skips AND ``.tmp-*`` atomic-rename residue —
    residue is a hard failure: the T030 caliber excludes temp intermediates
    from committed state); sqlite leg = full-table row dump blob across ALL
    columns and rows (column-level coverage, cross-scope).
    """
    records = _all_records(service)
    ids = {r["id"] for r in records}
    roots = _scope_roots(service)
    if not roots:
        conn = service.backend._conn()   # house precedent: T031/_snapshot reader
        rows_blob = json.dumps(
            [tuple(r) for r in conn.execute("SELECT * FROM proposals")],
            ensure_ascii=False, default=str)
        return ids, _unresolved(records), rows_blob
    chunks, strays = [], []
    for root in roots:
        pdir = root / "proposals"
        if not pdir.is_dir():
            continue
        for path in sorted(pdir.iterdir()):
            if path.name.startswith(".tmp-"):
                strays.append(str(path))
            elif path.suffix == ".json":
                chunks.append(path.read_text(encoding="utf-8"))
    assert not strays, (
        "temp/atomic-rename intermediates must not linger after the wave — "
        f"the committed-state bound targets stored records only (found "
        f"{strays}; T030 caliber: temp-file intermediates are NOT counted)")
    return ids, _unresolved(records), "\n".join(chunks)


def _assert_markers_absent(service, markers, label):
    """Byte-level fail-before-store: a rejected call's unique marker must not
    appear on ANY committed record surface (parsed records AND raw files/rows)."""
    for record in _all_records(service):
        blob = _record_blob(record)
        for marker in markers:
            assert marker not in blob, (
                f"{label}: rejected-call marker {marker!r} found on COMMITTED "
                f"record {record.get('id')!r} (skill_id="
                f"{record.get('skill_id')!r}, status={record.get('status')!r}) "
                f"— fail-before-store violated: nothing of a rejected call may "
                f"be stored (lifecycle §3 atomic-unit rule)")
    _ids, _unres, raw = _committed_scans(service)
    for marker in markers:
        assert marker not in raw, (
            f"{label}: rejected-call marker {marker!r} found on a committed "
            f"raw store surface — fail-before-store violated")


# --- zero-write snapshots (standing rule 4; self-contained T031 pattern) -----

def _snapshot(service):
    """Full-store byte/logical snapshot for refusal-path identity assertions."""
    roots = _scope_roots(service)
    if not roots:
        conn = service.backend._conn()
        tables = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        dump = {t: [tuple(r) for r in conn.execute(f"SELECT * FROM {t}")]
                for t in tables}
        return {"sqlite-rows": json.dumps(dump, sort_keys=True, ensure_ascii=False,
                                          default=str)}
    snap = {}
    for root in roots:
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if path.is_file():
                snap[str(path.relative_to(root))] = hashlib.sha256(
                    path.read_bytes()).hexdigest()
    return {"local-files": snap}


def _assert_snapshot_equal(before, after, label):
    assert before == after, (
        f"{label}: a whole-set-rejected propose must write NOTHING anywhere "
        f"(standing rule 4 zero-write discipline; lifecycle §3 atomic-unit "
        f"rule 'storing nothing' / FR-010 no-half-created-proposal-set "
        f"invariant). Snapshot diverged — before: {len(before)} surface(s), "
        f"after: {len(after)} surface(s)")


# --- the race harness (barrier-synchronized; public API only) ---------------

def _race_wave(service, jobs):
    """Run ``jobs`` as ONE barrier-synchronized concurrent propose wave.

    Every job is a kwargs dict for ``service.propose(...)`` — proposers ride
    the PUBLIC API against the SAME store/service object (the task text: "the
    race harness runs concurrent proposers against the same temp store"); the
    harness itself acquires no lock and touches no backend internals (it only
    observes wall-clock windows around the call). Each worker records its
    [enter, exit] monotonic window so contention-occurrence is provable in-test
    before end-state assertions are evaluated (standing rule 7; T032
    acceptance: "a zero-overlap or serialized run FAILS, never passes").
    Worker exceptions are captured, never propagated silently — a raised call
    is itself a fixture violation and fails at the gate below.
    """
    n = len(jobs)
    barrier = threading.Barrier(n)
    slots = [{"enter": None, "exit": None, "resp": None, "exc": None}
             for _ in range(n)]

    def worker(i):
        slot = slots[i]
        try:
            barrier.wait(timeout=BARRIER_TIMEOUT)
            slot["enter"] = time.monotonic()
            try:
                slot["resp"] = service.propose(**jobs[i])
            finally:
                slot["exit"] = time.monotonic()
        except BaseException as exc:   # noqa: BLE001 — surfaced at the gate
            if slot["enter"] is not None and slot["exit"] is None:
                slot["exit"] = time.monotonic()
            slot["exc"] = f"{type(exc).__name__}: {exc}"

    threads = [threading.Thread(target=worker, args=(i,),
                                name=f"t032-race-{i}", daemon=True)
               for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=WAVE_JOIN_TIMEOUT)
    hung = [t.name for t in threads if t.is_alive()]
    assert not hung, (
        f"race wave DEADLOCKED/HUNG — proposers still alive after "
        f"{WAVE_JOIN_TIMEOUT:.0f}s join timeout: {hung}. A cap-guarded propose "
        f"must always terminate; a hang here attributes to the locking shape "
        f"T034 lands (deadlock-free obligation), surfaced as this failure.")
    return slots


def _assert_no_worker_errors(slots, label):
    """Gate 1: every proposer reached the dict-return channel.

    Capacity rejections RETURN dicts per the error-catalog preamble precedent
    (the same channel T031's fixture asserts); an escaping exception is a
    fixture violation — converted into an explicit failure here instead of
    leaking as a raw traceback (T031 house pattern).
    """
    for i, slot in enumerate(slots):
        assert slot["exc"] is None, (
            f"{label}: proposer #{i} did not reach the dict-return channel — "
            f"propose raised {slot['exc']}. Capacity rejections return dicts "
            f"(error catalog §preamble precedent); this failure attributes to "
            f"the propose path itself.")


def _peak_concurrency(slots):
    """Sweep-line peak number of simultaneously in-flight proposer windows."""
    events = []
    for slot in slots:
        if slot["enter"] is None or slot["exit"] is None:
            continue
        events.append((slot["enter"], 1))
        events.append((slot["exit"], -1))
    # exit-before-enter at exact ties ⇒ conservative (never inflates) peak
    events.sort(key=lambda e: (e[0], e[1]))
    cur = peak = 0
    for _, delta in events:
        cur += delta
        peak = max(peak, cur)
    return peak


def _wave_stats(slots):
    """Compact contention summary for gate messages / implement notes."""
    latencies = sorted(s["exit"] - s["enter"] for s in slots
                       if s["enter"] is not None and s["exit"] is not None)
    lat_ms = [x * 1e3 for x in latencies]
    return (f"peak_simultaneous_windows={_peak_concurrency(slots)} over "
            f"{len(slots)} proposers; per-call latency ms min/med/max = "
            + ("/".join(f"{v:.1f}" for v in
                        (lat_ms[0], lat_ms[len(lat_ms) // 2], lat_ms[-1]))
               if lat_ms else "n/a"))


def _require_overlap(slots, label):
    """Gate 2 — the contention-occurrence proof itself (standing rule 7 /
    T032 acceptance, verbatim obligation): concurrent propose attempts must
    have ACTUALLY overlapped before any end-state assertion is meaningful; a
    zero-overlap or serialized run FAILS here and never passes as a vacuous
    green.

    Window = [enter, exit] around the public ``service.propose`` call — the
    count/insert critical section T034 lands lives strictly INSIDE this window
    (lifecycle §3), so overlapping windows prove overlap of the guarded work
    regardless of which locking shape implement picks. Post-hardening this
    gate only gets EASIER to satisfy: lock-blocked waiters keep their windows
    open across the serialization boundary, widening measured overlap.
    """
    stats = _wave_stats(slots)
    peak = _peak_concurrency(slots)
    assert peak >= 2, (
        f"{label}: CONTENTION PROOF FAILED — {stats}. T032 acceptance: "
        f"'a zero-overlap or serialized run FAILS, never passes' (standing "
        f"rule 7 / triage-r6 F1-③): this wave produced zero real overlap of "
        f"propose windows, so its end-state assertions would be vacuous. "
        f"The harness is barrier-synchronized by construction — investigate "
        f"scheduling before re-running; do NOT relax the gate.")


def _require_cap_rejection(resp, label):
    """Gate: a rejected-over-cap proposer must return the pinned capacity-
    family dict (dict-return precedent per error-catalog preamble). Pre-
    hardening src has NO cap logic at all (plan UV-a), so acceptance here
    attributes this red to the unimplemented T034 behavior — spelled out."""
    if not (isinstance(resp, dict) and resp.get("ok") is False
            and resp.get("error") == CODE):
        raise AssertionError(
            f"{label}: over-cap proposer must be rejected with {CODE!r} "
            f"per the lifecycle §3 Guard-obligation clause ('remainder "
            f"rejected PENDING_CAP_REACHED') — pre-hardening src has NO cap "
            f"logic at all (plan UV-a: 'HEAD has no pending cap at all'), so "
            f"this red attributes to the unimplemented T034 behavior; got "
            f"{_brief(resp)}")


def _split_accepted_rejected(slots):
    accepted, rejected = [], []
    for i, slot in enumerate(slots):
        resp = slot["resp"]
        if isinstance(resp, dict) and resp.get("ok") is True:
            accepted.append((i, resp))
        else:
            rejected.append((i, resp))
    return accepted, rejected


def _brief(resp):
    """Compact summary of a propose response for failure messages (full
    payloads carry multi-KB diffs — gate logs stay readable)."""
    if isinstance(resp, dict):
        return {"keys": sorted(resp), "ok": resp.get("ok"),
                "error": resp.get("error")}
    return repr(resp)[:200]


# --- seeded-stored-skill helper (house pattern: propose(create) then apply) --

def _seed_stored_skill(service, slug: str, marker: str,
                       depends_on: list[str] | None = None):
    """Store a real skill so racing/forced-delete flows see stored state.

    The applied seed proposal becomes ``applied`` (resolved — never counted
    toward the cap per lifecycle §3); the skill's body carries ``marker`` so
    the marker flows into any record DERIVED from it (delete-record diff text;
    companion update contents) on both backends — the byte-level leak surface.
    """
    content = build_skill_content(
        slug, f"description of {slug}", ["ops"], scope=SCOPE,
        body=_body_with(SEED_BODY, marker),
        **({"depends_on": list(depends_on)} if depends_on else {}))
    p = service.propose(action="create", scope=SCOPE, skill_id=slug,
                        content=content, reason=f"T032 seed {slug}")
    assert isinstance(p, dict) and p.get("ok") is True, \
        f"seed {slug!r} must be accepted; got {_brief(p)}"
    r = service.apply(p["proposal_id"], session="t032-seed")
    assert isinstance(r, dict) and r.get("ok") is True, \
        f"apply of seed {slug!r} failed: {_brief(r)}"


# ===========================================================================
# t1 — C-1 core race (Guard-obligation clause verbatim): cap N, concurrent
# proposes pushing past N ⇒ exactly N accepted, remainder rejected
# PENDING_CAP_REACHED, zero extra records stored. Fresh store; contention
# proof FIRST; fail-before-store proven at byte level for every rejected
# proposer's marker. (RED-first → T034: pre-hardening all 9 simply succeed.)
# ===========================================================================

T1_PROPOSERS = 9    # cap(3) + six pushing past it — the clause "pushing past N"


def test_racing_creates_past_cap_exactly_n_accepted_rest_rejected(
        backend, monkeypatch, tmp_path_factory):
    _config, service, kind = _make_capped(backend, monkeypatch, tmp_path_factory)

    markers = [f"T032-RACE-MARK-T1-{i:02d}-QX7" for i in range(T1_PROPOSERS)]
    jobs = [{"action": "create", "scope": SCOPE,
             "skill_id": f"t032-race-t1-{i}",
             "content": _content_for(
                 f"t032-race-t1-{i}", _body_with(RACE_BODY, markers[i])),
             "reason": f"T032 racing wave t1 proposer {i}"}
            for i in range(T1_PROPOSERS)]

    slots = _race_wave(service, jobs)
    _assert_no_worker_errors(slots, "t1 racing wave")
    _require_overlap(slots, "t1 racing wave")   # contention gate BEFORE end state

    accepted, rejected = _split_accepted_rejected(slots)

    # Guard clause verbatim: "exactly N accepted" — the count gate carries the
    # red attribution pre-hardening (all proposers simply succeed today).
    assert len(accepted) == CAP, (
        f"t1: exactly cap={CAP} accepts required under concurrency "
        f"(lifecycle §3 Guard-obligation clause verbatim); got {len(accepted)}"
        f" — pre-hardening HEAD has no pending-cap logic at all (plan UV-a), "
        f"so this red attributes to the unimplemented T034 behavior; "
        f"accepted proposers: {[i for i, _ in accepted]}; {_wave_stats(slots)}")

    # ... and "remainder rejected PENDING_CAP_REACHED" for every non-accept.
    assert len(rejected) == T1_PROPOSERS - CAP, (
        f"t1: the remaining {T1_PROPOSERS - CAP} over-cap proposers must all "
        f"be rejected; got rejections={len(rejected)}")
    for i, resp in rejected:
        _require_cap_rejection(resp, f"t1 proposer #{i}")

    # "zero extra records stored": committed unresolved set == EXACTLY the
    # accepted proposal ids — no extra record, none missing.
    ids, unresolved_records, _raw = _committed_scans(service)
    assert len(unresolved_records) == CAP and len(ids) == CAP, (
        f"t1: store must hold exactly cap={CAP} committed records "
        f"(zero extra); got total={len(ids)} unresolved="
        f"{len(unresolved_records)}")
    accepted_ids = {resp["proposal_id"] for _, resp in accepted}
    stored_unresolved_ids = {r["id"] for r in unresolved_records}
    assert stored_unresolved_ids == accepted_ids, (
        f"t1: committed ids must be EXACTLY the accepted proposers' ids; "
        f"extra={sorted(stored_unresolved_ids - accepted_ids)} "
        f"missing={sorted(accepted_ids - stored_unresolved_ids)}")

    # fail-before-store at byte level: no rejected proposer's marker anywhere
    # (parsed records AND raw committed surfaces). Runs AFTER the count gate so
    # a pre-hardening red attributes to the missing cap logic, not to markers.
    _assert_markers_absent(service, [markers[i] for i, _ in rejected],
                           "t1 rejected-proposer markers")


# ===========================================================================
# t2 — the same exactly-N race over a PRE-SEEDED boundary state (existing
# unresolved = 2 of cap 3): the wave may accept exactly ONE more. Pins the
# lifecycle §3 atomic-unit arithmetic ``existing_unresolved(scope) +
# len(new_records_this_call)`` and plan UV-a's "the unresolved-count is
# computed *inside* that boundary, never pre-computed outside": a fresh-store-
# only counting implementation cannot produce this arithmetic. Contention gate
# FIRST, as t1. (RED-first → T034.)
# ===========================================================================

T2_SEEDED = 2          # live-pending seeds committed single-threaded first
T2_PROPOSERS = 7       # wave pushing past the ONE remaining slot


def test_racing_wave_over_preseeded_boundary_accepts_exactly_remaining_slot(
        backend, monkeypatch, tmp_path_factory):
    _config, service, kind = _make_capped(backend, monkeypatch, tmp_path_factory)

    seeded_ids = set()
    for slug in ("t032-seed-a", "t032-seed-b"):
        resp = service.propose(
            action="create", scope=SCOPE, skill_id=slug,
            content=_content_for(slug, _body_with(SEED_BODY, f"SEED-{slug}")),
            reason=f"T032 preseed {slug}")
        assert isinstance(resp, dict) and resp.get("ok") is True, \
            f"pre-seed {slug!r} must be accepted; got {_brief(resp)}"
        seeded_ids.add(resp["proposal_id"])
    # Fixture arithmetic check through the shipped reader (§3 counting class):
    assert len(_unresolved(_all_records(service))) == T2_SEEDED, \
        "pre-seed fixture broken: expected exactly 2 live-pending records"

    markers = [f"T032-RACE-MARK-T2-{i:02d}-BW4" for i in range(T2_PROPOSERS)]
    jobs = [{"action": "create", "scope": SCOPE,
             "skill_id": f"t032-race-t2-{i}",
             "content": _content_for(
                 f"t032-race-t2-{i}", _body_with(RACE_BODY, markers[i])),
             "reason": f"T032 racing wave t2 proposer {i}"}
            for i in range(T2_PROPOSERS)]

    slots = _race_wave(service, jobs)
    _assert_no_worker_errors(slots, "t2 racing wave")
    _require_overlap(slots, "t2 racing wave")   # contention gate BEFORE end state

    accepted, rejected = _split_accepted_rejected(slots)

    remaining_slot = CAP - T2_SEEDED   # == 1: the boundary this test pins
    assert len(accepted) == remaining_slot, (
        f"t2: with {T2_SEEDED} unresolved already committed inside the "
        f"boundary, the wave of {T2_PROPOSERS} must accept exactly "
        f"{remaining_slot} more (existing_unresolved + this-call inserts, "
        f"computed INSIDE the serialization boundary per plan UV-a / "
        f"lifecycle §3 atomic-unit rule); got {len(accepted)} — pre-hardening "
        f"HEAD has no cap logic at all (plan UV-a), so this red attributes to "
        f"the unimplemented T034 behavior; {_wave_stats(slots)}")

    assert len(rejected) == T2_PROPOSERS - remaining_slot, (
        f"t2: exactly {T2_PROPOSERS - remaining_slot} over-cap proposers must "
        f"be rejected; got {len(rejected)}")
    for i, resp in rejected:
        _require_cap_rejection(resp, f"t2 proposer #{i}")

    ids, unresolved_records, _raw = _committed_scans(service)
    expected_ids = seeded_ids | {resp["proposal_id"] for _, resp in accepted}
    assert len(unresolved_records) == CAP and \
        {r["id"] for r in unresolved_records} == expected_ids, (
            f"t2: store must hold exactly the {T2_SEEDED} seeds plus the "
            f"{remaining_slot} wave acceptor; got ids={sorted(ids)}")

    _assert_markers_absent(service, [markers[i] for i, _ in rejected],
                           "t2 rejected-proposer markers")


# ===========================================================================
# t3 — companion-set half-group rule (deterministic; the task text's formula
# ``existing_unresolved + len(new_set) > cap`` asserted at BOTH sides of the
# boundary). Leg A pins the exact-cap equality from below — GREEN-FIRST by
# construction: it asserts only shipped FR-002 forced-set mechanics plus the
# strict-> side of the formula, constraining T034 against over-rejection.
# Leg B pins the exceeds-by-exactly-one rejection — DESIGNED RED → T034.
# ===========================================================================

T3_DEPENDENTS = ("t032-companion-d1", "t032-companion-d2")   # => set size 3


def _seed_delete_target(service, prefix: str):
    """Store target X + two parsed dependents (marker namespace per leg)."""
    x_marker = f"T032-CMP-MARK-{prefix}-X9"
    dep_markers = [f"T032-CMP-MARK-{prefix}-D{k}-4M" for k in (1, 2)]
    _seed_stored_skill(service, "t032-companion-target", x_marker)
    for slug, marker in zip(T3_DEPENDENTS, dep_markers):
        _seed_stored_skill(service, slug, marker,
                           depends_on=["t032-companion-target"])
    return [x_marker] + dep_markers


def test_forced_delete_companion_set_at_exact_cap_boundary_is_accepted_whole(
        backend, monkeypatch, tmp_path_factory):
    """GREEN-first boundary pin (disclosure above): existing_unresolved(0) +
    len(new_set)(3) == cap ⇒ NOT exceeding ⇒ the whole companion set is
    accepted. The task text's formula uses strict ``>``; over-rejection at
    equality would be a defect, and this leg is where T034 lands into it."""
    _config, service, kind = _make_capped(backend, monkeypatch, tmp_path_factory)
    _seed_delete_target(service, "A")
    assert len(_unresolved(_all_records(service))) == 0, (
        "leg A fixture: applied seed proposals are resolved — unresolved must "
        "start at 0")

    resp = service.propose(action="delete", scope=SCOPE,
                           skill_id="t032-companion-target", force=True,
                           reason="T032 leg A within-cap forced delete")
    assert isinstance(resp, dict) and resp.get("ok") is True, (
        f"leg A: existing_unresolved(0) + len(new_set)(3) == cap({CAP}) — "
        f"NOT exceeding the cap, so the whole companion set must be accepted "
        f"(the T032 formula uses strict >; over-rejection at equality is a "
        f"defect); got {_brief(resp)}")

    dependent_updates = resp.get("dependent_updates") or []
    assert len(dependent_updates) == len(T3_DEPENDENTS), (
        f"leg A: forced delete must carry one companion update per dependent; "
        f"got {len(dependent_updates)}")
    records_a = _unresolved(_all_records(service))
    deletes_a = [r for r in records_a if r.get("action") == "delete"]
    ups_a = [r for r in records_a if r.get("action") == "update"]
    assert len(deletes_a) == 1 and len(ups_a) == len(T3_DEPENDENTS), (
        f"leg A: unresolved set must be exactly the whole companion group "
        f"(1 delete + {len(T3_DEPENDENTS)} updates); got deletes="
        f"{len(deletes_a)} updates={len(ups_a)}")
    assert deletes_a[0].get(FORCED_FIELD) is True, (
        "leg A: the stored delete record must carry the forced marker verbatim"
        f" ({FORCED_FIELD!r} — FR-002/A9)")
    linked = sorted(deletes_a[0].get(COMPANION_FIELD) or [])
    assert linked == sorted(u["id"] for u in ups_a), (
        f"leg A: {COMPANION_FIELD!r} linkage must name exactly the stored "
        f"companion updates; got {linked}")


def test_forced_delete_companion_set_exceeding_cap_stores_nothing_of_whole_set(
        backend, monkeypatch, tmp_path_factory):
    """DESIGNED RED → T034: existing_unresolved(1) + len(new_set)(3) == cap+1
    > cap ⇒ reject the WHOLE call with ``PENDING_CAP_REACHED`` and store
    NOTHING of the set — no-half-created-proposal-set invariant at
    full-store byte granularity (snapshot identity around the rejected call)."""
    _config, service, kind = _make_capped(backend, monkeypatch, tmp_path_factory)
    leg_b_markers = _seed_delete_target(service, "B")

    pending_p1 = service.propose(
        action="create", scope=SCOPE, skill_id="t032-companion-pending",
        content=_content_for("t032-companion-pending",
                             _body_with(SEED_BODY, "T032-CMP-MARK-B-P1")),
        reason="T032 leg B pre-existing unresolved member")
    assert isinstance(pending_p1, dict) and pending_p1.get("ok") is True, \
        f"leg B fixture: P1 seed must be accepted; got {_brief(pending_p1)}"

    existing_unresolved = len(_unresolved(_all_records(service)))
    new_set_size = 1 + len(T3_DEPENDENTS)   # delete + companion updates
    assert existing_unresolved == 1, (
        "leg B fixture: exactly one live-pending member before the forced "
        f"delete; got {existing_unresolved}")
    # The boundary arithmetic of the task text, asserted IN-TEST so a future
    # knob change cannot silently mute the scenario: exceeds by exactly one.
    assert existing_unresolved + new_set_size == CAP + 1 > CAP, (
        f"leg B fixture broken: expected existing_unresolved("
        f"{existing_unresolved}) + len(new_set)({new_set_size}) == cap+1 "
        f"> cap; got sum={existing_unresolved + new_set_size}")

    before = _snapshot(service)
    resp_b = service.propose(action="delete", scope=SCOPE,
                             skill_id="t032-companion-target", force=True,
                             reason="T032 leg B over-cap forced delete")
    after = _snapshot(service)

    # Whole-call rejection with the pinned code (dict-return channel); the
    # gate message carries the red attribution pre-hardening (today the whole
    # set is simply stored — companions first, then the delete record).
    _require_cap_rejection(resp_b, "leg B over-cap forced delete")

    # Zero-write containment at FULL-STORE granularity: a whole-set rejection
    # leaves every file/row byte-identical — no half-created proposal set.
    _assert_snapshot_equal(before, after,
                           "leg B whole-set-rejection containment")

    ids_b, unresolved_b, _raw = _committed_scans(service)
    assert {r["id"] for r in unresolved_b} == {pending_p1["proposal_id"]}, (
        f"leg B: the only unresolved record may remain P1; got "
        f"{sorted(ids_b)} — any member of the rejected companion set stored "
        f"is a half-created-proposal-set violation")

    # Byte-level specificity: NONE of the seeded set members' markers (which
    # ride into delete-diff / companion contents when a partial write happens)
    # may appear on any unresolved record surface. The APPLIED seed proposals
    # legitimately carry their own seeding copies of these markers — they are
    # resolved-class and excluded here; the snapshot equality above is what
    # proves nothing ANYWHERE changed.
    for record in unresolved_b:
        blob = _record_blob(record)
        for marker in leg_b_markers:
            assert marker not in blob, (
                f"leg B: rejected companion-set marker {marker!r} found on "
                f"unresolved record {record.get('id')!r} — no-half-created-"
                f"proposal-set invariant violated")


# ===========================================================================
# t4 — the composite-unit race: N racers force-delete the SAME target whose
# delete+companion set size == cap. Correct enforcement lands EXACTLY ONE
# whole set (first racer: 0 + 3 ≤ cap) and rejects every other racer WHOLE
# (subsequent: existing 3 + set 3 > cap ⇒ nothing of their sets stored) —
# the Guard clause's "exactly N accepted / zero extra records" applied to
# composite units, with the no-half-created-set invariant under true
# contention. Contention gate FIRST, as t1/t2. (RED-first → T034: pre-
# hardening all racers commit their full sets — 15 pending records.)
# ===========================================================================

T4_RACERS = 5   # one winner + four whole-rejections; set size == cap ⇒ exact


def test_racing_forced_deletes_land_exactly_one_whole_companion_set(
        backend, monkeypatch, tmp_path_factory):
    _config, service, kind = _make_capped(backend, monkeypatch, tmp_path_factory)
    _seed_delete_target(service, "R")

    # Per-racer reason markers: a losing racer stores NOTHING, so its unique
    # reason string must appear nowhere on any committed surface — the
    # byte-level leak channel for composite sets (delete proposals carry no
    # in-body marker of their own; the reason field is theirs).
    racer_markers = [f"T032-RACE-FD-MARK-T4-{i:02d}-K3" for i in range(T4_RACERS)]
    jobs = [{"action": "delete", "scope": SCOPE,
             "skill_id": "t032-companion-target", "force": True,
             "reason": f"{racer_markers[i]} T032 racing forced-delete racer {i}"}
            for i in range(T4_RACERS)]

    slots = _race_wave(service, jobs)
    _assert_no_worker_errors(slots, "t4 racing wave")
    _require_overlap(slots, "t4 racing wave")   # contention gate BEFORE end state

    accepted, rejected = _split_accepted_rejected(slots)

    # Exactly one whole set may land: every additional accepted racer would
    # stack another cap-sized group on top (zero-extra clause). Pre-hardening
    # all racers commit — this gate carries that attribution.
    assert len(accepted) == 1, (
        f"t4: exactly ONE forced-delete whole-set must be accepted under "
        f"concurrency (set size {1 + len(T3_DEPENDENTS)} == cap({CAP}); every "
        f"other racer sees existing_unresolved ≥ cap and its whole set must "
        f"be rejected — lifecycle §3 'Forced-delete companion sets are one "
        f"unit: any part exceeding ⇒ nothing of delete-proposal + companions "
        f"is stored' / plan UV-a 'existing + len(set) > cap → reject whole "
        f"set'); got {len(accepted)} accepts — pre-hardening HEAD has no "
        f"pending-cap logic at all (plan UV-a), so this red attributes to the "
        f"unimplemented T034 behavior; {_wave_stats(slots)}")

    assert len(rejected) == T4_RACERS - 1, (
        f"t4: the remaining {T4_RACERS - 1} racers must all be rejected; got "
        f"{len(rejected)}")
    for i, resp in rejected:
        _require_cap_rejection(resp, f"t4 racer #{i}")

    winner = accepted[0][1]
    assert len(winner.get("dependent_updates") or []) == len(T3_DEPENDENTS), (
        "t4: the winning racer must still carry its full companion group")

    # End state: unresolved == exactly cap records, decomposing as ONE forced
    # delete + its OWN linked companion updates and nothing else — the
    # no-half-created-proposal-set invariant at aggregate level. Any partial
    # or stacked set fails here (pre-hardening: 15 pending records fail this).
    ids, unresolved_records, _raw = _committed_scans(service)
    assert len(unresolved_records) == CAP, (
        f"t4: exactly cap={CAP} unresolved records may be stored after the "
        f"wave; got {len(unresolved_records)} — every extra record is a "
        f"partial/stacked companion-set violation")

    deletes = [r for r in unresolved_records if r.get("action") == "delete"]
    ups = [r for r in unresolved_records if r.get("action") == "update"]
    assert len(deletes) == 1, (
        f"t4: exactly one delete proposal may remain pending; got "
        f"{len(deletes)}")
    assert deletes[0].get(FORCED_FIELD) is True and \
        deletes[0].get("skill_id") == "t032-companion-target", (
            "t4: the surviving delete must be the forced one on the race "
            f"target; got skill_id={deletes[0].get('skill_id')!r} "
            f"{FORCED_FIELD}={deletes[0].get(FORCED_FIELD)!r}")
    assert len(ups) == len(T3_DEPENDENTS) and \
        {u["skill_id"] for u in ups} == set(T3_DEPENDENTS), (
            f"t4: the surviving companions must cover both dependents exactly; "
            f"got {[u.get('skill_id') for u in ups]}")
    linked = sorted(deletes[0].get(COMPANION_FIELD) or [])
    assert linked == sorted(u["id"] for u in ups), (
        f"t4: {COMPANION_FIELD!r} linkage of the surviving delete must name "
        f"exactly the two surviving companion updates — no half-created set; "
        f"got {linked}")

    # Arithmetic guard on ALL committed ids: cap unresolved + the 3 applied
    # seed proposals — any losing racer's partial/whole set would inflate this.
    assert len(ids) == CAP + 3, (
        "t4 arithmetic guard: committed ids = cap unresolved + 3 applied seed "
        f"proposals; got {len(ids)}")

    # Byte-level fail-before-store for the LOSING racers: their unique reason
    # markers appear NOWHERE stored (parsed records or raw surfaces). The
    # winner's own marker rides on its committed set legitimately, so only the
    # losers' are scanned. Runs AFTER the count gate so a pre-hardening red
    # attributes to the missing cap logic, not to marker noise.
    loser_markers = [racer_markers[i] for i, _ in rejected]
    _assert_markers_absent(service, loser_markers, "t4 losing-racer markers")