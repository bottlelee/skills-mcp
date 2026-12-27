"""T021 (US2) integration tests — retention defaults never prune by default.

Spec: FR-005 / FR-006 (retention defaults flip 30→0 and 14→0), SC-003,
US2 acceptance scenarios s1–s2; SC-001 trigger map F4 replay
("default config + aged records + repeated GC" — boxer-findings.md F4).

Authority for the zero-prune simulation method — contracts/proposal-lifecycle-
contracts.md §5 "Zero-prune default proof" row:

    SC-003: simulated elapsed time beyond former defaults (audit >30d, terminal
    proposals >14d) with GC run many times ⇒ exactly 0 records pruned, all
    historical records retrievable (both backends; time-simulation via
    record-timestamp manipulation in tests, no clock mocking of the store layer)

C-0 citation rule (tasks.md standing rule 3): references to lifecycle §5
default-path behavior carry the FR-009 marking qualification sentence verbatim
— "the early return gates retention-based pruning only; the FR-009
expired-marking duty (§2/§6) applies regardless of retention knobs".

Time simulation is record-timestamp manipulation only (backdated audit ``ts``
and proposal ``created`` values rewritten in the store), never clock mocking
of the store layer; GC calls receive real ``iso(utcnow())`` stamps, matching
the tests/integration/test_crosscutting_gc.py convention. Dual-backend via
conftest ``backend`` (NFR-004): every assertion runs unchanged on local and
sqlite stores.

RED-first disclosure: the two default-config legs assert post-flip behavior
(0/0 ⇒ never prune), so they FAIL against pre-flip defaults (30/14 actually
prune the aged seeds) and turn GREEN when T023 lands the config-only flip in
``src/mcp_skills/config.py`` L109–110. The positive-knob leg is
default-independent (explicit env values, knobs preserved per lifecycle §5
"Defaults" row: "positive values retain existing pruning semantics unchanged")
and is GREEN both before and after the flip — it pins US2-s2 semantics: an
operator's explicit positive retention resumes age-cutoff pruning, with fresh
records surviving (cutoff pruning, not a blanket flush).
"""
from __future__ import annotations

import json
import os
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from mcp_skills.service import SkillsService, iso, utcnow
from mcp_skills.store import make_backend
from mcp_skills.store.local import LocalFSBackend

from tests.helpers import build_skill_content, make_config

# Former (pre-flip) retention defaults, cited only as aging thresholds — the
# default-config legs below never assert these literals themselves.
FORMER_AUDIT_DEFAULT_DAYS = 30        # spec FR-005: audit default was 30
FORMER_PROPOSAL_DEFAULT_DAYS = 14     # spec FR-006: proposal default was 14

AUDIT_AGED_DAYS = FORMER_AUDIT_DEFAULT_DAYS + 15      # 45 > 30, per SC-003
PROPOSAL_AGED_DAYS = FORMER_PROPOSAL_DEFAULT_DAYS + 6  # 20 > 14, per SC-003

GC_ROUNDS = 5                          # "GC run many times" (lifecycle §5)


# --- seed / age / snapshot helpers ------------------------------------------

def _seed_history(service):
    """Seed scope ``global`` with three terminal proposals and their audit rows:

    * ``alpha`` + ``beta`` — proposed then applied (audit op ``apply`` ×2);
    * ``gamma`` — proposed then discarded  (audit op ``discard``, proposal
      status ``discarded``).

    Returns ``{"alpha": pid, "beta": pid, "gamma": pid}``. All records are
    terminal (non-pending) so they fall inside retention-pruning eligibility
    under positive knobs (lifecycle §1: Terminal = all but ``pending``).
    """
    pids = {}
    for slug in ("alpha", "beta"):
        content = build_skill_content(
            slug, f"retention seed {slug}", ["ops"], scope="global")
        p = service.propose(action="create", scope="global", skill_id=slug,
                            content=content, reason="seed")
        assert p["ok"], p
        res = service.apply(p["proposal_id"], session="seed")
        assert res["ok"], res
        pids[slug] = p["proposal_id"]

    g = service.propose(action="create", scope="global", skill_id="gamma",
                        content=build_skill_content(
                            "gamma", "retention seed gamma (to discard)",
                            ["ops"], scope="global"),
                        reason="seed to be discarded")
    assert g["ok"], g
    d = service.discard(g["proposal_id"], reason="retention seed discard")
    assert d["ok"], d
    pids["gamma"] = g["proposal_id"]
    return pids


def _audit_snapshot(service, scope) -> list[dict]:
    """Full audit-record contents for ``scope`` (insertion order), both backends.

    Local parses ``audit.jsonl`` lines; sqlite selects every column in rowid
    order. Used as the retrievability oracle: a surviving record must match
    its pre-GC snapshot exactly, not merely by count.
    """
    backend = service.backend
    if isinstance(backend, LocalFSBackend):
        path = Path(backend.scope_root(scope)) / "audit.jsonl"
        if not path.is_file():
            return []
        return [json.loads(l) for l in path.read_text(encoding="utf-8")
                .splitlines() if l.strip()]
    rows = backend._conn().execute(
        "SELECT ts, op, action, proposal_id, scope, skill_id, new_version, "
        "reason, session, invalidated_json FROM audit WHERE scope=? "
        "ORDER BY rowid", (scope,)).fetchall()
    return [dict(r) for r in rows]


def _age_audit_rows(service, scope, days, only_proposal_ids=None):
    """Backdate audit rows' ``ts`` ``days`` into the past — record-timestamp
    manipulation per lifecycle §5 (no clock mocking).

    With ``only_proposal_ids`` set, exactly the rows whose ``proposal_id`` is
    listed are aged and every other row keeps its fresh timestamp (the mixed
    aged/fresh control for the positive-knob leg); otherwise all rows age.
    """
    stamp = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    backend = service.backend
    if isinstance(backend, LocalFSBackend):
        path = Path(backend.scope_root(scope)) / "audit.jsonl"
        rows = [json.loads(l) for l in path.read_text(encoding="utf-8")
                .splitlines() if l.strip()]
        aged = 0
        for r in rows:
            if only_proposal_ids is None or r.get("proposal_id") in only_proposal_ids:
                r["ts"] = stamp
                aged += 1
        assert aged == (len(rows) if only_proposal_ids is None
                        else len(only_proposal_ids)), \
            f"aged {aged} audit rows, expected target mismatch — seed wiring drift"
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n"
                                for r in rows), encoding="utf-8")
    else:
        conn = backend._conn()
        if only_proposal_ids is None:
            conn.execute("UPDATE audit SET ts = ? WHERE scope = ?", (stamp, scope))
        else:
            for pid in only_proposal_ids:
                cur = conn.execute(
                    "UPDATE audit SET ts = ? WHERE scope = ? AND proposal_id = ?",
                    (stamp, scope, pid))
                assert cur.rowcount == 1, f"audit row for {pid} not found"
        conn.commit()


def _age_proposal_created(service, pid, days):
    """Rewrite a terminal proposal's ``created`` ``days`` into the past so GC
    aging is driven by stored record timestamps (same pattern as
    test_crosscutting_gc.py::_age_proposal)."""
    backend = service.backend
    stamp = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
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


def _assert_default_config(service):
    """SC-003 premise guard: the store under test must run on DEFAULT config.

    If an ambient environment exports either retention knob the fixture-built
    defaults are no longer the shipped ones — fail loudly rather than
    misattribute a default-config verdict to an operator override.
    """
    for var in ("MCP_SKILLS_AUDIT_KEEP_DAYS", "MCP_SKILLS_PROPOSAL_KEEP_DAYS"):
        assert var not in os.environ, (
            f"{var} is set in the environment — this test requires DEFAULT "
            f"configuration (spec SC-003); current value: {os.environ[var]!r}")


# --- SC-003 zero-prune default proof ----------------------------------------

def test_sc003_zero_prune_under_default_config(backend):
    """SC-003 / US2-s1: on a default-configured store, audit records aged past
    the former 30-day default and terminal proposals aged past the former
    14-day default survive GC run many times with exactly zero pruned — every
    historical record stays retrievable for compliance spot-checks.

    RED against pre-flip defaults (30/14 prune the aged seeds); GREEN after
    T023 flips both defaults to 0 (lifecycle §5: "the early return gates
    retention-based pruning only; the FR-009 expired-marking duty (§2/§6)
    applies regardless of retention knobs").
    """
    config, service, _ = backend
    scope = "global"
    _assert_default_config(service)

    pids = _seed_history(service)
    seeded = _audit_snapshot(service, scope)
    assert Counter(r["op"] for r in seeded) == {"apply": 2, "discard": 1}, \
        f"seed harness assumption broken — audit ops: {seeded}"

    # Age beyond BOTH former defaults (lifecycle §5 Zero-prune proof row).
    _age_audit_rows(service, scope, AUDIT_AGED_DAYS)
    for pid in pids.values():
        _age_proposal_created(service, pid, PROPOSAL_AGED_DAYS)

    # Retrievability oracle = the aged historical state GC must leave untouched.
    before = _audit_snapshot(service, scope)

    prop_before = {pid: service.get_proposal(pid) for pid in pids.values()}
    assert all(v is not None for v in prop_before.values()), \
        "seeded terminal proposals must be retrievable before GC"

    # GC run many times under default config — exactly 0 pruned, every round.
    audit_removed = [service.backend.gc_expired_audit(
        config.audit_keep_days, iso(utcnow())) for _ in range(GC_ROUNDS)]
    proposal_removed = [service.backend.gc_expired_proposals(
        config.proposal_keep_days, iso(utcnow())) for _ in range(GC_ROUNDS)]
    assert sum(audit_removed) == 0, \
        f"audit records pruned under default config: {audit_removed}"
    assert sum(proposal_removed) == 0, \
        f"terminal proposals pruned under default config: {proposal_removed}"

    # Every historical record retrievable, byte-content identical (US2-s1
    # spot-check clause): audit rows match the pre-GC snapshot exactly, and
    # each aged terminal proposal still resolves with unchanged contents.
    assert _audit_snapshot(service, scope) == before, \
        "audit history changed across GC rounds under default config"
    for pid in pids.values():
        got = service.get_proposal(pid)
        assert got is not None, f"terminal proposal {pid} vanished after GC"
        assert got == prop_before[pid], f"proposal {pid} contents mutated by GC"


# --- SC-001 trigger map F4 replay -------------------------------------------

def test_sc001_f4_replay_default_config_aged_records_repeated_gc(backend):
    """SC-001 trigger-map F4 (boxer-findings F4: "default config + aged
    records + repeated GC"): the same seeded/aged state driven through the
    service's REAL GC entry point — ``SkillsService._gc_best_effort`` with the
    default-config knob values, run many times — must leave the audit trail and
    every terminal proposal store-identical.

    Division of labor with the SC-003 leg: that test calls the backends' GC
    directly so removal COUNTS are falsifiable (this entry point swallows
    exceptions by design); this replay pins the wiring side — default config
    flows through ``_gc_best_effort`` into both knobs and changes nothing.
    Same RED-until-T023 lifecycle as above.
    """
    _config, service, _ = backend
    scope = "global"
    _assert_default_config(service)

    pids = _seed_history(service)
    _age_audit_rows(service, scope, AUDIT_AGED_DAYS)
    for pid in pids.values():
        _age_proposal_created(service, pid, PROPOSAL_AGED_DAYS)

    audit_before = _audit_snapshot(service, scope)
    proposals_before = service.backend.list_proposals(scope)
    assert len(audit_before) == 3 and len(proposals_before) == 3, \
        "seed harness assumption broken — expected 3 audit rows + 3 proposals"

    for _ in range(GC_ROUNDS):
        service._gc_best_effort()

    assert _audit_snapshot(service, scope) == audit_before, \
        "F4 replay: audit trail mutated by repeated GC under default config"
    assert service.backend.list_proposals(scope) == proposals_before, \
        "F4 replay: proposal records changed across repeated GC under default config"


# --- US2-s2 positive retention values ---------------------------------------

def test_us2_s2_positive_retention_values_resume_pruning(backend, monkeypatch,
                                                          tmp_path_factory):
    """US2-s2 / lifecycle §5 Defaults row: when the operator explicitly sets
    POSITIVE retention knobs (here audit=5d, proposal=7d), pruning resumes with
    the established age-cutoff semantics — records older than the knob are
    pruned on GC; fresh records survive (cutoff, not blanket flush); the knobs
    themselves are preserved and read from the environment.

    Default-independent by construction: green before AND after T023's flip.
    """
    kind = backend[2]  # dual-backend parametrization rides conftest::backend
    config = make_config(
        monkeypatch, tmp_path_factory, kind=kind,
        MCP_SKILLS_AUDIT_KEEP_DAYS="5",
        MCP_SKILLS_PROPOSAL_KEEP_DAYS="7")
    service = SkillsService(config, make_backend(config))
    scope = "global"

    # Knobs preserved: explicit positive env values reach the config verbatim.
    assert config.audit_keep_days == 5
    assert config.proposal_keep_days == 7

    pids = _seed_history(service)
    aged_pids = (pids["alpha"], pids["beta"])
    # Audit rows for alpha/beta age past the positive knob; gamma's discard row
    # stays fresh as the surviving control. Proposals mirror that split exactly.
    _age_audit_rows(service, scope, 40, only_proposal_ids=aged_pids)
    for pid in aged_pids:
        _age_proposal_created(service, pid, 40)

    audit_removed = service.backend.gc_expired_audit(
        config.audit_keep_days, iso(utcnow()))
    proposal_removed = service.backend.gc_expired_proposals(
        config.proposal_keep_days, iso(utcnow()))
    assert audit_removed == 2, f"expected the 2 aged audit rows pruned, got {audit_removed}"
    assert proposal_removed == 2, f"expected the 2 aged terminal proposals pruned, got {proposal_removed}"

    survivors = _audit_snapshot(service, scope)
    assert len(survivors) == 1 and survivors[0]["proposal_id"] == pids["gamma"], \
        f"fresh control audit row must survive positive retention: {survivors}"
    for pid in aged_pids:
        assert service.get_proposal(pid) is None, \
            f"aged terminal proposal {pid} must be pruned under positive knob"
    gamma = service.get_proposal(pids["gamma"])
    assert gamma is not None and gamma["status"] == "discarded", \
        "fresh terminal proposal must survive with status intact (cutoff semantics)"