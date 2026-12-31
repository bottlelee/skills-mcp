"""RED concurrency matrix — 004-mcp-workflow-tools T008 (hyperdrive rule 12a).

EXECUTABLE SPEC for the ledger serialization boundary as consumed through
``WorkflowService.record_event`` (``src/mcp_skills/workflow/service.py`` —
T010; the boundary itself is ``src/mcp_skills/workflow/ledger.py`` — T009).
This file is deliberately RED: the top-level import below fails at collection
time with ``ModuleNotFoundError: No module named 'mcp_skills.workflow.service'``
(submodule-level — ``mcp_skills.workflow`` already exists carrying
contract.py/paths.py; ``.service`` lands with T010, ``.ledger`` with T009)
until BOTH implementation tasks land. T009/T010 must green-flip this matrix
WITHOUT editing it.

Import-path disclosure (why ``.service``, not ``.ledger``)
----------------------------------------------------------
The dispatch pins the intended red as "submodule-level ModuleNotFoundError"
and defers the exact module to the import path THIS file pins. This matrix
drives the PUBLIC registration surface — ``WorkflowService.record_event`` —
because that is where the contract pins the observable shapes asserted here:

* tasks.md T010 (L87): the service method owns the "success envelope per
  data-model.md §1.2 (``appended``/``event_id``/``at``/``run_id``/``stage``/
  ``type``/``ledger``/``duplicate``/``warnings``)" and "Green-flips T007/T008"
  — T008's assertions are only greenable with BOTH service.py (envelope
  shaping) and ledger.py (the boundary) in place.
* The same-key-race return shape (``appended: false`` + ``duplicate`` block)
  is pinned at the REGISTRATION-RESPONSE level (ledger-contract.md §5 L51;
  data-model.md §1.2 L36–L51) — not at any LedgerIO-internal level.
* No contract/plan document pins LedgerIO's Python API (constructor/method
  names); plan.md L86 pins only its ROLE ("LedgerIO: flock boundary, line
  read, corrupt scan, temp+rename append"). Pinning an invented LedgerIO
  signature here would exceed the contract this matrix is written from.

Normative sources (assertions encode these, nothing invented)
-------------------------------------------------------------
- ``contracts/ledger-contract.md`` §5 (L45–L54: idempotency keys; hit shapes;
  L49 "Lookup + append share ONE serialization boundary (§7)"), §7 (L73–L85 —
  THE serialization boundary: L75 "one critical section acquired as a
  blocking advisory ``flock`` on ``<feature-dir>/.workflow-events.lock``";
  L82 temp-file + fsync + os.replace atomic append; L85 verbatim:
  "Concurrent same-key registrations resolve to exactly one appended line
  (US1-AS8); concurrent appends serialize (no interleaved/torn lines; ids
  monotonic and unique). flock is per open-file-description ⇒ serializes
  cross-process AND same-process threads."), §9 (L101: the lock file is an
  operational artifact inside the feature directory).
- ``data-model.md`` §1 (L9–L16: line schema — the six envelope keys;
  ``event_id`` ``^e\\d{4}$`` L11, ``run_id`` ``^r\\d{3}$`` L13), §1.2
  (L34–L51: registration response shape; L51 idempotent-hit shape), §6
  (L120: corrupt/well-formed definition — parse-fail / type-check /
  contract-format), §8 (L161: feature directory carries ``events.jsonl`` +
  ``.workflow-events.lock``).
- ``spec.md`` FR-003 (L100: server-owned monotonic event_id, derived from
  the authoritative ledger under serialization), FR-004 (L101: "two
  concurrent registrations of the same key MUST resolve to exactly one
  appended line"), FR-008 (L105: "concurrent appends MUST be serialized so
  readers never observe torn or interleaved lines; ledger file writes MUST
  be atomic"), US1-AS8 (L30), Edge "Concurrent writers" (L88).
- ``plan.md`` D-04 (L152–L153), naming ledger #5 (L132: lock-file path),
  Project Structure (L101: this module — "NEW (US1-AS8 races)"), Testing
  strategy (L240: "thread races (both-lines + same-key-one-line + id
  monotonicity)").
- ``tasks.md`` T008 (L82 — this task), T009 (L86 — the boundary), T010
  (L87 — the service envelope; "Green-flips T007/T008").

Pinned API surface (names/signatures fixed here; T009/T010 conform)
-------------------------------------------------------------------
* ``WorkflowService(workflow_root)`` — construction side-effect-free
  (tasks T010 / D-16 hermeticity pin). One instance is shared by all writers
  in this module: that is the deployment shape (T011 constructs ONE
  WorkflowService in ``build_server()`` serving concurrent tool calls), so
  concurrent use through a single instance is the contract's own pattern.
* ``WorkflowService.record_event(feature, run_id, stage, type, payload)``
  — parameter names per the tool contract (workflow-surface-contracts.md §1
  L11; ledger-contract.md §1 L9–L13); returns the data-model §1.2 success
  dict. Valid registrations NEVER raise (refusal paths are T007's matrix).

Concurrency design (deterministic — no timing luck)
---------------------------------------------------
* Thread legs: ``threading.Barrier`` rendezvous — all N writers reach the
  ``record_event`` call site BEFORE any appends (barrier timeout fails
  loudly; a ``BrokenBarrierError`` never passes silently).
* Process legs: file-based start barrier inside the child script — a child
  appends only after ALL siblings reached the barrier; barrier timeout is a
  HARD child failure (exit 2), so a run that passed provably had every
  process contend (contention-occurrence proven in-test, not assumed).
* D-04 flock legs: the contract pins the mechanism's OBSERVABLE envelope —
  "a blocking advisory flock on ``<feature-dir>/.workflow-events.lock``"
  (§7 L75) whose per-open-file-description semantics serialize
  "cross-process AND same-process threads" (§7 L85). The tests assert
  exactly that observable contract, NOT an implementation: an external
  descriptor holding the pinned flock must BLOCK any registration
  (cross-process: subprocess; same-process: worker thread) until released.
  An in-process lock object would NOT block here (it cannot see the
  external holder) — the legs therefore pin flock-based serialization
  without dictating internals.
* Flake prevention: every end-state assertion is deterministic (exact line
  counts, exact id sequences ``e0001..e{NNNN}``, uniqueness, per-event
  presence by payload key); every wait is deadline-bounded (JOIN/MARKER
  timeouts — no hangs); subprocesses are killed on failure paths.

Environment: ``fcntl`` (Linux — host + container base python:3.12-slim ✓).
Dual-backend: every leg runs under BOTH ``local`` and ``sqlite`` via the
``workflow`` fixture (FR-024 parity by construction).

Coverage map (FR → test function)
---------------------------------
* FR-008 (serialized, complete, well-formed, non-interleaved appends)
  + FR-003 (monotonic/unique server-owned event_id) + FR-010 (auto run_id
  under contention): ``test_n_thread_writers_serialize_complete_wellformed_
  non_interleaved``, ``test_cross_process_writers_ids_unique_monotonic``.
* FR-004 + US1-AS8 (same-key race ⇒ exactly one appended line; losers get
  the existing record back, ``appended: false``):
  ``test_same_idempotency_key_race_exactly_one_appended_line``.
* D-04 (flock per open-file-description serializes cross-process AND
  same-process): ``test_external_flock_holder_blocks_cross_process_
  registration``, ``test_same_process_thread_blocks_on_external_flock_
  boundary``.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

# --- the module under test does not exist yet (T009 owns ledger.py; T010 owns service.py) ---
# This import IS the intended red: pytest reports a collection error
# (ModuleNotFoundError at submodule level) until both modules land.
from mcp_skills.workflow.service import WorkflowService  # noqa: F401  (RED-first import)

REPO = Path(__file__).resolve().parents[2]

# --- contract constants (zero invention — copied from the cited sources) -----

# ledger-contract.md §2 L19 — the seven contract types.
EVENT_TYPES = frozenset({
    "run_dispatched", "session_bound", "state_transition", "metrics_backfilled",
    "commit_landed", "recovery_scan", "ledger_migrated",
})
# ledger-contract.md §2 L21 — the 14-value stage set (A13's 11 + OQ-001).
STAGES = frozenset({
    "specify", "boxer-check-specify", "clarify", "plan", "boxer-check-plan",
    "tasks", "boxer-check-tasks", "implement", "boxer-accept", "triage",
    "summary", "precheck", "metrics", "retro",
})
# data-model.md §1 L11/L13 — envelope id formats.
EVENT_ID_RE = re.compile(r"^e\d{4}$")
RUN_ID_RE = re.compile(r"^r\d{3}$")
# ledger-contract.md §4 L42 / data-model.md §1 L12 — at format.
AT_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
# data-model.md §1 L9–L16 — the six line-schema (envelope) keys.
ENVELOPE_KEYS = frozenset({"event_id", "at", "run_id", "stage", "type", "payload"})
# data-model.md §1.2 L36–L49 — the registration success envelope keys.
RESPONSE_KEYS = frozenset({
    "ok", "appended", "event_id", "at", "run_id", "stage", "type",
    "ledger", "duplicate", "warnings",
})
# data-model.md §1.2 L51 — the idempotent-hit duplicate block keys.
DUPLICATE_KEYS = frozenset({"key", "existing_event_id", "divergent_fields"})

# --- harness sizing (deterministic counts; see module docstring) ------------
N_THREADS = 8          # thread writers per race (threading.Barrier rendezvous)
N_PROCS = 3            # cross-process writers (file-barrier rendezvous)
APPENDS_PER_PROC = 4   # appends per cross-process writer

# --- timeout tripwires (no wait may hang; repo precedent JOIN_TIMEOUT_S=60) --
JOIN_TIMEOUT_S = 60        # thread join / post-release completion wait
MARKER_TIMEOUT_S = 60      # child reach-the-call-site marker deadline
BARRIER_DEADLINE_S = 60.0  # in-child cross-process barrier deadline
BLOCKED_GRACE_S = 2.0      # "still blocked" observation window while held
POLL_S = 0.05              # poll interval for file markers / barriers


# --- child scripts (spawned via sys.executable -c; REPO/src first on PYTHONPATH) ---

# Flood child: cross-process start barrier (file-based rendezvous — this
# child appends ONLY after every sibling reached the barrier; barrier
# timeout is a HARD failure, exit 2), then APPENDS_PER_PROC run_dispatched
# registrations with auto run_id, then a result file with the raw responses.
_FLOOD_SCRIPT = (
    """\
import json, sys, time
from pathlib import Path

root, feature, proc_index, num_procs, marker_dir, per_proc_count = sys.argv[1:7]
proc_index = int(proc_index)
num_procs = int(num_procs)
per_proc_count = int(per_proc_count)
markers = Path(marker_dir)

from mcp_skills.workflow.service import WorkflowService
svc = WorkflowService(Path(root))

markers.joinpath(f"proc-{proc_index}.started").write_text("started")
deadline = time.monotonic() + __BARRIER_DEADLINE__
while True:
    missing = [i for i in range(num_procs)
               if not markers.joinpath(f"proc-{i}.started").exists()]
    if not missing:
        break
    if time.monotonic() > deadline:
        print(f"BARRIER_TIMEOUT missing={missing}", file=sys.stderr)
        sys.exit(2)
    time.sleep(__POLL_S)

responses = []
for m in range(per_proc_count):
    responses.append(svc.record_event(
        feature=feature,
        run_id=None,
        stage="implement",
        type="run_dispatched",
        payload={
            "skill": "/speckit.implement",
            "task_id": f"task-p{proc_index}-{m}",
            "round": 1,
            "anchor": {"artifacts": [f"specs/{feature}/artifact-p{proc_index}-{m}.md"],
                       "summary": f"cross-process writer {proc_index}, event {m}"},
            "constitution_hash": f"hash-p{proc_index}-{m}",
            "skill_version": "v20",
            "agent": f"agent-{proc_index}",
            "model": f"model-{proc_index}",
        },
    ))

markers.joinpath(f"proc-{proc_index}.result.json").write_text(json.dumps(responses))
"""
    .replace("__BARRIER_DEADLINE__", str(BARRIER_DEADLINE_S))
    .replace("__POLL_S", str(POLL_S))
)

# Probe child: marks ATTEMPTED at the call site, then registers a
# session_bound; the parent combines the marker with the ABSENCE of a result
# as the deterministic proof that the registration is parked inside the
# serialization boundary while the parent holds the pinned flock.
_PROBE_SCRIPT = """\
import json, sys
from pathlib import Path

root, feature, marker, result = sys.argv[1:5]

from mcp_skills.workflow.service import WorkflowService
svc = WorkflowService(Path(root))

Path(marker).write_text("attempted")
resp = svc.record_event(
    feature=feature,
    run_id="r001",
    stage="implement",
    type="session_bound",
    payload={"session_id": "ses-probe", "named": False, "title": "flock boundary probe"},
)
Path(result).write_text(json.dumps(resp))
"""


# --- helpers -----------------------------------------------------------------


def _feature_dir(root, feature: str) -> Path:
    return Path(root) / feature


def _ledger_path(root, feature: str) -> Path:
    return _feature_dir(root, feature) / "events.jsonl"


def _lock_path(root, feature: str) -> Path:
    return _feature_dir(root, feature) / ".workflow-events.lock"


def _subprocess_env() -> dict:
    """Child env: THIS worktree's src first — works under every launch mode
    (bare pytest, PYTHONPATH-launched pytest, and the container image where
    /app/src is the editable-install source tree, Dockerfile COPY set)."""
    env = os.environ.copy()
    src = str(REPO / "src")
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = src + (os.pathsep + existing if existing else "")
    return env


def _spawn(script: str, args: list[str]) -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, "-c", script, *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=_subprocess_env(),
    )


def _wait_for_file(path: Path, timeout: float, proc: subprocess.Popen | None = None) -> None:
    """Deadline-bounded wait for a child-produced file; fails fast (with the
    child's rc/stderr tail) if the child died before producing it."""
    deadline = time.monotonic() + timeout
    while not path.exists():
        if proc is not None and proc.poll() is not None:
            _stdout, stderr = proc.communicate(timeout=5)
            raise AssertionError(
                f"child process exited rc={proc.returncode} before writing "
                f"{path.name}; stderr tail: {stderr[-800:]!r}"
            )
        if time.monotonic() > deadline:
            raise AssertionError(
                f"timed out after {timeout}s waiting for {path} "
                f"(child still running: {proc.poll() is None if proc else 'n/a'})"
            )
        time.sleep(POLL_S)


def _read_ledger(root, feature: str, *, expected_lines: int) -> list[dict]:
    """Read the ledger asserting the EXACT line count; every line must be
    non-empty and parse as a JSON object — a torn/interleaved append fails
    here (FR-008). Returns the parsed lines for contract-format checking."""
    path = _ledger_path(root, feature)
    assert path.exists(), f"ledger {path} was never created (FR-011: run_dispatched creates it)"
    raw = path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    assert len(lines) == expected_lines, (
        f"ledger {path}: expected {expected_lines} lines, found {len(lines)} "
        f"(concurrent appends lost or duplicated a line — FR-008/FR-004)"
    )
    parsed: list[dict] = []
    for lineno, line in enumerate(lines, 1):
        assert line.strip(), f"ledger line {lineno} is empty — torn write (FR-008)"
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise AssertionError(
                f"ledger line {lineno} does not parse as JSON — torn/interleaved "
                f"append observed (FR-008): {exc}"
            ) from exc
        assert isinstance(obj, dict), (
            f"ledger line {lineno} is not a JSON object: {type(obj).__name__}"
        )
        parsed.append(obj)
    return parsed


def _assert_wellformed(obj: dict, *, line_no: int, expect_type: str | None = None,
                       expect_stage: str | None = None, expect_run_id: str | None = None) -> None:
    """Line-schema + contract-format check (data-model.md §1 L9–L16, §6 L120;
    ledger-contract.md §2 enums). 'Well-formed' = passes ALL THREE corrupt
    checks inverted (data-model §6): parse (done by the caller), envelope
    type-check, contract-format (id regexes + 7-type/14-stage sets)."""
    ctx = f"ledger line {line_no}"
    assert set(obj) == ENVELOPE_KEYS, (
        f"{ctx}: envelope keys {sorted(obj)} != data-model §1 schema "
        f"{sorted(ENVELOPE_KEYS)}"
    )
    assert EVENT_ID_RE.match(obj["event_id"]), (
        f"{ctx}: event_id {obj['event_id']!r} violates ^e\\d{{4}}$"
    )
    assert RUN_ID_RE.match(obj["run_id"]), (
        f"{ctx}: run_id {obj['run_id']!r} violates ^r\\d{{3}}$"
    )
    assert obj["type"] in EVENT_TYPES, (
        f"{ctx}: type {obj['type']!r} outside the 7-value set (ledger-contract §2)"
    )
    assert obj["stage"] in STAGES, (
        f"{ctx}: stage {obj['stage']!r} outside the 14-value set (ledger-contract §2)"
    )
    assert isinstance(obj["payload"], dict), f"{ctx}: payload is not an object"
    try:
        datetime.strptime(obj["at"], AT_FORMAT)
    except ValueError as exc:
        raise AssertionError(
            f"{ctx}: at {obj['at']!r} is not UTC %Y-%m-%dT%H:%M:%SZ (ledger-contract §4)"
        ) from exc
    if expect_type is not None:
        assert obj["type"] == expect_type, f"{ctx}: type {obj['type']!r} != {expect_type!r}"
    if expect_stage is not None:
        assert obj["stage"] == expect_stage, f"{ctx}: stage {obj['stage']!r} != {expect_stage!r}"
    if expect_run_id is not None:
        assert obj["run_id"] == expect_run_id, (
            f"{ctx}: run_id {obj['run_id']!r} != {expect_run_id!r}"
        )


def _assert_response_envelope(resp, *, appended: bool) -> None:
    """data-model.md §1.2 L36–L51 registration success envelope — exact key
    set, types, formats; appended ⇒ duplicate None; not appended ⇒ duplicate
    block carrying the pinned key set."""
    assert isinstance(resp, dict), f"record_event returned {type(resp).__name__}, not a dict"
    assert set(resp) == RESPONSE_KEYS, (
        f"response keys {sorted(resp)} != data-model §1.2 keys {sorted(RESPONSE_KEYS)}"
    )
    assert resp["ok"] is True, f"ok={resp['ok']!r} — valid registrations never refuse"
    assert resp["appended"] is appended, f"appended={resp['appended']!r}, expected {appended!r}"
    assert EVENT_ID_RE.match(resp["event_id"]), (
        f"event_id {resp['event_id']!r} violates ^e\\d{{4}}$"
    )
    assert RUN_ID_RE.match(resp["run_id"]), f"run_id {resp['run_id']!r} violates ^r\\d{{3}}$"
    assert resp["type"] in EVENT_TYPES and resp["stage"] in STAGES
    try:
        datetime.strptime(resp["at"], AT_FORMAT)
    except ValueError as exc:
        raise AssertionError(
            f"at {resp['at']!r} is not UTC %Y-%m-%dT%H:%M:%SZ (ledger-contract §4)"
        ) from exc
    assert isinstance(resp["warnings"], list), "warnings must be a list"
    if appended:
        assert resp["duplicate"] is None, (
            f"duplicate must be null on append (got {resp['duplicate']!r})"
        )
    else:
        assert isinstance(resp["duplicate"], dict), (
            f"idempotent hit must carry the duplicate block (data-model §1.2), "
            f"got {resp['duplicate']!r}"
        )
        assert set(resp["duplicate"]) == DUPLICATE_KEYS, (
            f"duplicate keys {sorted(resp['duplicate'])} != {sorted(DUPLICATE_KEYS)}"
        )


def _assert_event_ids_monotonic_consecutive(lines: list[dict]) -> None:
    """FR-003 (spec L100): event_id derived from the authoritative ledger
    inside the serialization boundary — "the next contract-format id after
    the highest id currently present"; monotonic, never reused/rewound.
    Under fully serialized appends onto a fresh ledger the sequence is
    exactly e0001..e{NNNN} in file order (ledger-contract §4 L40)."""
    ids = [line["event_id"] for line in lines]
    expected = [f"e{i:04d}" for i in range(1, len(ids) + 1)]
    assert ids == expected, (
        f"event_id sequence in file order must be consecutive {expected[0]}.."
        f"{expected[-1]} (FR-003: derived at append time inside the "
        f"serialization boundary) — observed: {ids}"
    )


def _assert_run_ids_unique_consecutive(lines: list[dict]) -> None:
    """FR-010 (spec L107): auto-allocated run_id = "next unused contract-format
    id, derived by scanning existing ids" — serialized appends onto a fresh
    ledger allocate exactly r001..r{NN}, each run exactly once."""
    run_ids = [line["run_id"] for line in lines]
    expected = sorted(f"r{i:03d}" for i in range(1, len(run_ids) + 1))
    assert sorted(run_ids) == expected, (
        f"auto-allocated run_ids must be exactly r001..r{len(run_ids):03d}, each "
        f"appearing once (FR-010 scan-derived allocation under serialization) — "
        f"observed: {sorted(run_ids)}"
    )


def _run_barrier_threads(n: int, register) -> list:
    """Launch n daemon threads; every thread passes a BARRIER first, so all n
    reach ``register(i)`` at the same moment (deterministic contention — no
    timing luck). Returns one outcome per thread index: the register() result
    or the raised exception (asserted by the caller — never swallowed)."""
    barrier = threading.Barrier(n)
    outcomes: list = [None] * n

    def worker(i: int) -> None:
        try:
            barrier.wait(timeout=JOIN_TIMEOUT_S)
            outcomes[i] = register(i)
        except BaseException as exc:  # noqa: BLE001 — re-surfaced in the test body
            outcomes[i] = exc

    threads = [
        threading.Thread(target=worker, args=(i,), name=f"wf-conc-{i}", daemon=True)
        for i in range(n)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=JOIN_TIMEOUT_S)
        assert not t.is_alive(), (
            f"writer thread {t.name} still alive after {JOIN_TIMEOUT_S}s — hung "
            f"(barrier/lock deadlock?)"
        )
    return outcomes


def _seed_run(svc, root, feature: str) -> None:
    """Seed a fresh feature ledger with one run_dispatched r001 (the only
    ledger-creating type — FR-011); used by the D-04 flock-probe legs so the
    pinned lock artifact exists before the probe."""
    seed = svc.record_event(
        feature=feature,
        run_id="r001",
        stage="implement",
        type="run_dispatched",
        payload={
            "skill": "/speckit.implement",
            "task_id": None,
            "round": 1,
            "anchor": {"artifacts": [f"specs/{feature}/plan.md"],
                       "summary": "seed dispatch"},
            "constitution_hash": "hash-seed",
            "skill_version": "v20",
            "agent": "agent-s",
            "model": "model-s",
        },
    )
    _assert_response_envelope(seed, appended=True)
    assert _ledger_path(root, feature).exists(), (
        "seed run_dispatched must have created the ledger (FR-011)"
    )
    assert _lock_path(root, feature).exists(), (
        "data-model §8 L161: .workflow-events.lock is an operational artifact "
        "of the feature directory after the first registration"
    )


# --- tests -------------------------------------------------------------------


def test_n_thread_writers_serialize_complete_wellformed_non_interleaved(workflow):
    """FR-008 + FR-003 + FR-010; US1-AS8 first clause (spec L30: "both lines
    are present, complete, well-formed, and non-interleaved (serialized
    appends, atomic visibility)").

    N_THREADS barrier-synchronized threads register distinct run_dispatched
    events against a FRESH ledger (run_id omitted ⇒ auto-allocation races
    too — FR-010). Same-process concurrency: serialization rides the
    per-open-file-description flock boundary (ledger-contract §7 L85).
    """
    root, _kind = workflow
    feature = "feat-thread-race"
    svc = WorkflowService(root)

    def register(i: int):
        return svc.record_event(
            feature=feature,
            run_id=None,  # omitted ⇒ auto-allocation under contention (FR-010)
            stage="implement",
            type="run_dispatched",
            payload={
                "skill": "/speckit.implement",
                "task_id": f"task-thread-{i}",
                "round": 1,  # first dispatch of a fresh task ⇒ max(∅)+1 = 1 (T18)
                "anchor": {"artifacts": [f"specs/{feature}/artifact-{i}.md"],
                           "summary": f"thread writer {i} anchor"},
                "constitution_hash": f"hash-thread-{i}",
                "skill_version": "v20",
                "agent": "agent-a",
                "model": "model-m",
            },
        )

    outcomes = _run_barrier_threads(N_THREADS, register)

    for i, out in enumerate(outcomes):
        assert not isinstance(out, BaseException), f"writer thread {i} raised: {out!r}"
        _assert_response_envelope(out, appended=True)
        assert out["warnings"] == [], (
            f"clean ledger ⇒ no warnings (got {out['warnings']!r})"
        )

    lines = _read_ledger(root, feature, expected_lines=N_THREADS)
    for lineno, line in enumerate(lines, 1):
        _assert_wellformed(line, line_no=lineno, expect_type="run_dispatched",
                           expect_stage="implement")
    _assert_event_ids_monotonic_consecutive(lines)
    _assert_run_ids_unique_consecutive(lines)

    # Every writer's event landed EXACTLY once (matched by its task_id) —
    # no loss, no duplication.
    task_ids = [line["payload"].get("task_id") for line in lines]
    assert sorted(task_ids) == sorted(f"task-thread-{i}" for i in range(N_THREADS)), (
        f"every writer's dispatch must appear exactly once — observed task_ids: "
        f"{sorted(task_ids)}"
    )

    # Response ↔ ledger cross-check (US1-AS1: the response carries the
    # server-assigned identity of the line actually appended).
    by_run = {line["run_id"]: line for line in lines}
    for i, out in enumerate(outcomes):
        line = by_run[out["run_id"]]
        assert line["event_id"] == out["event_id"], (
            "response event_id != appended line's event_id"
        )
        assert line["at"] == out["at"], "response at != appended line's at"
        assert line["payload"]["task_id"] == f"task-thread-{i}"


def test_same_idempotency_key_race_exactly_one_appended_line(workflow):
    """FR-004 (spec L101) + US1-AS8 second clause (spec L30: "concurrent
    registrations of the same idempotency key produce exactly one appended
    line"); ledger-contract §5/§7 L85.

    N_THREADS barrier-synchronized threads register run_dispatched with the
    SAME explicit run_id ⇒ one contended idempotency key (run_dispatched →
    run_id, ledger-contract §5 L47). The duplicate lookup and the append
    share the ONE serialization boundary (§5 L49) ⇒ exactly one appended
    line; every loser gets the existing record back with appended=false and
    an empty-divergence duplicate block (§5 L51 — identical payloads).
    """
    root, _kind = workflow
    feature = "feat-key-race"
    svc = WorkflowService(root)
    raced_run_id = "r007"  # explicit ⇒ a single contended key; format-legal (§2)

    def register(_i: int):
        # Identical payload across racers ⇒ every non-winner is an
        # IDENTICAL-payload hit: duplicate.divergent_fields == [] (§5 L51).
        return svc.record_event(
            feature=feature,
            run_id=raced_run_id,
            stage="implement",
            type="run_dispatched",
            payload={
                "skill": "/speckit.implement",
                "task_id": None,  # null ⇒ round discipline not engaged (FR-007 task-bound only)
                "round": 1,
                "anchor": {"artifacts": [f"specs/{feature}/plan.md"],
                           "summary": "raced dispatch payload"},
                "constitution_hash": "hash-race",
                "skill_version": "v20",
                "agent": "agent-r",
                "model": "model-r",
            },
        )

    outcomes = _run_barrier_threads(N_THREADS, register)

    for i, out in enumerate(outcomes):
        assert not isinstance(out, BaseException), f"racer {i} raised: {out!r}"

    appended = [o for o in outcomes if o["appended"] is True]
    losers = [o for o in outcomes if o["appended"] is False]
    assert len(appended) == 1, (
        f"US1-AS8 violated: {len(appended)} of {len(outcomes)} racers appended — "
        f"same-key concurrency MUST resolve to exactly ONE appended line (FR-004)"
    )
    assert len(losers) == N_THREADS - 1, (
        f"expected {N_THREADS - 1} idempotent-hit losers, got {len(losers)}"
    )
    winner = appended[0]
    _assert_response_envelope(winner, appended=True)
    assert winner["run_id"] == raced_run_id
    assert winner["warnings"] == []

    for out in losers:
        _assert_response_envelope(out, appended=False)
        # Idempotent hit returns the EXISTING record (data-model §1.2 L51:
        # "envelope fields = the EXISTING record's").
        assert out["event_id"] == winner["event_id"], (
            "loser envelope event_id != existing record's"
        )
        assert out["at"] == winner["at"], "loser envelope at != existing record's"
        assert out["run_id"] == raced_run_id
        assert out["duplicate"]["existing_event_id"] == winner["event_id"]
        assert out["duplicate"]["divergent_fields"] == [], (
            "identical payloads ⇒ divergent_fields must be empty (ledger-contract §5 L51)"
        )
        assert out["warnings"] == [], (
            "identical payload on a clean ledger ⇒ no divergence, no corrupt warning"
        )

    lines = _read_ledger(root, feature, expected_lines=1)
    _assert_wellformed(lines[0], line_no=1, expect_type="run_dispatched",
                       expect_stage="implement", expect_run_id=raced_run_id)
    assert lines[0]["event_id"] == winner["event_id"]
    assert lines[0]["at"] == winner["at"]
    assert lines[0]["payload"]["task_id"] is None


def test_cross_process_writers_ids_unique_monotonic(workflow, tmp_path):
    """FR-008/FR-003 across PROCESSES (D-04; tasks T008 L82: "ids monotonic +
    unique across processes/threads").

    N_PROCS subprocesses × APPENDS_PER_PROC appends against one fresh
    ledger, coordinated by a file-based start barrier: every child appends
    only after all children reached the barrier ⇒ real cross-process
    contention, deterministically (barrier timeout = hard child failure —
    a passing run provably had all processes contend). The pinned flock
    boundary (ledger-contract §7) must serialize the appends: every line
    present, well-formed, non-interleaved; event_id e0001..e{total} in file
    order; run_ids r001..r{total} each exactly once.
    """
    root, _kind = workflow
    feature = "feat-proc-race"
    marker_dir = tmp_path / "markers"
    marker_dir.mkdir()

    procs = [
        _spawn(_FLOOD_SCRIPT, [str(root), feature, str(p), str(N_PROCS),
                               str(marker_dir), str(APPENDS_PER_PROC)])
        for p in range(N_PROCS)
    ]
    try:
        for p, proc in enumerate(procs):
            _stdout, stderr = proc.communicate(timeout=JOIN_TIMEOUT_S * 2)
            assert proc.returncode == 0, (
                f"writer process {p} failed rc={proc.returncode} "
                f"(2 = barrier timeout) — stderr: {stderr[-800:]!r}"
            )
    finally:
        for proc in procs:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()

    total = N_PROCS * APPENDS_PER_PROC
    responses = []
    for p in range(N_PROCS):
        result_path = marker_dir / f"proc-{p}.result.json"
        assert result_path.exists(), f"writer process {p} never wrote its result file"
        responses.extend(json.loads(result_path.read_text(encoding="utf-8")))
    assert len(responses) == total
    for resp in responses:
        _assert_response_envelope(resp, appended=True)
        assert resp["warnings"] == []

    lines = _read_ledger(root, feature, expected_lines=total)
    for lineno, line in enumerate(lines, 1):
        _assert_wellformed(line, line_no=lineno, expect_type="run_dispatched",
                           expect_stage="implement")
    _assert_event_ids_monotonic_consecutive(lines)
    _assert_run_ids_unique_consecutive(lines)

    # Every (proc, wave) dispatch landed exactly once.
    task_ids = sorted(line["payload"].get("task_id") for line in lines)
    expected_tasks = sorted(
        f"task-p{p}-{m}" for p in range(N_PROCS) for m in range(APPENDS_PER_PROC)
    )
    assert task_ids == expected_tasks, (
        f"every (proc, wave) dispatch must appear exactly once — observed: {task_ids}"
    )

    # Response ↔ ledger cross-check.
    by_run = {line["run_id"]: line for line in lines}
    for resp in responses:
        line = by_run[resp["run_id"]]
        assert line["event_id"] == resp["event_id"], (
            "response event_id != appended line's event_id"
        )
        assert line["at"] == resp["at"], "response at != appended line's at"


def test_external_flock_holder_blocks_cross_process_registration(workflow, tmp_path):
    """D-04 / ledger-contract §7 L75 + §7 L85 + §9 L101 — the serialization
    boundary IS a blocking advisory flock on ``<feature-dir>/.workflow-events.lock``,
    and flock is per open-file-description, so it serializes CROSS-PROCESS.

    Deterministic contention proof (no timing luck): the test process holds
    an exclusive flock on the pinned lock file, then a child process
    attempts a session_bound registration. The child must PROVE it reached
    the call (marker file) yet remain parked (no result) through the whole
    hold window; after release it completes and the line lands. An
    implementation whose boundary is not the pinned flock (in-process lock,
    different path, non-blocking) fails here — the contract pins exactly
    this observable.
    """
    root, _kind = workflow
    feature = "feat-lock-probe"
    svc = WorkflowService(root)
    _seed_run(svc, root, feature)

    marker = tmp_path / "probe-attempted"
    result = tmp_path / "probe-result.json"

    fd = os.open(str(_lock_path(root, feature)), os.O_RDWR)
    fcntl.flock(fd, fcntl.LOCK_EX)  # hold the pinned serialization lock
    proc = None
    try:
        proc = _spawn(_PROBE_SCRIPT, [str(root), feature, str(marker), str(result)])
        _wait_for_file(marker, MARKER_TIMEOUT_S, proc=proc)
        time.sleep(BLOCKED_GRACE_S)
        assert proc.poll() is None, (
            "probe child COMPLETED while the pinned flock was held — the "
            "boundary is not a blocking flock on <feature-dir>/"
            ".workflow-events.lock (ledger-contract §7 L75/§9 L101)"
        )
        assert not result.exists(), (
            "probe child produced a result while the lock was held — appends "
            "are not serialized against external lock holders (D-04)"
        )
    except BaseException:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.communicate()
        raise
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)

    try:
        _stdout, stderr = proc.communicate(timeout=JOIN_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        proc.kill()
        raise AssertionError(
            f"probe child hung >{JOIN_TIMEOUT_S}s after lock release"
        )
    assert proc.returncode == 0, (
        f"probe child failed after release rc={proc.returncode}: {stderr[-800:]!r}"
    )
    assert result.exists(), "probe child never wrote its result after lock release"
    resp = json.loads(result.read_text(encoding="utf-8"))
    _assert_response_envelope(resp, appended=True)
    assert resp["run_id"] == "r001"

    lines = _read_ledger(root, feature, expected_lines=2)
    _assert_wellformed(lines[0], line_no=1, expect_type="run_dispatched",
                       expect_run_id="r001")
    _assert_wellformed(lines[1], line_no=2, expect_type="session_bound",
                       expect_run_id="r001")
    assert lines[1]["payload"]["session_id"] == "ses-probe"
    assert lines[1]["event_id"] == resp["event_id"]
    assert lines[1]["at"] == resp["at"]


def test_same_process_thread_blocks_on_external_flock_boundary(workflow):
    """D-04 same-process half (ledger-contract §7 L85: "flock is per
    open-file-description ⇒ serializes cross-process AND same-process
    threads").

    The main thread holds an exclusive flock on the pinned lock file through
    its OWN open file description; a worker THREAD then registers. Because
    flock semantics are per-OFD (not per-process), the worker's registration
    must PARK on the lock until the main thread releases — an in-process
    lock object could not do this (it never sees the external holder). The
    legs together pin: (a) the boundary is a real flock on the pinned path,
    (b) same-process registrants serialize against any other descriptor.
    """
    root, _kind = workflow
    feature = "feat-lock-probe-thread"
    svc = WorkflowService(root)
    _seed_run(svc, root, feature)

    started = threading.Event()
    done = threading.Event()
    outcome: dict = {}

    def worker():
        try:
            started.set()
            outcome["result"] = svc.record_event(
                feature=feature,
                run_id="r001",
                stage="implement",
                type="session_bound",
                payload={"session_id": "ses-thread-probe", "named": False,
                         "title": "same-process flock probe"},
            )
        except BaseException as exc:  # noqa: BLE001 — surfaced below
            outcome["error"] = exc
        finally:
            done.set()

    fd = os.open(str(_lock_path(root, feature)), os.O_RDWR)
    fcntl.flock(fd, fcntl.LOCK_EX)
    t = threading.Thread(target=worker, name="wf-lock-probe", daemon=True)
    try:
        t.start()
        assert started.wait(timeout=JOIN_TIMEOUT_S), "worker thread never started"
        time.sleep(BLOCKED_GRACE_S)
        assert not done.is_set(), (
            "same-process registration COMPLETED while the pinned flock was "
            "held by another descriptor — the boundary is not per-open-file-"
            "description flock serialization (ledger-contract §7 L85); an "
            "in-process lock would not block here"
        )
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)

    assert done.wait(timeout=JOIN_TIMEOUT_S), (
        f"worker still blocked {JOIN_TIMEOUT_S}s after lock release — hung"
    )
    t.join(timeout=JOIN_TIMEOUT_S)
    assert not t.is_alive(), "worker thread never finished"
    assert "error" not in outcome, f"worker raised: {outcome.get('error')!r}"
    resp = outcome["result"]
    _assert_response_envelope(resp, appended=True)
    assert resp["run_id"] == "r001"

    lines = _read_ledger(root, feature, expected_lines=2)
    _assert_wellformed(lines[0], line_no=1, expect_type="run_dispatched",
                       expect_run_id="r001")
    _assert_wellformed(lines[1], line_no=2, expect_type="session_bound",
                       expect_run_id="r001")
    assert lines[1]["payload"]["session_id"] == "ses-thread-probe"
    assert lines[1]["event_id"] == resp["event_id"]
    assert lines[1]["at"] == resp["at"]