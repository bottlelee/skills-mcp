"""T037 (US4) — U-1 injected-GC-race fault test (frozen v2.0 C-7).

Member of the SC-006/D-01 guard family per triage r4 routing (recorded here as
the task text demands: "new module; recorded as a member of the SC-006/D-01
guard family per r4 routing"; U-1 acceptance verbatim — "test 入 SC-006/D-01
guard family、container gate 實跑").

Provenance
----------
* tasks.md T037 (the authoritative task definition), verbatim on the scenario
  and the merged UV-R2a acceptance:

      U-1 injected-GC-race fault test (C-7) — `tests/integration/test_gc_race_guard.py`
      ... inject a GC delete/marking pass DURING an in-flight apply batch ⇒
      end-state is byte-identical-or-clean-refusal; **KeyError 炸批不再現** and
      deadlock-free — both must hold (UV-R2a acceptance merged: statement-level
      lock order inside the refactor = implement discretion per triage r5,
      verified through THIS test's outcome). Local-side focus; sqlite leg
      covered by BEGIN IMMEDIATE but asserted for parity. P-E non-normative
      defense-in-depth rides along ...

* tasks.md T037 acceptance, verbatim on the efficacy obligation this module
  instantiates (standing rule #7 set = {T037, T032, T025}):

      injected-race scenario green in-container; a regression reintroducing
      unlocked GC or KeyError-on-vanished-record turns this red. Harness
      efficacy proof required (triage-r6 · boxer-check-tasks r1 F1-①/②):
      assert IN-TEST — via an injection counter — that the injected GC
      delete/marking pass actually fired exactly once mid-pass of the guarded
      window (e.g., inside the `_invalidate_siblings` list→set span) before
      end-state assertions are meaningful; a zero-injection run FAILS, never
      passes. Injection must fire exactly once inside the guarded window via a
      deterministic hook — statement-level lock order remains implement
      discretion per triage-r5 UV-R2a; the *occurrence* of interleaving is not
      discretionary. Record iteration count in implement notes. No
      skip/skipif markers permitted on this module.

* Standing rule 7 (tasks.md Notes), verbatim:

      every test whose evidentiary value depends on real contention occurring
      inside a guarded window must prove contention-occurrence in-test
      (injection counter / barrier-synchronized trials) before its end-state
      assertions count; zero-injection/zero-overlap runs FAIL, never pass; no
      skip/skipif markers. Instantiated at T037/T032/T025 per their acceptance
      text; any future concurrency-proving task inherits this rule.

* contracts/proposal-lifecycle-contracts.md §6 "GC write discipline" bullet
  (triage-r4 FP-P5 pin; markdown emphasis stripped, wording byte-faithful):

      GC write discipline: LocalFSBackend GC expired-marking and pruning of
      proposal records MUST acquire the same `scope_write_lock(scope)` held by
      the D-01 propose critical section and the apply batch boundary;
      deadlock-free because `_gc_best_effort` runs only after those locks are
      released (single call site, service.py L676 verified at HEAD). SQLite
      marking/pruning remains covered by its existing transaction discipline
      (`BEGIN IMMEDIATE`). Rationale: unsynchronized local GC races D-01
      count+insert (stale counts / false rejections — NFR-004 parity
      divergence) and can delete a record between `_invalidate_siblings`'s
      list and set passes ⇒ `KeyError` blows the whole apply batch.

* contracts/proposal-lifecycle-contracts.md §6 Implementation-note bullet,
  verbatim (the P-E defense-in-depth note this module verifies does NOT mask
  the KeyError class — see §"P-E masking analysis" below):

      Implementation note (non-normative, defense-in-depth): sibling-
      invalidation may treat vanished records as no-ops; verification =
      injected-GC-race fault test routed to implement (unverified-area #1).

* triage-log.md r4 Unverified-areas routing row U-1, verbatim:

      Injected-GC-race fault test：apply batch 進行中注入 GC delete → end-state
      byte-identical or clean refusal，KeyError 炸批不得再現；local 側重點、sqlite
      由 BEGIN IMMEDIATE covered。驗收：test 入 SC-006/D-01 guard family、container
      gate 實跑

* spec NFR-004, verbatim (the parity obligation the sqlite leg carries):

      **NFR-004** *(Backend parity)*: Every hardened guarantee MUST be
      observably identical on both the local and sqlite backends; divergences
      introduced or left by this feature are defects.

* C-0 citation rule qualification, verbatim (this module discusses GC marking
  vs retention-knob interaction — the injected actor runs a positive-retention
  pass while the service itself stays on shipped defaults):

      "the early return gates retention-based pruning only; the FR-009
      expired-marking duty (§2/§6) applies regardless of retention knobs"

The KeyError class under test (contract §6 rationale, verbatim above): an
unsynchronized local GC pass can unlink a proposal record between
``_invalidate_siblings``'s list and set passes; the flush-phase lookup then
misses the vanished file and ``LocalFSBackend._set_proposal_status_now`` raises
``KeyError(f"proposal {pid!r} not found")`` — blowing the whole apply batch.
T036 (Patch E / FP-P5) landed the lock discipline this test proves: the local
GC sweep's BOTH phases now run inside ``scope_write_lock(scope)``, the very
flock D-01/apply hold, so an injected GC pass serializes against the in-flight
batch instead of racing it. This module pins that outcome plus deadlock-freedom;
it deliberately does NOT pin statement-level lock order (triage r5 UV-R2a:
"statement-level lock order = implement discretion"; only the *occurrence* of
interleaving — and its serialization against the guarded window — is asserted).

Harness construction (standing rule 7 instantiation / FP-T1 closure)
--------------------------------------------------------------------
Two instance-level observation/injection hooks are installed via monkeypatch
(auto-restored; no src/ behavior altered, no lock bypassed — the GC worker
rides the product's OWN shipped ``gc_expired_proposals`` path and takes its own
real flock / DB write-lock, exactly as production would):

1. ``service._invalidate_siblings`` → a span recorder: stamps monotonic
   [span_enter, span_exit] around the shipped body (pure observation; the list
   → set span of FR-011 is the guarded-window anchor named by the T037
   acceptance example) and holds an ``in_span`` flag.
2. ``backend.set_proposal_status`` → the deterministic injection hook: on the
   FIRST call inside the recorded span whose status is exactly "invalidated"
   (i.e. the first sibling invalidation of the batch — which happens strictly
   AFTER ``list_proposals`` snapshotted the siblings and BEFORE any of their
   writes), it fires the injected GC pass EXACTLY ONCE: an injection counter is
   stamped, a worker thread is spawned, its attempt-to-enter the guarded
   resource is awaited (bounded), and a bounded contention-observation window
   then records whether the sweep COMPLETED inside the window.

The fired-once gate (G1) plus the ordering/contention gates (G2) are hard
assertions: ``fire_count == 1`` with t_fire inside [span_enter, span_exit], the
worker's attempt strictly inside the apply window — a zero-injection run FAILS
here and never passes as a vacuous green ("a zero-injection run FAILS, never
passes"; T032 precedent wording). The serialized-outcome flag is load-bearing:
under the shipped discipline the worker CANNOT complete its sweep while the
apply batch holds the window (local: it blocks on the same ``<root>/.lock``
flock — a second in-process handle, per-fd flock semantics; sqlite: its writes
spin on busy_timeout behind apply's BEGIN IMMEDIATE), so
``sweep_completed_in_window is False`` is structural, not scheduled. If a
future change reintroduces unlocked GC the sweep completes inside the bounded
window and this gate turns RED — mechanism-agnostic detection (UV-R2a: any
statement-level ordering that achieves serialization passes; concurrent
in-window execution fails).

Why the end state is asserted POST-JOIN (determinism note): under the shipped
discipline the worker is released only when apply's lock block exits, and its
legitimate retention work on the aged sibling can then land at any point around
the test's subsequent reads — a wall-clock "point-1" read of the sibling record
would race the worker itself. The batch-surface evidence therefore rides in
immutable artifacts instead: the apply RESULT dict (``invalidated`` list), the
op=apply AUDIT ROW (flushed inside the same window, carrying the real
post-invalidation list — §4 Audit-coupling), and pre/post snapshot DIFF
arithmetic (exactly one vanished record ⇔ exactly the sweep's reported prune
count; every other committed surface field-identical). This still enforces the
acceptance disjunct in full: the batch landed CLEAN (byte/field-level identity
of everything the injected pass is not duty-allowed to touch) — the "or
clean-refusal" branch is unreachable here by construction because a disciplined
injection cannot refuse a healthy apply; what must never exist is the third
state, the blown/corrupted batch, and every gate below fails loudly if it does.

P-E masking analysis (why this harness still detects an unlocked-GC regression
even if sibling-invalidation later adopts the §6 Implementation-note's optional
"vanished records as no-ops" refinement): detection is NOT exception-driven.
Channel 1 = the serialized-outcome flag (unlocked ⇒ sweep completes in-window
⇒ G2 red regardless of any raise); channel 2 = end-state arithmetic (a vanished
sibling with a DIFFERENT audit/result invalidated-list, or a sibling churned
outside the expected duty surface, fails the diff gates with or without an
exception). The KeyError channel (the current code's flush-phase raise) is a
third, redundant detector on today's src — removing it cannot blind this module.

Iteration design (acceptance: "Record iteration count in implement notes"):
ONE deterministic scenario per backend instance (1 apply × 1 injection; the
event handshake ENFORCES ordering instead of hunting for overlap statistically
— contrast T025's bounded contention-hunting loop). Stability is demonstrated
by repeated container runs recorded in the tasks.md implement record, not by
in-test retries. No skip/skipif markers exist anywhere in this module (the only
occurrences of those tokens are quotations of the prohibition itself); no
environment-conditional exits.

Seed arithmetic (both phases of the injected pass are arithmetically live):
the sibling ``s2`` is aged past the binding marking boundary — persisted
``expires`` sits ``PAST_MARGIN_DAYS`` before ``now − G`` so
``now > expires + G`` holds with day-scale margin — and its ``created`` (kept at
``expires − TTL`` per the T033 invariant) is thereby ~8–9 days old, far past
the injected pass's ``INJECTED_KEEP_DAYS=1`` cutoff, so the same sweep both WOULD
mark-and-delete it if still pending (sandbox/unlocked choreography) and DOES
delete it post-release under the discipline (phase-2 fall-through on the
batch-invalidated record). The service itself stays on SHIPPED DEFAULT retention
knobs (0/0) — premise-guarded below — so the built-in post-apply GC contributes
zero churn and the injected actor is the only source of duty-surface change:
attribution hygiene. Per lifecycle §5/C-0 the default knobs gate PRUNING only;
the marking duty would run regardless, but on this fixture there is nothing left
to mark once the batch has invalidated ``s2`` (and the fresh control/orphan
records are within validity — "never reclaim early", §2 row 2), so the
disciplined end state stays deterministic. The positive-retention value passed
to the injected actor is the operator-deviation scenario lifecycle §2 row 4 /
§5 describe (positive ``MCP_SKILLS_PROPOSAL_KEEP_DAYS`` = explicit opt-in); it
is supplied as an explicit argument to the shipped GC entry point, never via
environment mutation of the store under test.
"""
from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from mcp_skills.service import iso, utcnow
from mcp_skills.store.local import LocalFSBackend
from tests.helpers import build_skill_content, valid_skill_body

SCOPE = "global"

# lifecycle §2 notation: grace window G = 7 days; binding formula (§2 row 1):
# mark a `pending` proposal `expired` ⟺ `now > expires + G`. P-D frozen ruling:
# the arithmetic is BINDING (not re-litigated here). Strict inequality.
GRACE_DAYS = 7

# Documented margin so the marking boundary sits day-scale in the past at GC
# time (T033 precedent — robust to either reading of "now").
PAST_MARGIN_DAYS = 1

# The injected actor's retention argument: a positive value = the operator-
# deviation scenario lifecycle §2 row 4 / §5 describe (explicit opt-in), passed
# DIRECTLY to the shipped gc_expired_proposals entry point. The service under
# test stays on shipped defaults (0/0) — premise-guarded in-test — so the
# built-in post-apply GC is churn-free and every end-state change below is
# attributable to the injected pass alone. C-0 reminder, verbatim: "the early
# return gates retention-based pruning only; the FR-009 expired-marking duty
# (§2/§6) applies regardless of retention knobs".
INJECTED_KEEP_DAYS = 1

# Bounded waits — all generous, all with loud failure attribution (T025/T032
# tripwire precedent). ATTEMPT_WAIT_S: thread-start headroom before the worker
# records its attempt-to-enter. CONTENTION_OBSERVATION_S: the bounded window
# inside which a sweep COMPLETION would prove unlocked in-window execution
# (under the shipped discipline completion is structurally impossible here —
# see module docstring). JOIN_TIMEOUT_S mirrors T025's deadlock tripwire value;
# sqlite busy_timeout=30s is the worst-case spin the join must outlast.
ATTEMPT_WAIT_S = 10.0
CONTENTION_OBSERVATION_S = 0.4
JOIN_TIMEOUT_S = 60

C0_QUALIFIER = ("the early return gates retention-based pruning only; the "
                "FR-009 expired-marking duty (§2/§6) applies regardless of "
                "retention knobs")


# --- seeding helpers (house pattern: everything through the service API) ----

def _seed(service, scope: str, slug: str):
    """Create + apply a skill so later proposals have a live stored base
    (T026 house idiom)."""
    content = build_skill_content(slug, f"description of {slug}", [],
                                  valid_skill_body(), scope=scope)
    p = service.propose(action="create", scope=scope, skill_id=slug,
                        content=content, reason=f"seed {slug}")
    assert isinstance(p, dict) and p.get("ok") is True, f"seed propose failed: {p!r}"
    res = service.apply(p["proposal_id"], session="t037-seed")
    assert isinstance(res, dict) and res.get("ok") is True, f"seed apply failed: {res!r}"


def _propose_update_pending(service, scope: str, slug: str, desc: str) -> str:
    """Propose an update and return the pid WITHOUT applying (T026 idiom)."""
    content = build_skill_content(slug, desc, [], valid_skill_body(), scope=scope)
    p = service.propose(action="update", scope=scope, skill_id=slug,
                        content=content, reason=f"t037 {desc}")
    assert isinstance(p, dict) and p.get("ok") is True, f"propose failed: {p!r}"
    return p["proposal_id"]


def _parse_ts(stamp: str) -> datetime:
    """Parse a stored ISO-8601 UTC stamp (same convention as the GC code paths)."""
    return datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def _rewrite_created(service, pid: str, stamp: str) -> None:
    """Rewrite a proposal record's ``created`` — T021/T033-pattern
    record-timestamp surgery (the only channel for this field; sqlite's
    set_proposal_status whitelist covers status/applied_at/target_scope/expires
    but NOT created)."""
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


def _age_pending_expires(service, config, pid: str, target_expires: datetime) -> str:
    """Backdate a pending's ``expires`` through the SHIPPED status API and age
    ``created`` consistently, preserving the record invariant
    ``expires == created + TTL`` (T033 idiom — both §2 row-1 formulations hold).

    Status stays exactly "pending" throughout; this constructs AGE, never
    marking. Returns the persisted ``expires`` string.
    """
    expires_iso = iso(target_expires)
    service.backend.set_proposal_status(pid, "pending", expires=expires_iso)
    created_stamp = iso(target_expires - timedelta(hours=config.proposal_ttl_hours))
    _rewrite_created(service, pid, created_stamp)
    return expires_iso


def _assert_default_retention_premise(config):
    """Attribution-hygiene premise guard: the SERVICE under test must run on
    shipped default retention knobs (0/0), so its built-in post-apply GC
    (``_gc_best_effort``, invoked at apply's tail with ``config.*_keep_days``)
    contributes zero proposal churn and every end-state delta asserted below is
    attributable to the injected actor alone. The injected pass supplies its own
    positive retention argument explicitly — that asymmetry is deliberate and
    documented (module docstring §"Seed arithmetic"); it is NOT an env override
    of the store under test."""
    for var in ("MCP_SKILLS_AUDIT_KEEP_DAYS", "MCP_SKILLS_PROPOSAL_KEEP_DAYS"):
        assert var not in os.environ, (
            f"{var} is set in the environment — this scenario requires the "
            f"service side to run on DEFAULT retention knobs so the built-in "
            f"post-apply GC stays churn-free; current value: {os.environ[var]!r}")
    assert config.proposal_keep_days == 0 and config.audit_keep_days == 0, (
        f"premise drift: service-side retention knobs must read shipped "
        f"default 0/0 for end-state attribution; got proposal="
        f"{config.proposal_keep_days} audit={config.audit_keep_days}. C-0 "
        f'qualification carried verbatim where knob-vs-marking interaction is '
        f'discussed: "{C0_QUALIFIER}"')


# --- stored-state snapshot layers (T026 two-layer idiom, scoped) ------------

def _snapshot(service, kind: str) -> dict:
    """Full committed-proposal-storage snapshot for the diff-arithmetic gates.

    ``records`` = per-pid field dicts (local: parsed proposal JSON; sqlite: full
    ``proposals`` row); ``raw_local_bytes`` = literal file bytes (local only —
    sqlite rows are compared field-wise, the storage-native form of its byte
    identity).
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


def _audit_rows(service, kind: str) -> list[dict]:
    """Audit store as a normalized list of record dicts on both backends
    (sqlite stores the invalidated list JSON-encoded in ``invalidated_json``;
    local stores whole JSONL records — normalized to one shape here)."""
    out: list[dict] = []
    if kind == "local":
        b = service.backend
        for root in (b.home, b.project):
            if root is None:
                continue
            path = Path(root) / "audit.jsonl"
            if not path.is_file():
                continue
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line:
                    try:
                        out.append(json.loads(line))
                    except ValueError:
                        continue  # T-6 torn-line tolerance mirrors the store read paths
    else:
        conn = service.backend._conn()
        for r in conn.execute("SELECT * FROM audit ORDER BY rowid").fetchall():
            d = dict(r)
            d["invalidated"] = json.loads(d.pop("invalidated_json") or "[]")
            out.append(d)
    return out


# --- the race harness ---------------------------------------------------------

class _RaceHarness:
    """Shared observation state for the injection hooks and the GC worker.

    Single writer per field by construction (main thread stamps span/fire/flag;
    the worker stamps attempt/done/removed/error); CPython attribute reads are
    used directly at gate time — every gate runs strictly after the relevant
    happens-before point (hook return / join)."""

    def __init__(self):
        self.armed = False
        self.fired = False
        self.fire_count = 0
        self.in_span = False
        self.span_enter: float | None = None
        self.span_exit: float | None = None
        self.t_fire: float | None = None
        self.t_attempt: float | None = None
        self.t_done: float | None = None
        self.sweep_completed_in_window: bool | None = None
        self.removed: int | None = None
        self.worker_error: str | None = None
        self.thread: threading.Thread | None = None
        self.attempted = threading.Event()
        self.done = threading.Event()

    def summary(self) -> str:
        def ms(t0, t1):
            return "n/a" if t0 is None or t1 is None else f"{(t1 - t0) * 1e3:.1f}ms"
        return (f"fired={self.fire_count} span=[{self.span_enter!r},{self.span_exit!r}] "
                f"fire@{self.t_fire!r} attempt@{self.t_attempt!r} done@{self.t_done!r} "
                f"sweep_completed_in_window={self.sweep_completed_in_window} "
                f"removed={self.removed} worker_error={self.worker_error!r} "
                f"in-window-stall≈{ms(self.t_fire, self.span_exit)}")


# ===========================================================================
# The scenario — ONE deterministic injected-race run per backend instance.
# ===========================================================================

def test_injected_gc_race_during_apply_batch_is_contained(backend, monkeypatch):
    """The T037 / U-1 / C-7 acceptance surface, verbatim: inject a GC
    delete/marking pass DURING an in-flight apply batch ⇒ end-state is
    byte-identical-or-clean-refusal; **KeyError 炸批不再現** and deadlock-free —
    both must hold. Local-side focus; the sqlite leg runs the IDENTICAL harness
    and asserts parity under its BEGIN IMMEDIATE serialization (NFR-004).

    Gate order is load-bearing: G0 fixture arithmetic → run → G1 injection
    counter (rule 7) → G2 contention occurrence / serialized outcome → G3 clean
    result → G5 deadlock tripwire (join BEFORE end-state reads — see module
    docstring determinism note) → G4/G6 unified post-settle end state.
    """
    config, service, kind = backend

    # --- G0: fixture construction + arithmetic gates ------------------------
    _assert_default_retention_premise(config)
    slug = "gc-race-skill"
    control_slug = "gc-race-control-skill"
    _seed(service, SCOPE, slug)
    _seed(service, SCOPE, control_slug)

    u1_pid = _propose_update_pending(service, SCOPE, slug, "race target")
    s2_pid = _propose_update_pending(service, SCOPE, slug, "aged sibling")
    c1_pid = _propose_update_pending(  # non-target control: must stay untouched
        service, SCOPE, control_slug, "control pending")

    # Age the sibling past the binding marking boundary with a day-scale margin.
    target_expires = utcnow() - timedelta(days=GRACE_DAYS + PAST_MARGIN_DAYS)
    s2_expires_iso = _age_pending_expires(service, config, s2_pid, target_expires)

    s2_pre = service.backend.get_proposal(s2_pid)
    assert s2_pre is not None and s2_pre["status"] == "pending", (
        f"fixture gate: sibling seed must be live-pending pre-apply; got {s2_pre!r}")
    assert s2_pre["expires"] == s2_expires_iso, (
        f"seed fixture drift: expires not persisted as seeded ({s2_pre!r})")
    boundary = _parse_ts(s2_pre["expires"]) + timedelta(days=GRACE_DAYS)
    now_gate = utcnow()
    assert (now_gate - boundary).total_seconds() >= PAST_MARGIN_DAYS * 86400 / 2, (
        f"fixture-arithmetic gate: the sibling's mark boundary "
        f"{boundary.isoformat()} must sit ≥ half a margin day in the past at "
        f"injection time; got now={now_gate.isoformat()} — without this the "
        f'injected pass would be vacuous and a green run meaningless')
    # Prune-arithmetic companion: created ≈ (G + margin + TTL) days old ⇒ far
    # past INJECTED_KEEP_DAYS at both backends' phase-2 predicates.
    s2_created_age_days = (now_gate - _parse_ts(s2_pre["created"])).days
    assert s2_created_age_days > INJECTED_KEEP_DAYS, (
        f"fixture-arithmetic gate: sibling created-age {s2_created_age_days}d "
        f"must exceed the injected pass's keep_days={INJECTED_KEEP_DAYS} or the "
        f"delete class never engages")

    pre = _snapshot(service, kind)
    c1_pre_record = pre["records"][c1_pid]
    h = _RaceHarness()

    # --- hook 1: span recorder around the shipped _invalidate_siblings -------
    orig_invalidate = service._invalidate_siblings

    def span_recorder(pid, scope, skill_id):
        h.span_enter = time.monotonic()
        h.in_span = True
        try:
            return orig_invalidate(pid, scope, skill_id)
        finally:
            h.in_span = False
            h.span_exit = time.monotonic()

    monkeypatch.setattr(service, "_invalidate_siblings", span_recorder)

    # --- the injected GC actor: the product's OWN shipped entry point --------
    def gc_worker():
        try:
            h.t_attempt = time.monotonic()
            h.attempted.set()
            removed = service.backend.gc_expired_proposals(
                INJECTED_KEEP_DAYS, iso(utcnow()))
            h.removed = removed
        except BaseException as exc:  # surface loudly through the gates below
            h.worker_error = f"{type(exc).__name__}: {exc}"
        finally:
            h.t_done = time.monotonic()
            h.done.set()

    # --- hook 2: deterministic injection point -------------------------------
    # Fires EXACTLY ONCE, at the first sibling-invalidation status call inside
    # the recorded list→set span — i.e. strictly after `list_proposals`
    # snapshotted the siblings and before any of their writes land (the exact
    # window the §6 rationale names). The bounded waits below are observation-
    # only: no lock is taken, held, or bypassed by the harness; the worker rides
    # the real shipped GC path against the real flock / DB write-lock.
    orig_set_status = service.backend.set_proposal_status

    def hooked_set_proposal_status(proposal_id, status, **extra):
        if h.armed and not h.fired and h.in_span and status == "invalidated":
            h.fired = True
            h.fire_count += 1
            h.t_fire = time.monotonic()
            t = threading.Thread(target=gc_worker, name="t037-injected-gc",
                                 daemon=True)
            h.thread = t
            t.start()
            # Bounded wait for the worker's attempt-to-enter (thread-start
            # headroom; a miss fails G2 loudly with rule-7 attribution).
            h.attempted.wait(timeout=ATTEMPT_WAIT_S)
            # Bounded contention-observation window: under the shipped
            # discipline completion here is STRUCTURALLY impossible while this
            # thread still holds the apply window (local: same scope flock;
            # sqlite: BEGIN IMMEDIATE write-lock + busy_timeout), so the flag
            # stays False. An unlocked-GC regression completes in-window ⇒ True
            # ⇒ G2 red — mechanism-agnostic detection per triage-r5 UV-R2a.
            h.done.wait(timeout=CONTENTION_OBSERVATION_S)
            h.sweep_completed_in_window = h.done.is_set()
        return orig_set_status(proposal_id, status, **extra)

    monkeypatch.setattr(service.backend, "set_proposal_status",
                        hooked_set_proposal_status)

    # --- run the racing apply -------------------------------------------------
    h.armed = True
    # If an unlocked GC had unlinked s2 between the list and set passes, today's
    # code raises KeyError from the flush-phase lookup HERE — the exception
    # surfaces as a test failure (the contract §6 "KeyError 炸批" class). Under
    # the shipped discipline apply returns its clean result dict.
    result = service.apply(u1_pid, session="t037-race")
    t_apply_return = time.monotonic()

    # --- G1: injection counter — standing rule 7 gate ------------------------
    assert h.fire_count == 1, (
        f"G1 INJECTION COUNTER FAILED ({kind}): fired={h.fire_count}, want "
        f"EXACTLY ONE injected GC pass mid-pass of the guarded window. T037 "
        f'acceptance, verbatim: "assert IN-TEST — via an injection counter — '
        f'that the injected GC delete/marking pass actually fired exactly once '
        f'mid-pass of the guarded window (e.g., inside the `_invalidate_siblings` '
        f'list→set span) before end-state assertions are meaningful; a '
        f'zero-injection run FAILS, never passes." Standing rule 7: "zero-'
        f'injection/zero-overlap runs FAIL, never pass". If this fires with '
        f"count=0 the hook predicate never met inside the window (sibling sweep "
        f"degraded or span structure changed) — investigate; do NOT relax. "
        f"[{h.summary()}]")

    # --- G2: contention occurrence / serialized outcome ----------------------
    assert h.span_enter is not None and h.t_fire is not None \
        and h.span_exit is not None, (
        f"G2 span instrumentation incomplete ({kind}): [{h.summary()}]")
    assert h.span_enter <= h.t_fire <= h.span_exit, (
        f"G2 CONTENTION-PROOF FAILED ({kind}): injection did not fire inside "
        f"the `_invalidate_siblings` list→set span — [{h.summary()}]. T037 "
        f"acceptance: the pass must fire 'mid-pass of the guarded window'; a "
        f"run whose interleaving never occurred proves nothing (standing rule 7).")
    assert h.t_attempt is not None, (
        f"G2 CONTENTION-PROOF FAILED ({kind}): the injected GC worker never "
        f'recorded its attempt-to-enter within {ATTEMPT_WAIT_S}s — zero-'
        f'interleaving runs FAIL, never pass (standing rule 7). '
        f'[worker_error={h.worker_error!r}] [{h.summary()}]')
    assert h.t_attempt >= h.t_fire and h.t_attempt < t_apply_return, (
        f"G2 CONTENTION-PROOF FAILED ({kind}): worker attempt "
        f"{h.t_attempt!r} must sit between the in-span fire {h.t_fire!r} and "
        f"apply's return {t_apply_return!r} — the actor genuinely went for the "
        f"guarded resource while the batch was in flight. [{h.summary()}]")
    assert h.worker_error is None, (
        f"G2 injected GC pass raised ({kind}): {h.worker_error} — the shipped "
        f"sweep must survive contention; a crash here would surface as an "
        f"unattributed end-state anomaly otherwise. [{h.summary()}]")
    assert h.sweep_completed_in_window is False, (
        f"G2 SERIALIZED-OUTCOME FAILED ({kind}): the injected GC sweep "
        f"COMPLETED inside the guarded apply window — GC ran concurrently with "
        f"the in-flight batch instead of serialized against it. This is exactly "
        f"the regression class contract §6 pins (T036/Patch E: unsynchronized "
        f'local GC "...can delete a record between `_invalidate_siblings`\'s '
        f'list and set passes ⇒ `KeyError` blows the whole apply batch"). '
        f"UV-R2a keeps statement-level lock order free, but the *occurrence* "
        f"and serialization of interleaving are NOT discretionary (T037 "
        f"acceptance verbatim) — do NOT relax this gate; investigate the GC "
        f"write discipline. [{h.summary()}]")

    # --- G3: clean-batch result (the disjunct's achieved branch) -------------
    assert isinstance(result, dict) and result.get("ok") is True, (
        f"G3 apply must return its clean result under a disciplined injection; "
        f"got {result!r} — a refusal here would be the 'clean-refusal' branch "
        f"(unreachable by construction for a healthy batch); anything else means "
        f"the injected pass corrupted the outcome. [{h.summary()}]")
    assert result.get("invalidated") == [s2_pid], (
        f"G3 batch surface: result['invalidated'] must carry the real sibling "
        f"list computed post-success inside the window (§4 Audit-coupling); got "
        f"{result.get('invalidated')!r}, want [{s2_pid!r}]. A missing entry means "
        f"the sweep disturbed the list→set span; investigate, do not relax. "
        f"[{h.summary()}]")
    assert result.get("version") == 2, (
        f"G3 version chain: seeded v1 + applied update ⇒ v2; got {result.get('version')!r}")

    # --- G5: deadlock tripwire — join BEFORE end-state reads ------------------
    h.thread.join(timeout=JOIN_TIMEOUT_S)
    assert not h.thread.is_alive(), (
        f"G5 DEADLOCK TRIPCASE ({kind}): the injected GC worker is still alive "
        f"{JOIN_TIMEOUT_S}s after apply returned — a thread blocked on a lock "
        f"that was never released. Contract §6's deadlock-free premise: GC runs "
        f"under the SAME scope discipline D-01/apply hold, precisely because "
        f"`_gc_best_effort` invokes it only post-release; an injected actor must "
        f"therefore queue and complete, never wedge. Attribute any hang to the "
        f"lock shape before re-running (T025/T032 tripwire precedent); do NOT "
        f"relax. [{h.summary()}]")

    # --- G4/G6: unified post-settle end state ---------------------------------
    # (a) apply's own batch surface, through raw backend reads + immutable artifacts
    u1_rec = service.backend.get_proposal(u1_pid)
    assert u1_rec is not None and u1_rec["status"] == "applied" \
        and u1_rec.get("applied_at"), (
        f"G4 applied-proposal record must persist applied+applied_at after the "
        f"racing batch; got {u1_rec!r}")
    rows = [r for r in _audit_rows(service, kind)
            if r.get("op") == "apply" and r.get("proposal_id") == u1_pid]
    assert len(rows) == 1, (
        f"G4 exactly one op=apply audit row for the racing batch expected; got "
        f"{len(rows)} — phantom or missing commits are impossible-by-design only "
        f"if this holds. rows={rows!r}")
    arow = rows[0]
    assert (arow.get("action"), arow.get("scope"), arow.get("skill_id"),
            arow.get("new_version")) == ("update", SCOPE, slug, 2), (
        f"G4 audit row content drift: {arow!r}")
    assert arow.get("invalidated") == [s2_pid], (
        f"G4 the hoisted audit append must carry the REAL post-invalidation list "
        f"(§4 Audit-coupling); got {arow.get('invalidated')!r} — this row is also "
        f"the timing-immune proof that the list→set span ran and landed under "
        f"contention. [{h.summary()}]")

    skill = service.backend.get_skill(SCOPE, slug)
    assert skill is not None and skill.version == 2 \
        and "race target" in skill.content, (
        f"G4 applied skill surface must survive the racing batch + GC sweep; got "
        f"{skill!r}")
    hist = service.backend.get_history(SCOPE, slug)
    assert [h_["version"] for h_ in hist] == [1, 2] \
        and hist[-1]["action"] == "update", (
        f"G4 history chain drift: {hist!r}")

    # (b) snapshot diff arithmetic — pre-seed vs post-settle. Exactly TWO deltas
    # are legitimate: u1's batch fields, and s2's retention prune by the injected
    # pass (removed==1 cross-check below). Everything else must be byte-/field-
    # identical — including the non-target control c1 (both layers) and all seed
    # records.
    post = _snapshot(service, kind)
    pids = sorted(set(pre["records"]) | set(post["records"]))
    changed, vanished, appeared = [], [], []
    for pid in pids:
        b_rec, a_rec = pre["records"].get(pid), post["records"].get(pid)
        if b_rec is not None and a_rec is None:
            vanished.append(pid)
        elif b_rec is None:
            appeared.append(pid)
        elif b_rec != a_rec:
            changed.append((pid, _field_changes(b_rec, a_rec)))
    assert vanished == [s2_pid], (
        f"G6 the ONLY record allowed to vanish post-settle is the sibling the "
        f"injected pass legitimately prunes under its positive-retention duty; "
        f"got vanished={vanished} want [{s2_pid}] appeared={appeared} — a "
        f"different/extra disappearance is the GC-eats-the-batch corruption class")
    assert not appeared, f"G6 no record may appear during the scenario; got {appeared}"
    changed_map = dict(changed)
    assert set(changed_map) == {u1_pid}, (
        f"G6 end-state byte-identity: outside s2's legitimate prune, ONLY u1's "
        f"batch fields may differ from the pre-run snapshot; changed="
        f"{[(p, ch) for p, ch in changed]} — every other committed record (the "
        f"non-target control {c1_pid} included) must be field-identical")
    u1_changes = changed_map[u1_pid]
    assert set(u1_changes) == {"status", "applied_at"} \
        and u1_changes["status"] == ("pending", "applied"), (
        f"G6 u1 field-churn beyond the batch transition: {u1_changes}")

    # local-only raw-bytes layer for the untouched surfaces (T026 two-layer
    # idiom): the control's literal stored bytes must be unchanged.
    if kind == "local":
        assert post["raw_local_bytes"].get(c1_pid) \
            == pre["raw_local_bytes"][c1_pid], (
            f"G6 control proposal raw stored bytes diverged under contention — "
            f"non-target invariance is part of the byte-identical disjunct")

    # (c) the injected pass did exactly its arithmetic duty — nothing more
    assert h.removed == 1, (
        f"G6 prune-count arithmetic: the injected sweep reports PRUNED count "
        f"only (T035 return semantics); with keep_days={INJECTED_KEEP_DAYS} and "
        f"this fixture exactly one record (s2) is past both its phases' "
        f"predicates at settle time — got {h.removed!r}. A larger count means the "
        f"sweep touched records outside its duty surface; zero with s2 present "
        f"would contradict (b)'s vanished-set. [{h.summary()}]")
    assert service.backend.get_proposal(s2_pid) is None, (
        f"G6 sibling must be physically gone post-sweep (retention EVENT — 'not "
        f"a stored status', lifecycle §1); it is still listed")

    # Success: the injected race ran mid-pass exactly once, was serialized out
    # of the window, blew no batch (no KeyError surfaced; result clean), left
    # every non-duty surface identical, performed exactly its arithmetic duty,
    # and completed deadlock-free within the tripwire.