"""T025 (US2) — audit-vs-GC concurrency resolution per the A5 decision rule.

Provenance
----------
* tasks.md T025: "FR-008/SC-005 audit-loss-window resolution per A5 decision
  rule — implement the concurrency leg first: ``tests/integration/
  test_audit_gc_concurrency.py`` demonstrates append-vs-GC-rewrite
  serialization (appends take the scope lock during local GC rewrite)
  deadlock-free ⇒ ship **State A** ...; if the test cannot prove
  deadlock-free ⇒ fall back to **State B**: declare the accepted-loss window
  in operator docs + the ``gc_expired_audit`` module docstring ..., plus an
  assertion test checking the declaration exists. Exactly one shipped state —
  never neither, undocumented middle ships 0 times; with defaults now 0 any
  loss window is opt-in-only."
* spec FR-008 / SC-005 / A5 + US2 acceptance #4 ("either zero records are lost
  ... or the residual accepted-loss window is explicitly declared in
  operator-facing documentation and module docstrings — silent loss in neither
  case"); plan D-12 (A5 rule carried verbatim); contracts/
  proposal-lifecycle-contracts.md §5 "Audit-loss window" row (the two-state
  contract); data-model.md §3 Audit-record row.
* Standing rule 7 (tasks.md Notes; triage-log r6 · boxer-check-tasks r1 F1-③,
  instantiated at T025 by its acceptance text): every test whose evidentiary
  value depends on real contention occurring inside a guarded window must
  prove contention-occurrence in-test (counter/barrier proof that appends were
  actually attempted while the GC rewrite window was open); zero-injection /
  zero-overlap runs FAIL, never pass. **No skip/skipif markers exist anywhere
  in this module** — both declared surfaces (``src/`` + ``README.md``) ship in
  the delivery-image COPY set, so every leg is enforceable in-container with no
  environment-conditional exits (unlike the T024 doc-surfaces module).

Two-state adjudication recorded by the implementing agent (State B ships)
-------------------------------------------------------------------------
The A5-preferred State-A mechanism — "appends take the scope lock during local
GC rewrite" — cannot be demonstrated deadlock-free within T025's boundary:

* ``service.apply`` acquires the SCOPE lock and then the per-skill flock
  (``scope_write_lock`` → ``skill_write_lock``, service.py apply path) and only
  then appends audit records inside both. Making ``append_audit`` take the
  scope lock would therefore re-acquire, from a second in-process handle, the
  very flock file the calling thread already holds — Linux flock(2) treats
  separate open file descriptions as independent owners, so that nested
  acquisition self-deadlocks (exactly why ``_skill_lock`` carries TLS
  re-entrancy bookkeeping and why the pre-T025 ``gc_expired_audit`` docstring
  records that appends "deliberately do not take the scope lock to avoid a
  deadlock inside ``apply``").
* Fixing that would require restructuring TLS re-entrancy across every
  scope-lock path plus a global lock-order audit — storage-concurrency-mechanics
  surgery (Constitution III territory) outside T025's allowed surfaces, against
  an all-green baseline. The alternative per-file-flock serialization also
  deviates from the A5-pinned mechanism and hits the same re-entrancy wall.

The concurrency harness below was nonetheless implemented FIRST (per task
ordering) and measures the real thing: a barrier-synchronized appender fires
its bursts only after observing the actual GC scope-lock hold open, with
in-test contention-occurrence counters (attempts-overlapping-the-window; for
sqlite an injected held write transaction proves appends genuinely blocked).
On the local backend the harness observes appends completing while the scope
lock is held — i.e. appends do NOT serialize against the GC rewrite, so the
residual loss window is real, demonstrable, and not hypothetical ⇒ A5's
condition for State A fails at implementation time ⇒ **State B ships**: the
accepted-loss window is declared in operator docs (README.md env-var section)
and the ``gc_expired_audit`` module docstring, and ``test_state_b_declaration_*``
below are the assertion tests checking those declarations exist. With the
shipped defaults both knobs read 0 (T023 flip), GC early-returns before any
rewrite, so the declared window is opt-in-only.

Dual-backend structure (NFR-004)
--------------------------------
* ``test_audit_gc_contention_harness`` IS parametrized over conftest
  ``backend``: the local leg injects contention against the real scope-lock
  flock hold; the sqlite leg injects a held write transaction (BEGIN IMMEDIATE
  on a second connection) that provably blocks both the real GC DELETE and the
  appender INSERTs (busy_timeout spin) — deterministic, counter-proven
  contention on each backend's own guarded-window primitive. The sqlite leg
  additionally asserts zero marker loss: WAL single-writer + busy_timeout
  serialize audit writes at the database level, so that backend has no loss
  window at all (the FR-008/State-B declaration is explicitly local-scoped).
* ``test_state_b_declaration_*`` are static product-file audits with no store
  interaction — single instances, nothing backend-dependent (T024 module
  precedent: the dual-backend rule governs behaviour tests only).

RED-first disclosure: against pre-T025 code (docstring without the opt-in /
declared-window structure, README without the declaration paragraph) both
declaration legs FAIL with exact attribution while the harness passes — it
pins shipped concurrency BEHAVIOR plus integrity, not documentation wording.
The declaration legs flip GREEN when this task's doc/README edits land and stay
permanent gate members (SC-005 drift turns delivery red).
"""
from __future__ import annotations

import ast
import json
import re
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

# --- harness constants --------------------------------------------------------
FILLER_AGED_DAYS = 200        # fillers/aged seeds: far beyond any positive knob
GC_KEEP_DAYS = 7              # explicit POSITIVE knob — the opt-in regime where
                              # the declared window exists (defaults are 0 and
                              # early-return before any rewrite; T023)
LOCAL_FILLERS = 5000          # bulk aged lines stretch the real hold window so
                              # barrier-fired bursts land inside it with margin
SQLITE_AGED_ROWS = 40         # sqlite injection is deterministic (held write
                              # lock), so modest seeds suffice for the count legs
CONTROLS = 3                  # fresh pre-seeded records that must survive every run
MARKERS_LOCAL = 150           # barrier-fired append attempts during the window
MARKERS_SQLITE = 60
MAX_ITERATIONS = 6            # bounded re-injection budget; a run with ZERO
                              # observed overlap across ALL iterations FAILS
                              # (standing rule 7 — never a vacuous pass)
JOIN_TIMEOUT_S = 60           # deadlock tripwire: any thread still alive after
                              # this fails the test loudly


def _iso(days_ago: int = 0) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat()


def _audit_record(i: int, scope: str = "global", days_ago: int = 0,
                  reason_prefix: str = "t025") -> dict:
    """A realistic audit record (shape mirrors the store's own ``_prune_versions``
    entries); ``reason`` carries a unique marker id for survival counting."""
    return {
        "ts": _iso(days_ago), "op": "apply", "action": "apply",
        "proposal_id": None, "scope": scope, "skill_id": f"t025-{i}",
        "new_version": 1, "reason": f"{reason_prefix}-{i}", "session": "",
        "invalidated": [],
    }


# --------------------------------------------------------------------------- #
# Declaration-surface readers (static; drift-resistant anchors)                 #
# --------------------------------------------------------------------------- #

def _method_docstring(rel: str, cls_name: str, fn_name: str) -> str:
    """Extract a method's docstring via AST — no line-number pinning."""
    tree = ast.parse((REPO / rel).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == cls_name:
            for sub in node.body:
                if isinstance(sub, ast.FunctionDef) and sub.name == fn_name:
                    doc = ast.get_docstring(sub)
                    assert doc is not None, (
                        f"{cls_name}.{fn_name} has no docstring — declaration "
                        "surface removed?")
                    return doc
    raise AssertionError(
        f"anchor missing: {cls_name}.{fn_name} not found in {rel}")


def _readme_env_section() -> str:
    text = (REPO / "README.md").read_text(encoding="utf-8")
    m = re.search(r"(?m)^##\s*Environment variables\s*$", text)
    assert m, "audit anchor missing: README '## Environment variables' section"
    rest = text[m.end():]
    nxt = re.search(r"(?m)^##\s", rest)
    return text[: m.end() + (nxt.start() if nxt else len(rest))]


def _norm(text: str) -> str:
    """Whitespace-normalized form for semantic-anchor matching across wrapped
    prose/docstrings."""
    return re.sub(r"\s+", " ", text)


# Semantic anchors — they pin the DECLARATION SEMANTICS of contracts §5 State B,
# not one exact phrasing (T024 precedent: alternations accept faithful wording).
WINDOW_ACCEPTED = re.compile(
    r"(?is)(?:accepted[-\s]?loss|window[^.\n]{0,160}accept\w*|"
    r"accept\w*[^.\n]{0,160}window)")
MAY_BE_DROPPED = re.compile(r"(?i)may be (?:dropped|lost)|can be lost")
OPT_IN_DEFAULT_ZERO = re.compile(r"(?i)opt-in")
EARLY_RETURN_ZERO = re.compile(
    r"keep_days\s*==\s*0|`0`?\s*=\s*unlimited|\bdefault[^.\n]{0,60}\b0\b")
OPERATOR_DOCS_POINTER = re.compile(r"(?i)readme|operator docs|operator-facing")
EXACTLY_ONE_STATE = re.compile(r"(?i)exactly one (?:shipped )?state")
# N-leg: the forbidden State-A overclaim family — neither declared surface may
# claim appends are serialized / loss-free against the GC rewrite while State B
# ships (if a future task flips to test-proven State A, it rewrites these
# declarations AND this module together; exactly one state ships either way).
STATE_A_OVERCLAIM = re.compile(
    r"(?i)zero[-\s](?:records?\s*)?loss|cannot be lost|never (?:be |gets? )?lost"
    r"|deadlock[- ]free|provably loss-free")

C0_VERBATIM = ("the early return gates retention-based pruning only; "
               "the FR-009 expired-marking duty (§2/§6) applies regardless "
               "of retention knobs")


# --------------------------------------------------------------------------- #
# State-B declaration legs (assertion tests per the T025 fallback text)         #
# --------------------------------------------------------------------------- #

def test_state_b_declaration_in_gc_expired_audit_docstring():
    """Module-docstring leg of the State-B declaration: ``gc_expired_audit``'s
    docstring must explicitly declare the accepted-loss window — mechanism
    (snapshot read → atomic rename), the deliberate no-scope-lock append path,
    the accepted-and-bounded character of the loss, the operator-docs pointer,
    the exactly-one-shipped-state framing, and the opt-in-only fact under the
    0 default. Plus the C-0 verbatim qualifier (the docstring discusses the
    early-return/default-path semantics, so the FR-009 marking qualification
    holds verbatim per tasks.md standing rule 3 / T001)."""
    doc = _norm(_method_docstring(
        "src/mcp_skills/store/local.py", "LocalFSBackend", "gc_expired_audit"))

    for name, pattern in (
            ("accepted-loss-window declaration", WINDOW_ACCEPTED),
            ("records-may-be-dropped mechanism statement", MAY_BE_DROPPED),
            ("opt-in-only framing", OPT_IN_DEFAULT_ZERO),
            ("defaults/early-return-at-zero statement", EARLY_RETURN_ZERO),
            ("operator-docs cross-pointer", OPERATOR_DOCS_POINTER),
            ("exactly-one-shipped-state framing", EXACTLY_ONE_STATE)):
        assert pattern.search(doc), (
            f"gc_expired_audit docstring lacks the State-B {name} — FR-008/SC-005 "
            "require the accepted-loss window declared in the module docstrings; "
            f"missing anchor: {pattern.pattern!r}")

    assert C0_VERBATIM in doc, (
        "gc_expired_audit docstring discusses retention-knob early-return semantics "
        'but omits the C-0 verbatim qualifier: "' + C0_VERBATIM + '"')

    overclaims = [m.group(0) for m in STATE_A_OVERCLAIM.finditer(doc)]
    assert not overclaims, (
        "gc_expired_audit docstring carries a State-A overclaim while State B is "
        f"the shipped state — SC-005 allows exactly one; offending: {overclaims}")


def test_state_b_declaration_in_operator_docs():
    """Operator-docs leg of the State-B declaration: README's Environment
    variables section (the knob documentation surface, shipped in the delivery
    image) must carry the accepted-loss-window declaration — local-backend
    scope, sqlite contrast, opt-in-only under the 0 default. N-leg overclaim
    ban applies to this surface too."""
    section = _norm(_readme_env_section())

    for name, pattern in (
            ("accepted-loss-window declaration", WINDOW_ACCEPTED),
            ("records-may-be-dropped mechanism statement", MAY_BE_DROPPED),
            ("opt-in-only framing", OPT_IN_DEFAULT_ZERO),
            ("local-backend scoping", re.compile(r"(?i)local backend")),
            ("sqlite no-window contrast", re.compile(r"(?i)sqlite"))):
        assert pattern.search(section), (
            "README env-var section lacks the State-B "
            f"{name} — FR-008/SC-005 require the accepted-loss window declared in "
            f"operator-facing documentation; missing anchor: {pattern.pattern!r}")

    overclaims = [m.group(0) for m in STATE_A_OVERCLAIM.finditer(section)]
    assert not overclaims, (
        "README env-var section carries a State-A overclaim while State B is the "
        f"shipped state — SC-005 allows exactly one; offending: {overclaims}")


# --------------------------------------------------------------------------- #
# Contention harness (concurrency leg FIRST per task text; standing rule 7)     #
# --------------------------------------------------------------------------- #

def _run_gc_thread(store, result_box, error_box):
    def _target():
        try:
            result_box["value"] = store.gc_expired_audit(GC_KEEP_DAYS, _iso())
        except BaseException as exc:  # surfaced, never swallowed
            error_box.append(exc)
    return threading.Thread(target=_target, name="t025-gc", daemon=True)


def test_audit_gc_contention_harness(backend, monkeypatch):
    """Barrier-synchronized append-vs-GC contention harness with IN-TEST
    contention-occurrence proof (standing rule 7 / triage-r6 P3 gate).

    Local leg: the product's own ``file_lock`` primitive is observed (wrapper
    delegating to the original — observation only, no behavior change) so the
    appender thread can fire its burst strictly AFTER the real GC scope-lock
    hold opens. Counters prove appends were actually attempted while the GC
    rewrite window was open; zero-overlap runs FAIL. End state: GC completes
    deadlock-free within the tripwire timeout, prunes exactly the aged seeds,
    every surviving line is valid JSONL, and the fresh controls survive with
    byte-identical content. Marker survival during the window is MEASURED but
    deliberately NOT asserted on local — pinning either "records are lost" or
    "nothing is ever lost" would freeze a state this task must not re-decide;
    the shipped state (accepted-loss window, declared) is gated by the two
    declaration tests above.

    Sqlite leg: deterministic injection — the test holds a second connection's
    write lock (BEGIN IMMEDIATE) open while the REAL ``gc_expired_audit`` and
    real ``append_audit`` bursts run; counters prove the appends genuinely
    blocked inside that guarded window. After release everything must complete
    (busy_timeout ≫ hold ⇒ no deadlock), prune exactly the aged rows, and —
    because WAL single-writer serializes writers at the database level — lose
    ZERO markers. That asymmetry is the shipped reality FR-008 scopes to the
    local backend; the declaration legs above are what makes it honest rather
    than silent."""
    config, service, kind = backend
    store = service.backend

    if kind == "local":
        _run_local_contention(config, store, monkeypatch)
    else:
        _run_sqlite_contention(config, store)


# --- local leg ---------------------------------------------------------------

def _run_local_contention(config, store, monkeypatch):
    import mcp_skills.store.local as local_mod

    scope_roots = {Path(str(config.home))}
    if config.project:
        scope_roots.add(Path(str(config.project)))
    audit_path = Path(str(store.scope_root("global"))) / "audit.jsonl"

    fillers = [_audit_record(i, days_ago=FILLER_AGED_DAYS, reason_prefix="t025-filler")
               for i in range(LOCAL_FILLERS)]
    controls = [_audit_record(1000 + i, reason_prefix="t025-control")
                for i in range(CONTROLS)]

    real_file_lock = local_mod.file_lock
    holds: list = []                 # [acquire_ts, release_ts|None] per scope-lock hold
    window_open = threading.Event()  # set once the GC hold is observed open
    spy_stats = {"tracked_acquires": 0}

    @contextmanager
    def spy_file_lock(path):
        p = Path(str(path))
        tracked = p.name == ".lock" and any(p.parent == root for root in scope_roots)
        with real_file_lock(path):
            if tracked:
                holds.append([time.monotonic(), None])
                spy_stats["tracked_acquires"] += 1
                window_open.set()   # fired AFTER acquisition: the hold is open NOW
            try:
                yield None
            finally:
                if tracked:
                    holds[-1][1] = time.monotonic()

    attempts: list = []              # monotonic start ts of each append attempt
    appender_error: list = []

    def _appender():
        try:
            if not window_open.wait(timeout=30):
                raise AssertionError(
                    "instrumentation never observed the GC scope-lock hold open")
            for i in range(MARKERS_LOCAL):
                attempts.append(time.monotonic())
                store.append_audit([_audit_record(i, reason_prefix="t025-marker")])
        except BaseException as exc:  # surfaced by the main thread, never swallowed
            appender_error.append(exc)

    def _seed():
        audit_path.parent.mkdir(parents=True, exist_ok=True)
        lines = [json.dumps(r, ensure_ascii=False) for r in fillers + controls]
        audit_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Observation-only wrapper (delegates to the original primitive); installed
    # via monkeypatch so the swap is auto-restored even on assertion failures.
    monkeypatch.setattr(local_mod, "file_lock", spy_file_lock)
    iterations: list = []
    for it in range(1, MAX_ITERATIONS + 1):
        holds.clear()
        window_open.clear()
        attempts.clear()
        appender_error.clear()
        spy_stats["tracked_acquires"] = 0
        _seed()

        gc_result: dict = {}
        gc_error: list = []

        t_app = threading.Thread(target=_appender, name="t025-appender", daemon=True)
        t_gc = _run_gc_thread(store, gc_result, gc_error)
        t_app.start()
        t_gc.start()

        t_app.join(timeout=JOIN_TIMEOUT_S)
        t_gc.join(timeout=JOIN_TIMEOUT_S)
        assert not t_app.is_alive() and not t_gc.is_alive(), (
            f"iteration {it}: DEADLOCK tripwire — appender/gc thread still alive "
            f"{JOIN_TIMEOUT_S}s after contention; harness cannot prove completion")
        assert not appender_error, \
            f"iteration {it}: appender failed: {appender_error!r}"
        assert not gc_error, (
            f"iteration {it}: gc_expired_audit raised under contention: {gc_error!r}")

        # --- contention-occurrence proof (standing rule 7) ------------------
        open_intervals = [(h[0], h[1]) for h in holds if h[1] is not None]
        overlap = sum(1 for ts in attempts
                      if any(lo <= ts <= hi for lo, hi in open_intervals))
        iterations.append({
            "iter": it, "tracked_acquires": spy_stats["tracked_acquires"],
            "attempts": len(attempts), "overlap_in_window": overlap,
            "removed": gc_result.get("value"),
        })
        if overlap > 0:
            break   # occurrence proven; end-state assertions below run once

    total_overlap = sum(row["overlap_in_window"] for row in iterations)
    assert total_overlap > 0, (
        f"ZERO-OVERLAP RUN after {MAX_ITERATIONS} injection iterations — standing "
        "rule 7 forbids a vacuous pass: no append attempt ever landed inside an "
        f"observed GC scope-lock hold. Counters: {iterations}")

    # --- end-state assertions (post-contention, deterministic) --------------
    for row in iterations:
        assert row["removed"] == LOCAL_FILLERS, (
            f"iteration {row['iter']}: removed={row['removed']} != seeded aged fillers "
            f"{LOCAL_FILLERS} (fresh-timestamped controls/markers are cutoff-kept, so "
            "the prune count is deterministic regardless of window landing order)")

    lines = [l for l in audit_path.read_text(encoding="utf-8").splitlines()
             if l.strip()]
    parsed = []
    for n, line in enumerate(lines, 1):
        try:
            parsed.append(json.loads(line))
        except ValueError as exc:
            raise AssertionError(
                f"audit.jsonl line {n} is not valid JSON after contended GC — torn "
                f"record leak (integrity violation): {line[:80]!r}") from exc

    for i, control in enumerate(controls):
        assert control in parsed, (
            f"fresh control record t025-control-{i} did not survive the contended GC "
            "(predates the snapshot read; cutoff-kept — survival is deterministic)")
    markers_present = sum(
        1 for r in parsed if str(r.get("reason", "")).startswith("t025-marker-"))
    # MEASURED, deliberately NOT asserted on local: marker loss inside the window
    # is the accepted State-B behavior (the declared opt-in-only loss window);
    # pinning either "records are lost" or "nothing is ever lost" would freeze a
    # state this task must not re-decide. A future State-A flip changes this
    # number without invalidating any assertion here.
    assert len(parsed) == CONTROLS + markers_present, (
        "final audit.jsonl accounting broken — integrity violation: "
        f"parsed={len(parsed)} expected controls={CONTROLS} + surviving markers="
        f"{markers_present} (all {LOCAL_FILLERS} aged fillers pruned)")


# --- sqlite leg ---------------------------------------------------------------

def _run_sqlite_contention(config, store):
    db_path = Path(str(config.data))
    aged = [_audit_record(i, days_ago=FILLER_AGED_DAYS, reason_prefix="t025-aged")
            for i in range(SQLITE_AGED_ROWS)]
    controls = [_audit_record(1000 + i, reason_prefix="t025-control")
                for i in range(CONTROLS)]
    store.append_audit(aged + controls)

    attempts_started: list = []
    markers_done_before_release = {"n": 0}
    appender_error: list = []
    done_lock = threading.Lock()

    # Deterministic injection: hold the DB write lock open from a second raw
    # connection BEFORE any worker starts, so the real GC DELETE and the real
    # append INSERTs provably contend inside one guarded window.
    holder = sqlite3.connect(str(db_path), timeout=5)
    holder.isolation_level = None          # explicit txn control, like the backend
    holder.execute("BEGIN IMMEDIATE")      # write lock acquired HERE

    def _appender():
        try:
            for i in range(MARKERS_SQLITE):
                attempts_started.append(time.monotonic())
                store.append_audit([_audit_record(i, reason_prefix="t025-marker")])
                with done_lock:
                    if release_ts["value"] is None:
                        markers_done_before_release["n"] += 1
        except BaseException as exc:
            appender_error.append(exc)

    release_ts = {"value": None}
    gc_result: dict = {}
    gc_error: list = []
    t_app = threading.Thread(target=_appender, name="t025-appender", daemon=True)
    t_gc = _run_gc_thread(store, gc_result, gc_error)
    t_app.start()
    t_gc.start()

    # Wait until contention is OBSERVED: ≥1 append attempt started inside the
    # held window AND the GC thread still in flight (its DELETE blocks on the
    # write lock; its COUNT read may pass — WAL readers don't block). Then close
    # the window and let both drain.
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if attempts_started and t_gc.is_alive():
            release_ts["value"] = time.monotonic()
            break
        time.sleep(0.02)

    holder.commit()          # empty txn — purpose is purely to RELEASE the lock
    holder.close()

    t_app.join(timeout=JOIN_TIMEOUT_S)
    t_gc.join(timeout=JOIN_TIMEOUT_S)

    assert release_ts["value"] is not None, (
        "ZERO-CONTENTION RUN — standing rule 7 forbids a vacuous pass: never observed "
        "an append attempt overlapping an in-flight GC under the held write lock. "
        f"attempts_started={len(attempts_started)}")
    assert not t_app.is_alive() and not t_gc.is_alive(), (
        f"DEADLOCK tripwire — threads still alive {JOIN_TIMEOUT_S}s after window "
        "release (busy_timeout should have drained them)")
    assert not appender_error, \
        f"appender failed under contention: {appender_error!r}"
    assert not gc_error, \
        f"gc_expired_audit raised under contention: {gc_error!r}"

    # Contention-occurrence counters (in-test proof per standing rule 7): the
    # appender's INSERTs block inside execute() for as long as the holder keeps
    # the write lock, so completions recorded BEFORE release are strictly fewer
    # than the burst size — the remainder provably waited inside the window.
    assert len(attempts_started) >= 1, "no append attempt was ever made"
    assert markers_done_before_release["n"] < MARKERS_SQLITE, (
        f"all {MARKERS_SQLITE} marker appends completed before the write-lock window "
        "closed — contention never actually occurred; standing rule 7 forbids a "
        "vacuous pass")

    # End state: exact prune count + ZERO marker loss (database-level writer
    # serialization — WAL single-writer + busy_timeout — is why sqlite has no
    # accepted-loss window and the declaration is explicitly local-scoped).
    assert gc_result.get("value") == SQLITE_AGED_ROWS, (
        f"removed={gc_result.get('value')} != aged seeds {SQLITE_AGED_ROWS}")
    rows = store._conn().execute("SELECT reason FROM audit").fetchall()
    reasons = [r["reason"] for r in rows]
    markers_present = sum(1 for r in reasons
                          if str(r).startswith("t025-marker-"))
    assert markers_present == MARKERS_SQLITE, (
        f"sqlite lost {MARKERS_SQLITE - markers_present} marker record(s) under "
        "writer contention — expected ZERO loss (WAL single-writer serialization); "
        "if this ever regresses the two-state adjudication must be revisited")
    for c in controls:
        assert c["reason"] in reasons, (
            f"fresh control record {c['reason']} vanished under contention")
    aged_gone = sum(1 for r in reasons if str(r).startswith("t025-aged-"))
    assert aged_gone == 0, "aged rows survived GC — prune predicate broken"