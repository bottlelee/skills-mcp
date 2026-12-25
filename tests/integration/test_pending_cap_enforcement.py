"""T031 (US4) integration tests — SC-004 scaled-cap enforcement + footprint.

Authority chain — machine-matchable strings (code/knob/field names, status
literals) are copied BYTE-FAITHFULLY from the cited sources per standing rule
2 / the FP-R2L2 lesson; prose quotes preserve source wording exactly modulo
docstring line-wrap (house convention per test_retention_defaults_gc.py):

* spec FR-010 / SC-004 / A3 / US4-s1 — per-scope unresolved-proposal cap,
  fail-before-store atomic unit, rejection distinguishable from active-skill
  ``CAP_REACHED``; analytical anchor: 500 unresolved × ~100 KB max ≈
  50 MB/scope at defaults (spec A3).
* plan D-01 (UV-a) + D-15 — count+insert inside ONE serialization boundary;
  gated scaled-cap simulation at ``MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE=3``.
* contracts/error-and-config-contracts.md §1.1 row 1 (post-RQ-2 bytes), the
  binding fixture for the rejection response:

      Response shape pinned to field set `{ok:false, error:"PENDING_CAP_REACHED", message, scope, count, cap}` with optional `next` guidance that MUST point only at real levers (discard old proposals; retention knobs per proposal-lifecycle contract §3). The active-skill `CAP_REACHED` precedent dict carries fields — notably `eviction_candidates` and skill-merge suggestions — that are **prohibited** here: active-skill eviction does not reduce the unresolved-proposal count, so mirroring those fields would be wrong-family guidance (Edge 'Cap accounting': operator levers = discard ＋ retention).

  Contract preamble (same file, L3): "propose-side capacity rejection mirrors
  the existing CAP_REACHED dict-return precedent" — the rejection is asserted
  as a returned dict, never as a raised ServiceError.
* contracts/error-and-config-contracts.md §3.1 row 1 — knob
  ``MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE`` (int via ``_get_int(..., lo=0)``,
  default **500**, ``0`` = unlimited only as explicit operator choice).
* contracts/proposal-lifecycle-contracts.md §3 — counting class ("unresolved":
  live-pending ∪ expired-marked-unpruned) and "Cap accounting under defaults":

      expired-but-unpruned pendings keep consuming quota until pruned or discarded — self-inflicted blast radius accepted (Edge L150); operator levers = discard + retention knobs.

* data-model.md §4 counting-class table, rows consumed by these tests:

      | `pending` (live-pending) | **yes** |
      | `expired` but not yet pruned/discarded | **yes** (deliberate — self-inflicted blast radius accepted, Edge "Cap accounting") |
      | `applied` / `discarded` / `invalidated` | no (resolved) |

* quickstart.md §4 gated scenario (the env override these tests use):

      # inside a test run (env override), cap = 3:
      MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE=3
      # drive N+1 unapplied proposes → first 3 accepted, 4th PENDING_CAP_REACHED, nothing extra stored;
      # measured store footprint ≤ cap × max proposal size (assertion in test).

* SC-001 trigger map F3 replay target (tasks.md §SC-001 Trigger Map):

      | F3 (L24): never-applied propose loop past cap | T031/T032, dual-backend (scaled cap) |

  quickstart.md §2 F3 row cell: "propose-loop never applying past
  `MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE=3` | 4th propose →
  `PENDING_CAP_REACHED`; store holds exactly cap records (§scaled-cap run
  below)".

Footprint caliber — the T030 pin (tasks.md L214/L217, commit 909539f) governs
EVERY footprint assertion here and is consumed verbatim:

* measured side = total byte size of COMMITTED stored records representing
  unresolved proposals in the scope under test — local backend: proposal-record
  JSON files under the scope root whose recorded ``status`` ∈ unresolved class;
  sqlite backend: ``proposals`` rows with status in the same class.
* "Temp-file/atomic-rename intermediates are explicitly NOT counted" — the
  lock.py atomic-write helper's mkstemp artifacts (``.tmp-*.partial``, never
  matching the committed ``*.json`` glob) are excluded by construction; t2
  additionally probes that none linger at measurement time.
* assertion formula (tasks.md T030 pin, source glyphs ≤/× preserved):

      bytes(stored unresolved proposal records after the rejected N+1th propose) ≤ MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE(=3 in-test) × max_seeded_proposal_payload_bytes,

  where payload bytes = largest content+diff seed used in the run; companion
  count-equality assertion (exactly cap committed records, zero extra).
* T030 authoring note consumed: "the measured side is whole committed record
  bytes while the RHS uses cap × largest single seed — T031 should choose seeds
  of comparable magnitude (comfortably exceeding per-record fixed-field metadata
  overhead) so the bound holds with margin under either reading." Implemented
  as a payload ladder whose LARGEST seed is proposed FIRST (so it commits within
  the cap and stays observable from stored state, making the run's max-payload
  term measurable without duplicating service canonicalization); the rejected
  N+1th seed is strictly smaller — asserted in-test with explicit margin
  arithmetic. The rejected seed's would-be stored payload is measured from an
  UNCAPPED control store running identical seeds, which simultaneously proves
  the fourth seed's content is itself validly acceptable: rejection must be
  cap-caused, not content-caused (SC-002 zero-false-rejection spirit).

T033 interaction scope (tasks.md T031 acceptance #3): "expired-marked-unpruned
pendings keep counting toward the cap (data-model.md §4 row 2) asserted in
interaction with T033". This module owns the CAP-ACCOUNTING half of that
interaction (t4), seeded through SHIPPED store APIs only — the expired status
is applied via ``backend.set_proposal_status(pid, "expired", expires=<backdated>)``,
the exact call channel the lazy apply-time marking already uses (service.py
apply), with a backdated ``expires`` placing the record unambiguously past the
FR-009 boundary (``now > expires + G``, G=7d; ``expires`` is inside sqlite's
set_proposal_status whitelist and merges as an extra locally — both backends).
The MARKING half of the interaction (who marks, when: the GC duty per lifecycle
§2/§6) belongs to T033's module
(``tests/integration/test_expired_proposal_marking.py`` — its acceptance text:
"cap-accounting interaction asserted together with T031") and lands with T035; t4
therefore depends on no unlanded behavior beyond T034 itself.

RED-first disclosure (tasks.md Phase 6 header: "RED-first unless noted"; T034:
"(RED-first via T031/T032.)"): HEAD contains NO pending-cap logic at all —
plan UV-a enumeration, quoted exactly:

    HEAD has **no pending cap at all** (FR-010 unimplemented; `propose()` takes no lock/txn — service.py L237–295)

Every test below therefore FAILS against
pre-hardening src on BOTH backends (the N+1th propose is simply accepted) and
flips GREEN when T034 lands knob registration + enforcement in
``src/mcp_skills/config.py`` / ``service.py``. Failure attribution: each red
names the unimplemented FR-010 behavior it asserts; zero skip/skipif markers,
no environment-conditional exits anywhere in this module.

Dual-backend: every test rides conftest ``backend`` for its ``kind`` and builds
its own knob-pinned config via the ``tests.helpers.make_config`` house pattern
(the positive-knob leg of tests/integration/test_retention_defaults_gc.py;
T024-addendum routing precedent) — observable behavior must be identical on
local and sqlite (NFR-004); divergence = defect.

Scope notes: C-0 citation rule NOT engaged (this module discusses no lifecycle
§5 default-path/early-return semantics — it never invokes GC). Standing rule 7
(concurrency efficacy) N/A — no contention harness here; the racing-propose
exactly-N proof is T032's module. Zero-write discipline (standing rule 4 /
contracts/dependency-validation.md §7): every refusal path asserts full-store
byte/logical-identity snapshots around the rejected propose.
"""
from __future__ import annotations

import hashlib
import json
from datetime import timedelta
from pathlib import Path

from mcp_skills.service import SkillsService, iso, utcnow
from mcp_skills.store import make_backend

from tests.helpers import build_skill_content, make_config, valid_skill_body

# --- machine-matchable constants (A9 names — standing rule 2: verbatim) -----

KNOB = "MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE"   # error catalog §3.1 row 1
CODE = "PENDING_CAP_REACHED"                          # error catalog §1.1 row 1
CAP = 3                                               # quickstart §4 gated scenario

# Field set pinned by contracts/error-and-config-contracts.md §1.1 row 1:
#   {ok:false, error:"PENDING_CAP_REACHED", message, scope, count, cap}
REQUIRED_FIELDS = frozenset({"ok", "error", "message", "scope", "count", "cap"})
OPTIONAL_FIELDS = frozenset({"next"})

# Prohibited wrong-family fields named by the same row (and the key names the
# active-skill CAP_REACHED precedent dict actually carries — service.py propose
# capacity gate + _propose_result): mirroring them here would be wrong-family
# guidance because active-skill eviction/merge does not reduce the
# unresolved-proposal count.
FORBIDDEN_FIELDS = frozenset({"eviction_candidates", "merge_candidates"})

# Wrong-family GUIDANCE tokens (not just fields): any merge/eviction advice in
# a response string would recreate exactly what §1.1 row 1 prohibits — the
# active-skill precedent embeds「優先合併」advice in both its message and next.
WRONG_FAMILY_TOKENS = ("merge", "合併", "合并", "evict", "淘汰")

# Real-lever anchors for optional `next` guidance, per §1.1 row 1 "(discard old
# proposals; retention knobs per proposal-lifecycle contract §3)" and lifecycle
# §3 "operator levers = discard + retention knobs". When `next` is present it
# must point at (at least) one of these families — not merely avoid the
# prohibited ones.
REAL_LEVER_TOKENS = ("discard", "捨棄", "丢弃", "retain", "retention",
                     "keep_days", "保留")

# data-model.md §4 counting class: statuses that count toward the cap.
UNRESOLVED_STATUSES = frozenset({"pending", "expired"})

SCOPE = "global"          # scope under test for every footprint/counting claim
REJECTED_MARKER = "T031-ZERO-WRITE-REJECTED-SEED-MARKER"

# Payload ladder (per the T030 authoring note): body targets in bytes. The
# largest is proposed FIRST so it commits within the cap and stays observable;
# the rejected N+1th seed is strictly smaller by an asserted factor.
BODY_LARGE = 40_000       # committed seed #1 — the run's max-payload seed
BODY_SECOND = 6_000       # committed seed #2
BODY_THIRD = 8_000        # committed seed #3
BODY_REJECTED = 10_000    # the N+1th, rejected — nothing of it may be stored

_PAD_LINE = "承載測試填充段落，用於撐起尺寸量級；本行無業務語義。\n"


def _sized_body(target_bytes: int) -> str:
    """Deterministic filler body reaching ``target_bytes`` (utf-8); required
    sections included so no missing-section warnings muddy the fixture."""
    parts = [valid_skill_body()]
    total = len("\n".join(parts).encode("utf-8"))
    while total < target_bytes:
        parts.append(_PAD_LINE.rstrip("\n"))
        total += len(_PAD_LINE.encode("utf-8"))
    return "\n".join(parts) + "\n"


def _seed_plan():
    """The four unapplied create seeds as ``(slug, body)`` pairs in ladder
    order (largest first). The rejected seed carries a unique in-body marker
    for byte-level fail-before-store scans."""
    return [
        ("cap-large-seed", _sized_body(BODY_LARGE)),
        ("cap-second-seed", _sized_body(BODY_SECOND)),
        ("cap-third-seed", _sized_body(BODY_THIRD)),
        ("cap-fourth-rejected",
         _sized_body(BODY_REJECTED) + f"\n{REJECTED_MARKER}\n"),
    ]


def _content_for(slug: str, body: str) -> str:
    return build_skill_content(slug, f"cap seed {slug}", ["ops"], scope=SCOPE,
                               body=body)


# --- fixture construction ----------------------------------------------------

def _make_capped(backend_fixture, monkeypatch, tmp_path_factory):
    """``(config, service, kind)`` with the quickstart §4 gated env override.

    Dual-backend parametrization rides conftest::backend (``kind``), the same
    house pattern as the T021 positive-knob leg: make_config applies the env
    overrides before load_config(), so the knob value enters config exactly as
    an operator's environment would supply it.
    """
    kind = backend_fixture[2]
    config = make_config(
        monkeypatch, tmp_path_factory, kind=kind, **{KNOB: str(CAP)})
    service = SkillsService(config, make_backend(config))
    return config, service, kind


def _make_uncapped_control(monkeypatch, tmp_path_factory, kind):
    """Control store WITHOUT the cap env override (knob default 500 per
    data-model.md §6 row 1) running identical seeds — payload-measurement
    instrument for the rejected seed plus proof that the fourth seed's content
    is itself validly acceptable."""
    monkeypatch.delenv(KNOB, raising=False)
    config = make_config(monkeypatch, tmp_path_factory, kind=kind)
    service = SkillsService(config, make_backend(config))
    return config, service


def _propose_seeds(service):
    """Propose every seed in ladder order; returns ``[(slug, resp), …]``.

    The contract preamble pins propose-side capacity rejection to the dict-
    return precedent (error catalog L3), so an exception escaping propose here
    is itself a fixture violation — converted into an explicit failure message
    instead of leaking as a raw traceback.
    """
    out = []
    for slug, body in _seed_plan():
        try:
            resp = service.propose(action="create", scope=SCOPE, skill_id=slug,
                                   content=_content_for(slug, body),
                                   reason=f"T031 seed {slug}")
        except Exception as exc:  # ServiceError or otherwise
            raise AssertionError(
                f"propose({slug!r}) must reach the cap gate and return per "
                f"the dict-return precedent (error catalog §preamble), but "
                f"raised {type(exc).__name__}: {exc}") from exc
        out.append((slug, resp))
    return out


# --- store-state introspection (per the T030 pinned caliber) -----------------

def _committed_records(service, kind):
    """All committed proposal records in the scope under test.

    Counting surfaces per the pin — local backend: proposal-record JSON files
    under the scope root (whole-file bytes = measured side; mkstemp temp
    intermediates ``.tmp-*.partial`` can never match the committed ``*.json``
    glob and are excluded by construction, with a lingering-residue probe in
    t2); sqlite backend: ``proposals`` rows for the scope (serialized full-row
    bytes = measured side). Each record dict carries id/status/skill_id/
    record_bytes/payload_bytes where payload_bytes = content+diff bytes.
    """
    records = []
    if kind == "local":
        backend = service.backend
        root = backend.scope_root(SCOPE)          # product's own accessor
        pdir = root / "proposals"
        if pdir.is_dir():
            for path in sorted(pdir.glob("*.json")):
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                except (ValueError, OSError):
                    continue  # torn/corrupt record — not committed (T-6 rule)
                records.append({
                    "id": data.get("id"),
                    "status": data.get("status"),
                    "skill_id": data.get("skill_id"),
                    "record_bytes": len(path.read_bytes()),
                    "payload_bytes": _payload_of(data),
                })
    else:
        conn = service.backend._conn()   # house precedent: test_crosscutting_gc.py
        cols = [d[0] for d in
                conn.execute("SELECT * FROM proposals LIMIT 0").description]
        for row in conn.execute(
                "SELECT * FROM proposals WHERE scope=? ORDER BY id", (SCOPE,)):
            data = dict(zip(cols, tuple(row)))
            records.append({
                "id": data.get("id"),
                "status": data.get("status"),
                "skill_id": data.get("skill_id"),
                "record_bytes": len(json.dumps(data, sort_keys=True,
                                               ensure_ascii=False)
                                    .encode("utf-8")),
                "payload_bytes": _payload_of(data),
            })
    return records


def _payload_of(record: dict) -> int:
    """content+diff payload bytes of one stored record (pin's seed-payload口径)."""
    return (len((record.get("content") or "").encode("utf-8"))
            + len((record.get("diff") or "").encode("utf-8")))


def _unresolved(records):
    return [r for r in records if r["status"] in UNRESOLVED_STATUSES]


# --- zero-write snapshots (standing rule 4) ----------------------------------

def _snapshot(service, kind, config):
    """Full-store byte/logical snapshot for refusal-path identity assertions."""
    if kind == "local":
        snap = {}
        roots = [config.home] + ([config.project] if config.project else [])
        for root in roots:
            root = Path(root)
            if not root.is_dir():
                continue
            for path in sorted(root.rglob("*")):
                if path.is_file():
                    snap[str(path.relative_to(root))] = hashlib.sha256(
                        path.read_bytes()).hexdigest()
        return {"local-files": snap}
    conn = service.backend._conn()
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    dump = {t: [tuple(r) for r in conn.execute(f"SELECT * FROM {t}")]
            for t in tables}
    return {"sqlite-rows": json.dumps(dump, sort_keys=True, ensure_ascii=False,
                                      default=str)}


def _snapshot_brief(snap):
    brief = {}
    for surface, payload in snap.items():
        if isinstance(payload, dict):
            brief[surface] = {
                "entries": len(payload),
                "keys_hash": hashlib.sha256(
                    json.dumps(sorted(payload)).encode()).hexdigest()[:16]}
        else:
            brief[surface] = {
                "len": len(payload),
                "hash": hashlib.sha256(payload.encode()).hexdigest()[:16]}
    return brief


def _assert_snapshot_equal(before, after, label):
    assert before == after, (
        f"{label}: a rejected/capped propose must write NOTHING anywhere "
        f"(standing rule 4 zero-write discipline; contracts §1.1 row 1 "
        f"'nothing stored (fail-before-store)'). Snapshot diverged:\n"
        f"  before: {_snapshot_brief(before)}\n  after: "
        f"{_snapshot_brief(after)}")


# --- response-fixture assertions (error catalog §1.1 row 1) ------------------

def _assert_pinned_rejection_fixture(resp, label):
    """Assert an N+1th rejection against the byte-faithful §1.1 row 1 fixture:

    field set EXACTLY {ok:false, error:"PENDING_CAP_REACHED", message, scope,
    count, cap} + optional ``next``; prohibited wrong-family fields absent; no
    wrong-family guidance tokens in any response string; when ``next`` is
    present it points at real levers only.
    """
    assert isinstance(resp, dict), (
        f"{label}: rejection must be a dict return (dict-return precedent "
        f"named by the contract preamble), got {type(resp).__name__}")
    keys = set(resp)
    missing = REQUIRED_FIELDS - keys
    assert not missing, (
        f"{label}: pinned field set incomplete — missing {sorted(missing)}; "
        f"got keys {sorted(keys)}")
    extra = keys - REQUIRED_FIELDS - OPTIONAL_FIELDS
    assert not extra, (
        f"{label}: response field set must be EXACTLY the pinned set plus "
        f"optional 'next'; unexpected fields {sorted(extra)} — §1.1 row 1 pins "
        f'{{ok:false, error:"{CODE}", message, scope, count, cap}}')
    assert resp["ok"] is False, \
        f"{label}: ok must be false, got {resp['ok']!r}"
    assert resp["error"] == CODE, (
        f"{label}: refusal code must match the machine-matchable string "
        f"verbatim; expected {CODE!r}, got {resp['error']!r}")
    assert isinstance(resp["message"], str) and resp["message"].strip(), \
        f"{label}: message is human guidance — must be a non-empty string"
    assert resp["scope"] == SCOPE, (
        f"{label}: scope context must name the scope under test ({SCOPE!r}), "
        f"got {resp['scope']!r}")
    assert resp["cap"] == CAP, (
        f"{label}: cap context must carry the env override value verbatim "
        f"({KNOB}=3), got {resp['cap']!r}")

    # Prohibited wrong-family FIELDS (§1.1 row 1: `eviction_candidates` and
    # skill-merge suggestions are prohibited — active-skill eviction does not
    # reduce the unresolved-proposal count).
    for field in sorted(FORBIDDEN_FIELDS):
        assert field not in keys, (
            f"{label}: wrong-family field {field!r} is PROHIBITED in "
            f"{CODE} responses (§1.1 row 1) — mirroring the active-skill "
            f"CAP_REACHED precedent dict would be wrong-family guidance")

    # Wrong-family GUIDANCE tokens anywhere in response strings: the active-
    # skill precedent embeds「優先合併」advice in message AND next; mirroring
    # that advice family here is the same violation in string form.
    for key, value in sorted(resp.items()):
        if isinstance(value, str):
            lowered = value.lower()
            for token in WRONG_FAMILY_TOKENS:
                assert token not in lowered, (
                    f"{label}: response field {key!r} carries wrong-family "
                    f"guidance token {token!r} ({value!r}) — §1.1 row 1: "
                    f"operator levers for the pending cap are discard + "
                    f"retention ONLY")

    # Optional `next` must point at real levers when present (its absence is
    # contract-conformant; its presence is constrained).
    if "next" in resp:
        nxt = resp["next"]
        assert isinstance(nxt, str) and nxt.strip(), \
            f"{label}: optional 'next' guidance must be a non-empty string"
        lowered = nxt.lower()
        assert any(token in lowered for token in REAL_LEVER_TOKENS), (
            f"{label}: optional 'next' guidance must point only at real "
            f"levers — (discard old proposals; retention knobs per proposal-"
            f"lifecycle contract §3); no lever anchor found in {nxt!r}")


def _brief(resp):
    """Compact summary of a propose response for failure messages (full
    payloads carry ~100 KB diffs — gate logs stay readable)."""
    if isinstance(resp, dict):
        return {"keys": sorted(resp), "ok": resp.get("ok"),
                "error": resp.get("error")}
    return repr(resp)[:200]


def _require_cap_rejection(resp, slug):
    """Gate helper: the N+1th propose must already be rejected. Pre-hardening
    src has NO cap logic (plan UV-a), so acceptance here attributes this red
    to the unimplemented T034 behavior — with that attribution spelled out."""
    if not (isinstance(resp, dict) and resp.get("ok") is False
            and resp.get("error") == CODE):
        raise AssertionError(
            f"N+1th propose ({slug!r}) must be rejected with {CODE!r} per "
            f"FR-010 / contracts §1.1 row 1 — pre-hardening src has NO cap "
            f"logic at all (plan UV-a records this as the UV-a finding), so "
            f"this red attributes to the unimplemented T034 behavior; got "
            f"{_brief(resp)}")


# ===========================================================================
# t1 — SC-004 core: N+1 unapplied proposes stop exactly at the cap, with the
# pinned response fixture and zero-write containment. (spec FR-010/SC-004;
# plan D-01/D-15; quickstart §2 F3 row + §4 gated block.)
# ===========================================================================

def test_scaled_cap_stops_nth_plus_one_with_pinned_response_fixture(
        backend, monkeypatch, tmp_path_factory):
    config, service, kind = _make_capped(backend, monkeypatch, tmp_path_factory)

    results = _propose_seeds(service)
    accepted_ids = {}
    for slug, resp in results[:CAP]:
        assert isinstance(resp, dict) and resp.get("ok") is True, (
            f"seed {slug!r} within cap must be accepted "
            f"(quickstart §4: 'first 3 accepted'); got {_brief(resp)}")
        accepted_ids[slug] = resp["proposal_id"]

    # The N+1th propose is rejected with the pinned capacity-family error.
    rejected_slug, rejected_resp = results[CAP]
    _require_cap_rejection(rejected_resp, rejected_slug)
    assert rejected_slug == _seed_plan()[CAP][0], \
        "propose order must follow the seed ladder"
    _assert_pinned_rejection_fixture(rejected_resp, "N+1th propose")

    # count context = existing unresolved in scope at rejection per the §4
    # counting class (all three committed seeds are live-pending) — mirroring
    # the active-skill precedent's semantics ("count": current count at
    # rejection), which the contract row names as the mirrored precedent.
    assert rejected_resp["count"] == CAP, (
        f"count context must equal the existing unresolved proposals in "
        f"{SCOPE!r} at rejection time (data-model §4 counting class), got "
        f"{rejected_resp['count']!r}")

    # Zero-write containment across the whole store surface: snapshot around
    # a SECOND probe propose issued while the cap is still full — it must be
    # rejected too and write nothing (the cap holds until quota frees).
    before = _snapshot(service, kind, config)
    try:
        probe = service.propose(
            action="create", scope=SCOPE, skill_id="cap-probe-post-rejection",
            content=_content_for("cap-probe-post-rejection",
                                 valid_skill_body()),
            reason="post-rejection probe")
    except Exception as exc:
        raise AssertionError(
            f"post-rejection probe propose raised {type(exc).__name__}: "
            f"{exc} — capacity rejections return dicts per the precedent, "
            f"they do not raise") from exc
    after = _snapshot(service, kind, config)
    if isinstance(probe, dict) and probe.get("ok") is True:
        raise AssertionError(
            "a propose issued AFTER the cap rejection must still be rejected "
            f"— the cap holds until quota frees; got acceptance "
            f"{_brief(probe)}")
    _assert_snapshot_equal(before, after, "post-rejection probe containment")

    # Companion count-equality (quickstart §2 F3 row: "store holds exactly cap
    # records"): committed proposal records == cap, all live-pending, ids
    # exactly the first three accepted proposals.
    records = _committed_records(service, kind)
    unresolved = _unresolved(records)
    assert len(records) == CAP, (
        f"store must hold exactly cap={CAP} committed proposal records, got "
        f"{len(records)}: {[(r['skill_id'], r['status']) for r in records]}")
    assert len(unresolved) == CAP, \
        "all committed records are live-pending (unresolved class)"
    stored_ids = {r["id"] for r in records}
    extra = stored_ids - set(accepted_ids.values())
    missing = set(accepted_ids.values()) - stored_ids
    assert not extra and not missing, (
        f"committed record ids must be exactly the first cap accepted "
        f"proposal ids; extra={sorted(extra)} missing={sorted(missing)}")


# ===========================================================================
# t2 — D-15 measured-footprint bound + count-equality per the T030 pin.
# ===========================================================================

def test_footprint_bound_and_count_equality_per_t030_caliber(
        backend, monkeypatch, tmp_path_factory):
    config, service, kind = _make_capped(backend, monkeypatch, tmp_path_factory)
    control_config, control_service = _make_uncapped_control(
        monkeypatch, tmp_path_factory, kind)

    # Capped run: first cap accepted, N+1th rejected.
    results = _propose_seeds(service)
    for slug, resp in results[:CAP]:
        assert isinstance(resp, dict) and resp.get("ok") is True, \
            f"seed {slug!r} must be accepted; got {_brief(resp)}"
    rejected_slug, rejected_resp = results[CAP]
    _require_cap_rejection(rejected_resp, rejected_slug)

    # Control run: identical seeds against the uncapped default knob — proves
    # (a) the fourth seed's content is validly acceptable (rejection here is
    # cap-caused, not content-caused), and (b) supplies every seed's would-be
    # stored payload for the formula's max-seed term without duplicating
    # service-internal canonicalization in the test.
    _propose_seeds(control_service)
    control_records = _committed_records(control_service, kind)
    assert len(control_records) == CAP + 1, (
        "control store (no cap env override; knob default 500 per data-model "
        f"§6 row 1) must accept every seed, got {len(control_records)}")
    control_payloads = {r["skill_id"]: r["payload_bytes"]
                        for r in control_records}

    # max_seeded_proposal_payload_bytes = largest content+diff payload among
    # the seeds used in the run (T030 pin operationalization). The run's max
    # is the ladder's first/largest seed — committed and observable; assert
    # that identity so the formula provably consumes the TRUE maximum.
    max_seed_slug = max(control_payloads, key=control_payloads.get)
    assert max_seed_slug == _seed_plan()[0][0], (
        f"the run's largest-payload seed must be the ladder's first/largest "
        f"seed ({_seed_plan()[0][0]!r}), got {max_seed_slug!r}")
    rejected_payload = control_payloads[rejected_slug]
    max_payload = max(control_payloads.values())

    # Ladder margin arithmetic (T030 authoring note — bound holds with margin
    # under either reading): a seed's stored payload is content + full-content
    # diff, i.e. ≈ ≤ ~2.2× its body bytes under any canonicalization; the
    # rejected body is < 1/3 of the large body, so even the rejected seed's
    # would-be payload stays far below the observed max-payload record —
    # RHS = cap × max_payload dominates LHS by construction, not by luck.
    body_large = _seed_plan()[0][1]
    body_rejected = _seed_plan()[CAP][1]
    assert len(body_rejected.encode("utf-8")) * 3 < \
        len(body_large.encode("utf-8")), (
            "ladder margin broken: the rejected seed's body must stay below "
            "1/3 of the large committed seed's body")

    # Measured side per the pin: total bytes of COMMITTED unresolved records
    # in the scope under test AFTER the rejected N+1th propose. Temp-file /
    # atomic-rename intermediates are NOT counted (pin): the local leg reads
    # only committed *.json records — mkstemp artifacts (.tmp-*.partial) can
    # never match that glob — and additionally probes that none linger.
    if kind == "local":
        pdir = service.backend.scope_root(SCOPE) / "proposals"
        strays = [p.name for p in sorted(pdir.iterdir())
                  if p.name.startswith(".tmp-")]
        assert not strays, (
            f"T030 caliber probe: temp/atomic-rename intermediates must not "
            f"linger at measurement time — the bound targets committed stored "
            f"state only (found {strays})")
    records = _committed_records(service, kind)
    unresolved = _unresolved(records)
    lhs_bytes = sum(r["record_bytes"] for r in unresolved)
    rhs_bound = CAP * max_payload

    # Formula assertion with the actual measurements in the failure message.
    assert lhs_bytes <= rhs_bound, (
        f"D-15 footprint bound violated (T030 pinned formula): stored "
        f"unresolved committed bytes {lhs_bytes} > cap({CAP}) × "
        f"max_seeded_proposal_payload_bytes({max_payload}, seed "
        f"{max_seed_slug!r}; rejected-seed would-be payload "
        f"{rejected_payload}) = {rhs_bound}. Per-record measured bytes: "
        f"{[(r['skill_id'], r['record_bytes']) for r in unresolved]}")

    # Companion count-equality: exactly cap committed records, zero extra —
    # and the rejected seed's unique marker appears NOWHERE on any committed
    # record surface (fail-before-store proven at byte level).
    assert len(records) == CAP and len(unresolved) == CAP, (
        f"exactly cap={CAP} committed records required (count-equality per "
        f"T030 pin / quickstart §2 F3 row), got total={len(records)} "
        f"unresolved={len(unresolved)}: "
        f"{[(r['skill_id'], r['status']) for r in records]}")

    def _blob_of(rec):
        return json.dumps(
            {k: v for k, v in rec.items() if not k.startswith("_")},
            ensure_ascii=False, default=str)

    assert all(REJECTED_MARKER not in _blob_of(r) for r in records), \
        "rejected-seed marker leaked into committed record identity fields"
    if kind == "local":
        for path in sorted(pdir.glob("*.json")):
            text = path.read_text(encoding="utf-8")
            assert REJECTED_MARKER not in text, (
                f"rejected-seed payload marker found committed at {path} — "
                f"fail-before-store violated (nothing of the rejected call "
                f"may be stored)")
    else:
        conn = service.backend._conn()
        rows_blob = json.dumps(
            [tuple(r) for r in conn.execute("SELECT * FROM proposals")],
            ensure_ascii=False, default=str)
        assert REJECTED_MARKER not in rows_blob, (
            "rejected-seed payload marker found in committed sqlite proposal "
            "rows — fail-before-store violated")


# ===========================================================================
# t3 — SC-001 trigger map F3 replay: the never-applied propose loop stops
# exactly at the limit; store holds exactly cap records. (quickstart §2 F3
# row + §SC-001 Trigger Map "F3 (L24): never-applied propose loop past cap |
# T031/T032, dual-backend (scaled cap)".)
# ===========================================================================

LOOP_SAFETY = 8   # generous ceiling: acceptance can never exceed CAP anyway


def test_sc001_f3_replay_propose_loop_stops_exactly_at_limit(
        backend, monkeypatch, tmp_path_factory):
    config, service, kind = _make_capped(backend, monkeypatch, tmp_path_factory)

    accepted, rejected = [], []
    for i in range(LOOP_SAFETY):
        slug = f"f3-loop-seed-{i + 1:02d}"
        try:
            resp = service.propose(action="create", scope=SCOPE, skill_id=slug,
                                   content=_content_for(slug, valid_skill_body()),
                                   reason=f"F3 replay loop {i + 1}")
        except Exception as exc:
            raise AssertionError(
                f"loop propose #{i + 1} raised {type(exc).__name__}: {exc} — "
                f"capacity rejections return dicts per the precedent") from exc
        if isinstance(resp, dict) and resp.get("ok") is True:
            accepted.append((slug, resp["proposal_id"]))
        else:
            rejected.append((slug, resp))
            break  # the loop STOPS at the limit — nothing further is proposed

    # First cap attempts accepted; the (CAP+1)-th stopped with the pinned code.
    assert len(accepted) == CAP, (
        f"SC-004/F3: the propose loop must be accepted exactly up to the "
        f"limit ({CAP}), got {len(accepted)}: {[s for s, _ in accepted]}")
    assert len(rejected) == 1, (
        f"exactly one rejection is expected at N+1 before the loop stops; "
        f"got {len(rejected)}")
    stop_slug, stop_resp = rejected[0]
    _require_cap_rejection(stop_resp, stop_slug)
    assert stop_resp["error"] == CODE, \
        "rejection code must match verbatim (A9 binding name)"

    # quickstart §2 F3 row: "store holds exactly cap records" — no terminal,
    # extra, or partial records beyond the cap at any point after the stop.
    records = _committed_records(service, kind)
    assert len(records) == CAP, (
        f"F3 replay: store must hold exactly cap={CAP} records, got "
        f"{len(records)}: {[(r['skill_id'], r['status']) for r in records]}")
    unresolved = _unresolved(records)
    assert len(unresolved) == CAP and \
        all(r["status"] == "pending" for r in records), (
            "every committed record is live-pending; no stray terminal or "
            f"partial states: {[(r['skill_id'], r['status']) for r in records]}")
    assert {r["id"] for r in records} == {pid for _, pid in accepted}, \
        "committed ids are exactly the loop's accepted proposals"


# ===========================================================================
# t4 — data-model §4 row 2 interaction (with T033's marking half): an
# expired-marked-but-not-yet-pruned pending KEEPS COUNTING toward the cap.
# Seeded via shipped store APIs only (the set_proposal_status channel the lazy
# apply-time marking already uses); the GC marking mechanism itself is T033/
# T035 territory and deliberately not asserted here.
# ===========================================================================

def test_expired_marked_unpruned_pendings_keep_counting_toward_cap(
        backend, monkeypatch, tmp_path_factory):
    config, service, kind = _make_capped(backend, monkeypatch, tmp_path_factory)

    # Seed two live-pending proposals …
    results = []
    for slug in ("cap-expiry-counted-a", "cap-expiry-counted-b"):
        resp = service.propose(action="create", scope=SCOPE, skill_id=slug,
                               content=_content_for(slug, valid_skill_body()),
                               reason=f"expiry accounting seed {slug}")
        assert isinstance(resp, dict) and resp.get("ok") is True, \
            f"seed {slug!r} must be accepted; got {_brief(resp)}"
        results.append((slug, resp))

    # … plus a third proposal driven into the expired-marked-unpruned state:
    # backdated expires (unambiguously past now > expires + G with G=7d — 30
    # days back against the 24 h default TTL) and status marked "expired"
    # through the product's own store API, exactly as GC marking will persist
    # it under T035 (sqlite: `expires` is inside the set_proposal_status
    # whitelist; local: merges as a record extra — both backends identically).
    third_slug = "cap-expiry-counted-c"
    third_body = _sized_body(2_000)
    third_resp = service.propose(action="create", scope=SCOPE,
                                 skill_id=third_slug,
                                 content=_content_for(third_slug, third_body),
                                 reason=f"expiry accounting seed {third_slug}")
    assert isinstance(third_resp, dict) and third_resp.get("ok") is True, \
        f"seed {third_slug!r} must be accepted; got {_brief(third_resp)}"
    pid_c = third_resp["proposal_id"]
    backdated = iso(utcnow() - timedelta(days=30))
    service.backend.set_proposal_status(pid_c, "expired", expires=backdated)

    marked = service.backend.get_proposal(pid_c)
    assert marked is not None and marked["status"] == "expired" \
        and marked["expires"] == backdated, (
            f"seed fixture must persist the expired-marked-unpruned state on "
            f"both backends; got {marked!r}")

    # The unresolved class (§4 counting table) now holds THREE records — two
    # live-pending plus one expired-but-not-yet-pruned — so the cap is full:
    # the N+1th propose must be rejected with count == cap, proving the
    # expired member still consumes quota ("keeps counting until pruned or
    # discarded"; lifecycle §3 Cap-accounting row; Edge L150 self-inflicted
    # blast radius accepted).
    before = _snapshot(service, kind, config)
    try:
        fourth = service.propose(
            action="create", scope=SCOPE, skill_id="cap-expiry-fourth",
            content=_content_for("cap-expiry-fourth", valid_skill_body()),
            reason="must be rejected — cap full incl. expired member")
    except Exception as exc:
        raise AssertionError(
            f"fourth propose raised {type(exc).__name__}: {exc} — capacity "
            f"rejections return dicts per the precedent") from exc
    after = _snapshot(service, kind, config)

    _require_cap_rejection(fourth, "cap-expiry-fourth (expired member in class)")
    _assert_pinned_rejection_fixture(fourth, "expiry-accounting rejection")
    assert fourth["count"] == CAP, (
        f"count context must include the expired-marked-unpruned member "
        f"(data-model §4 row 2: expired-but-not-yet-pruned counts), got "
        f"{fourth['count']!r} — if this reads 2, cap accounting is skipping "
        f"expired members")
    _assert_snapshot_equal(before, after, "expiry-accounting rejection containment")

    # End state: exactly three committed records, class membership {pending×2,
    # expired×1}; the rejected fourth leaves no trace anywhere.
    records = _committed_records(service, kind)
    unresolved = _unresolved(records)
    assert len(records) == CAP and len(unresolved) == CAP, (
        f"exactly cap={CAP} committed unresolved records required; got "
        f"{[(r['skill_id'], r['status']) for r in records]}")
    statuses = sorted(r["status"] for r in unresolved)
    assert statuses == ["expired", "pending", "pending"], (
        f"unresolved class must mix live-pending and expired-marked members "
        f"per §4; got {statuses}")