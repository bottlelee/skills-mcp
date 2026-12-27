"""T040 — US5 SC-014 base variant: restore dangling-dependency refusal seeds.

Governing text (frozen sources; every quoted fragment below is a byte-exact
substring of its cited artifact and sits on one physical line each — verified
by script diff against the artifact bytes before evidence runs, T031/T032/
T038/T039 precedent):

* tasks.md T040 (the authoritative task definition), body clause: "a seeded archive version whose `depends_on` declares a same-scope id that does not exist ⇒ apply refuses INSIDE the serialization boundary with `DEPENDENCY_UNRESOLVED` naming EACH unresolvable id; zero writes (no active file written, archive kept intact, no version/history row); both backends — INCLUDING for legacy archives WITHOUT a recorded digest: A6's proceed-with-warning path for byte verification NEVER exempts this check (triple-pinned spec L94/L188/L258)"
* tasks.md T040 验收 line: "named-id refusals verbatim code; archive-intact assertion; no-digest seed behaves identically to digest-bearing seed (parity + A6-never-exempts)."
* spec FR-013 Restore dependency check clause: "because a restore requires its target skill to be absent at apply time (US5 scenario 2), there is no stored base version against which entries could be exempted — every `depends_on` entry in an archived version counts as newly declared on re-ingestion"
* spec FR-013 refusal clause: "Restoring an archived version whose `depends_on` declares a same-scope id that does not exist MUST be refused at apply time inside the serialization boundary with an actionable dependency-family error (exact identifier resolved at plan stage per A9) naming each unresolvable id, and nothing may be written."
* spec FR-013 A6-interaction clause: "it is independent of digest presence — a legacy archive without a recorded content digest still takes A6's proceed-with-warning path for byte verification, but this dependency check runs regardless, so A6 never exempts an unresolvable declared dependency"
* spec US5-s5 (one of the three pins), Given/When/Then core: "**Given** an archived version whose `depends_on` declares a same-scope id that does not exist at apply time (regardless of whether the archive carries a recorded content digest — A6's proceed-with-warning path for byte verification does not exempt this check), **When** propose(restore) is applied, **Then** apply refuses inside the serialization boundary with an actionable dependency-family error naming each unresolvable id and writes nothing"
  (the sentence closes by citing FR-023's absolutism — full line at spec L94; not re-quoted here so every quotation in this module stays free of embedded quote characters)
* spec SC-014 (third pin): "a seeded archive version whose `depends_on` declares a same-scope id that does not exist is refused at apply time inside the serialization boundary with an actionable dependency-family error naming each unresolvable id, zero writes, on both backends — including for legacy archives without a recorded content digest (A6's proceed-with-warning path does not exempt the check)"
* spec SC-014 falsifiability clause: "removing FR-013's restore-dependency validation must make this test turn red."
* spec Key Entities L237 Declared dependency: "On restore re-ingestion, archive entries are newly declared by definition (a restore requires its target absent — no stored base exists), so FR-013's apply-time dependency refusal closes that seam."
* contracts/dependency-validation.md §1-C5 row: "archive `depends_on` is **newly declared by definition** (restore requires target absent ⇒ no stored base exists — Key Entities L237): every entry must resolve to an existing same-scope active skill at apply time"
* contracts/dependency-validation.md §1-C5 row (A6 interaction): "Applies **regardless of digest presence** — A6's proceed-with-warning path for byte verification never exempts this check (FR-013/US5-s5 triple-pinned L94/L188/L258; SC-014 both variants)."
* contracts/dependency-validation.md §5 Fault-precedence step 6: "in-scope existence resolution of every entry (unresolvable id ⇒ `DEPENDENCY_UNRESOLVED` naming it)"
* contracts/dependency-validation.md §5 Fault-precedence step 4: "recorded-digest verification when present (mismatch ⇒ `RESTORE_REJECTED`; missing ⇒ A6 proceed-with-warning — never a refusal source)"
* contracts/dependency-validation.md §7 zero-write discipline: "Every refusal in §1 performs all reads/validations **before** the first mutation and writes nothing on failure — no partial skill creation, no dropped stale entries, no archive removal, no status churn, no history row."
* data-model.md §2 restore-ingestion row: "archive entries are **newly declared by definition** (restore requires target absent ⇒ no stored base); every entry must resolve at apply time inside boundary"
* contracts/error-and-config-contracts.md §1.1 ``DEPENDENCY_UNRESOLVED`` row — raised_when cell: "(b) restore ingestion — an archived version's `depends_on` declares a same-scope id that does not exist, **or** the field fails to parse structurally"
* contracts/error-and-config-contracts.md §1.1 ``DEPENDENCY_UNRESOLVED`` row — guarantee cell: "message names each unresolvable/unparseable declaration explicitly; zero writes on refusal."
* contracts/error-and-config-contracts.md §1.2 placement bullet: "apply-time dependency problems on create/update(/rollback) and all restore dependency refusals (incl. parse-failure fail-closed) → `DEPENDENCY_UNRESOLVED`."
* boxer-findings F6 section header premise: 「需带外篡改前提」

§5 enumeration consumption discipline (dispatch rule): the canonical locus is
contracts/dependency-validation.md §5 「Fault precedence (pinned)」 paragraph —
consumed BY POINTER here, never re-typed. Only the two assertion-bearing step
fragments above (steps 4 and 6) are quoted where a test depends on them; this
module seeds SINGLE-FAULT archives only (no coexistence combinations — those
are T039's landed precedence module), so first-failure-wins itself is not
re-asserted here.

RED-first attribution table (observed at pre-hardening HEAD 8b27a3a; every
seeded test asserts behavior that lands with the T043→T044→T045 chain — real
pytest ids below, per-instance):

| test id | observed today | unimplemented behavior it asserts (lands at) |
|---|---|---|
| ``test_dangling_dependency_refused_naming_each_id[local-backend]`` | apply SUCCEEDS: local ``restore_skill`` extracts the structurally valid ghost list without any existence check (the restore region's only catch fires on STRUCTURAL ValueError ⇒ None — not this seed's shape), rebuilds canonical PRESERVING ``depends_on``, installs the source skill as a new version and consumes the archive dir — the dangling edge goes live with zero writes-refused | step-6 in-scope existence resolution inside the boundary ⇒ verbatim ``DEPENDENCY_UNRESOLVED`` naming EACH unresolvable id + zero writes (T044 prepare hoist, steps 5–6; FR-013/SC-014) |
| ``test_dangling_dependency_refused_naming_each_id[sqlite-backend]`` | apply SUCCEEDS: sqlite raw-copies the tampered archive bytes into skills+versions rows — no dependency resolution exists anywhere on this path at HEAD, so the dangling edge is installed exactly like local's (parity of the DEFECT today; parity of the refusal lands structurally with T045's shared prepared payload) | same step-6 refusal on both backends (T044; NFR-004 parity) |
| ``test_legacy_no_digest_dangling_refused_identically[*]`` | apply SUCCEEDS on both legs — the digest axis is inert at HEAD (no field, no verification), so the legacy no-digest shape and the digest-bearing shape behave identically today ONLY in the wrong direction: both install the dangling edge instead of refusing | step-6 refusal regardless of digest presence; A6's proceed-with-warning branch must not exempt or refuse this check (T044 steps 4+6; triple-pinned spec L94/L188/L258) |
| ``test_digest_presence_never_changes_refusal_observation[*]`` | both shape runs SUCCEED identically (proceed observations equal — parity holds vacuously at HEAD); the must-refuse gate fires red on root-cause absence first, carrying both observations in its message | the 「identically」 criterion: normalized refusal observations of digest-bearing and legacy shapes must be EQUAL once the check exists (T044 step 6 + T043 digest field era-independence); this gate's asymmetry teeth materialize post-T044 — SC-014 falsifiability rides per-shape on tests 1/2 |

Design decisions recorded (construction reasons, dispatch-required):

1. Structural boundary vs T041 (duplicate-drift prevention): every seed here
   uses a STRUCTURALLY VALID flow-list ``depends_on`` whose entries are valid
   slugs but ABSENT from the store — exactly the fault class named in the task
   text ("a same-scope id that does not exist"). Non-list values / non-str
   entries / invalid-slug entries (the ``parse_depends_on_value`` raise
   conditions) are T041's unparseable-archive variant and are NEVER seeded
   here; the surgery gate below asserts parse-validity through the product's
   own parser so this boundary is machine-checked, not just documented. No
   co-seeded precedence foils either — those combos are T039's landed module;
   single-fault isolation is what makes every DEPENDENCY_UNRESOLVED demanded
   here attributable to step 6 and nothing else.

2. Single-fault attribution (per test): identity intact (frontmatter ``name``
   untouched = storage-key slug ⇒ §5 step 3 passes), target absent after the
   delete-archive step (step 2 passes), structure parse-clean (step 5 clean by
   construction — see decision 1). The digest axis is controlled per leg:
   test 1 records a MATCHING digest AFTER surgery (sha(stored)==recorded ⇒
   step 4 cannot be this seed's failure source); test 2 CLEARS the recorded
   digest to the era-independent legacy shape under either schema era (§5
   step 4: missing is "never a refusal source", so step 4 branches to A6
   proceed-with-warning and cannot refuse). The only possible first failing
   prepare step in a conforming implementation is therefore step 6 — exactly
   the seam this task owns.

3. 「EACH」 naming criterion (carrier decision disclosed): no frozen artifact
   pins message WORDING; the catalog obligation is "message names each
   unresolvable/unparseable declaration explicitly". Machine-checkable proxy:
   an INDIVIDUAL containment assertion per seeded ghost id over the error
   message, with TWO ghosts in every seed — a first-id-only implementation
   fails the second ghost's individual assert (non-vacuous against exactly the
   misreading the task text forbids). Same carrier-decision class as T038's
   A6 warning-surface note / T039 decision 4: residual risk recorded, not
   silently widened. The raised CODE is asserted verbatim ``DEPENDENCY_UNRESOLVED``
   (A9 binding name; catalog §1.2 placement bullet pins it for ALL restore
   dependency refusals), never the ``RESTORE_REJECTED`` family — the two are
   kept separate by contract "so clients can discriminate fault families without parsing messages".

4. Identical-behavior parity criterion (test 3, the acceptance line's core):
   normalize each apply's observable outcome to {outcome-class ∈ refused |
   proceeded, verbatim code when refused, frozenset of seeded ghost ids found
   in the message} and require STRICT EQUALITY across the digest axis within
   one backend instance (two independent archives so no op consumes what
   another needs — at HEAD a successful apply consumes the local archive dir,
   which would otherwise entangle shape B). The equality gate has teeth no
   per-shape containment assertion has: it catches SHAPE-DEPENDENT naming
   drift (e.g. digest-bearing names both ghosts while legacy names only the
   first — each per-shape test passes alone) and outcome-class splits (the
   exact A6-exemption defect shape). Honest limitation recorded: at HEAD both
   shapes proceed identically, so parity holds vacuously and the must-refuse
   gate fires red on root-cause absence FIRST; SC-014 falsifiability
   ("removing FR-013's restore-dependency validation must make this test turn
   red") is carried per-shape by tests 1/2 — removal turns every leg here red
   because the refusal gates pytest.fail on silent success.

5. 「INSIDE the serialization boundary」 encoding (observable pin): a refused
   apply raises with NOTHING committed anywhere — full-store snapshots around
   each op prove byte-invariance (local: every file under both scope roots;
   sqlite: all-six-table row dumps ⇒ no active file, no version/history row,
   no audit/archive/status churn by construction), the proposal stays
   live-pending, and the archive stays intact/unconsumed. The mechanism-level
   hoist into lock/transaction interior ahead of every backend write lands at
   T044 (``_prepare_restore`` "executed BEFORE any write and INSIDE the apply serialization boundary" per its task text); pinning that mechanism is not
   black-box-observable by design and belongs to no seed in this family.

6. A6-never-exempts double gate (test 2): BOTH defect directions are named on
   their own failure paths with the triple-pin citations attached — refusing a
   legacy archive because its digest is MISSING violates §5 step 4 ("never a
   refusal source"); PROCEEDING past an unresolvable declared dependency to
   install it violates "this dependency check runs regardless, so A6 never
   exempts an unresolvable declared dependency" (and SC-014's parenthetical).

7. Considered-and-NOT-asserted: whether the A6 proceed-with-warning surface
   also rides an operation that is doomed to refuse at step 6 (warning emitted,
   then refusal) — no frozen artifact pins warning-carrier behavior for a
   refused op (the A6 warning obligation itself is T038 t5's pin on a SUCCESSFUL
   legacy restore), so this module asserts only the raised code + naming. Also
   not asserted: propose-side behavior for dangling deps — FR-013/SC-014 are
   apply-time obligations and ``_propose_restore`` is a pure key lookup at HEAD
   (staleness codes remain untouched elsewhere per A8); every refusal here is
   seeded apply-side, matching SC-014's "refused at apply time".

Out-of-band premise (why fixtures touch stored records directly): same family
as the T038/T039 modules — archives only snapshot validated bytes and dangling
ids cannot survive legitimate ingest into an archive (create/update declarations
are gated by propose-time existence validation, FR-003 landed; deleting a
depended-on skill requires force + companion coverage), so an archived version
whose ``depends_on`` declares same-scope-absent ids at apply time is reachable
ONLY via out-of-band tampering — boxer-findings F6's 「需带外篡改前提」 framing.
Direct record surgery is therefore the attack surface itself; everything up to
each seeded fault runs through product APIs (create → delete-archive via
propose+apply). The sqlite digest-column fixture mirrors T043's persisted
additive-nullable shape behind a PRAGMA guard ⇒ every seed stays valid before
AND after that migration lands; assertions target product behavior, never the
schema mechanism.

Dual-backend: every test rides ``tests/conftest.py::backend`` (local + sqlite);
observable divergence between the legs would itself be a defect (NFR-004). Zero
skip/skipif markers; no environment-conditional exits. C-0 citation rule NOT
engaged (no lifecycle-contracts §5 retention semantics discussed, no GC invoked
by this module). Standing rule 7 N/A: single-threaded deterministic constructions
only. A9 names verbatim per standing rule 2: ``DEPENDENCY_UNRESOLVED`` /
``RESTORE_REJECTED`` / ``content_sha256`` asserted as exact strings — no
re-derivation, no renaming. T058 removal-probe row (e) designates this module's
base variant + T041's unparseable variant as the mutation target for "remove
FR-013 restore dependency validation incl. parse-fail branch".
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

import pytest

from mcp_skills.service import ServiceError
from mcp_skills.store.skill import parse_depends_on_value, split_markdown
from tests.helpers import build_skill_content, valid_skill_body


# --- contract vocabulary pins (A9 / standing rule 2: verbatim, no re-derivation)

DEPENDENCY_UNRESOLVED = "DEPENDENCY_UNRESOLVED"   # error catalog §1.1 binding name —
                                                  # §1.2 placement bullet scopes ALL
                                                  # restore dependency refusals here
RESTORE_REJECTED = "RESTORE_REJECTED"             # the NEVER-merged sibling family
                                                  # (§5 step 4 defect direction in test 2)
DIGEST_FIELD = "content_sha256"                   # data-model §5 field name

# The seeded fault: a STRUCTURALLY VALID dependency list of ids absent from the
# store (decision 1 — T041's structural-defect class is never seeded here).
GHOST_IDS = ("ghost-dep-a", "ghost-dep-b")


# --- seeding helpers (house pattern, T038/T039 sibling modules: everything up
#     to the seeded fault runs through the service API; surgery only on records)

def _seed(service, scope: str, slug: str):
    """Create + apply a skill so an archive/delete flow has a live source."""
    content = build_skill_content(slug, f"description of {slug}", [],
                                  valid_skill_body(), scope=scope)
    p = service.propose(action="create", scope=scope, skill_id=slug,
                        content=content, reason=f"seed {slug}")
    assert p["ok"], p
    res = service.apply(p["proposal_id"], session="t040-seed")
    assert res["ok"], res


def _archive_via_delete(service, scope: str, slug: str) -> str:
    """Delete ``slug`` through the ordinary propose+apply flow so a real archive
    entry exists; returns its storage key (``<slug>__<stamp>`` shape). The target
    is ABSENT afterwards — restore's precondition and FR-013's newly-declared
    premise (§1-C5: "restore requires target absent ⇒ no stored base exists")."""
    d = service.propose(action="delete", scope=scope, skill_id=slug,
                        reason=f"archive {slug}")
    assert d["ok"], d
    res = service.apply(d["proposal_id"], session="t040-seed")
    assert res["ok"], res
    keys = [a["key"] for a in service.backend.list_archives(scope)
            if a["slug"] == slug]
    assert len(keys) == 1, f"expected exactly one archive for {slug!r}: {keys}"
    return keys[0]


def _propose_restore(service, scope: str, slug: str) -> str:
    """propose(action=restore) is a pure key lookup + presence check at HEAD and
    must keep succeeding for every seeded fault here (all refusals are apply-side;
    decision 7 — FR-013/SC-014 pin the APPLY-time seam)."""
    p = service.propose(action="restore", scope=scope, skill_id=slug,
                        reason=f"restore {slug}")
    assert p["ok"], p
    return p["proposal_id"]


# --- out-of-band archive surgery (the F6 attack surface; decision 1 gate) ------

def _tamper_frontmatter_lines(text: str) -> list[str]:
    """Split canonical content into (frontmatter lines incl. both ``---``
    fences, body); asserted shape guard so every surgery below edits exactly
    one region and can never cause incidental parse breakage."""
    lines = text.split("\n")
    assert lines[0] == "---", "expected canonical frontmatter-first content"
    end = next(i for i in range(1, len(lines)) if lines[i] == "---")
    return lines[:end + 1], lines[end + 1:]


def _join_parts(fm_lines: list[str], body_lines: list[str]) -> str:
    return "\n".join(fm_lines + body_lines)


def _add_ghost_deps(text: str, ghosts=GHOST_IDS) -> str:
    """THE seeded fault (decision 1): insert ONE raw frontmatter line declaring a
    structurally valid ``depends_on`` list of ids absent from the store — just
    before the closing fence so every other byte stays identical.

    Gate asserts through the product's OWN parser that the value parses to
    exactly ``ghosts`` (parse_depends_on_value semantics per data-model §2:
    ordered, deduped list of valid-slug strings) and that identity/
    description/tags are untouched — this module may only ever seed the
    ABSENT-ID fault class, never T041's structural classes; a slip here would
    fail this gate loudly at authoring/evidence time."""
    fm, body = _tamper_frontmatter_lines(text)
    dep_line = "depends_on: [" + ", ".join(ghosts) + "]"
    out = _join_parts(fm[:-1] + [dep_line, fm[-1]], body)
    assert out != text, "surgery did not change the archive content"
    parsed = split_markdown(out)
    parsed_ids = parse_depends_on_value(parsed.frontmatter.get("depends_on"))
    assert parsed_ids == list(ghosts), (
        f"surgery gate: archived depends_on must parse (product parser, "
        f"structurally valid — T041 boundary) to exactly {list(ghosts)!r}, "
        f"got {parsed_ids!r}")
    before = split_markdown(text).frontmatter
    after = {k: v for k, v in parsed.frontmatter.items() if k != "depends_on"}
    assert before == after, (
        "dep surgery must not touch any other frontmatter key — identity "
        "stays intact so §5 step 3 cannot be this seed's failure source")
    assert all(g not in parsed.body for g in ghosts), (
        "no incidental body collision with a ghost id")
    return out


def _local_archive_paths(backend, scope: str, key: str):
    adir = Path(backend.scope_root(scope)) / "archive" / key
    return adir, adir / "skill.md", adir / "_meta.json"


def _tamper_local_archive(backend, scope: str, key: str, transform) -> None:
    _adir, sm, _meta = _local_archive_paths(backend, scope, key)
    assert sm.is_file(), f"archive skill.md missing for {key!r}"
    sm.write_text(transform(sm.read_text(encoding="utf-8")), encoding="utf-8")


def _sqlite_archived_row(service, scope: str, key: str):
    conn = service.backend._conn()   # house pattern (T026/T037 surgery precedent)
    return conn.execute(
        "SELECT * FROM archived WHERE scope=? AND key=?", (scope, key)).fetchone()


def _tamper_sqlite_archive(service, scope: str, key: str, transform) -> None:
    row = _sqlite_archived_row(service, scope, key)
    assert row is not None, f"archive row missing for {key!r}"
    conn = service.backend._conn()
    conn.execute("UPDATE archived SET content=? WHERE scope=? AND key=?",
                 (transform(row["content"]), scope, key))
    conn.commit()


def _apply_archive_surgery(service, kind: str, scope: str, key: str, transform):
    """Backend-dispatched archive-content surgery; returns the post-surgery
    stored content for caller-side gate arithmetic."""
    if kind == "local":
        _tamper_local_archive(service.backend, scope, key, transform)
        _adir, sm, _meta = _local_archive_paths(service.backend, scope, key)
        return sm.read_text(encoding="utf-8")
    _tamper_sqlite_archive(service, scope, key, transform)
    row = _sqlite_archived_row(service, scope, key)
    assert row is not None
    return row["content"]


def _record_digest_of_stored_bytes(service, kind: str, scope: str, key: str) -> None:
    """Seed a recorded digest that MATCHES the currently stored archived bytes.

    local: additive ``content_sha256`` key in ``_meta.json``; sqlite: value for
    ``archived.content_sha256``, adding the column via the same guarded
    PRAGMA-check shape T043 will migrate with when it is still absent (HEAD
    predates the field). Mirrors data-model §2's restore-ingestion era and the
    sibling modules' fixture: recorded AFTER surgery so step-4 verification
    passes cleanly and the single fault stays uniquely step 6 (decision 2).
    Era-independent: pre-T043 this is the only way such an archive can exist;
    post-T043 it reproduces what product ``archive_skill`` writes for
    unmodified bytes."""
    if kind == "local":
        backend = service.backend
        _adir, sm, meta_path = _local_archive_paths(backend, scope, key)
        assert sm.is_file(), f"archive skill.md missing for {key!r}"
        digest = hashlib.sha256(sm.read_bytes()).hexdigest()
        meta = {}
        if meta_path.is_file():
            try:
                loaded = json.loads(meta_path.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                loaded = None
            if isinstance(loaded, dict):
                meta = loaded
        meta[DIGEST_FIELD] = digest
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2),
                             encoding="utf-8")
    else:
        row = _sqlite_archived_row(service, scope, key)
        assert row is not None, f"archive row missing for {key!r}"
        digest = hashlib.sha256(row["content"].encode("utf-8")).hexdigest()
        conn = service.backend._conn()
        cols = [r[1] for r in conn.execute("PRAGMA table_info(archived)")]
        if DIGEST_FIELD not in cols:
            # Fixture-side mirror of T043's additive nullable column (the
            # guarded connect-time migration shape); assertions below target
            # product behavior, never this schema mechanism.
            conn.execute(f"ALTER TABLE archived ADD COLUMN {DIGEST_FIELD} TEXT")
        conn.execute(
            f"UPDATE archived SET {DIGEST_FIELD}=? WHERE scope=? AND key=?",
            (digest, scope, key))
        conn.commit()


def _clear_recorded_digest(service, kind: str, scope: str, key: str) -> None:
    """Force the LEGACY shape — no recorded digest present under EITHER schema
    era (sibling-module precedent): pre-T043 this is native; post-T043 a real
    legacy row carries NULL / lacks the key entirely. Keeps test 2's A6
    precondition valid when the migration lands and new archives self-record."""
    if kind == "local":
        backend = service.backend
        _adir, _sm, meta_path = _local_archive_paths(backend, scope, key)
        if meta_path.is_file():
            try:
                loaded = json.loads(meta_path.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                loaded = None
            if isinstance(loaded, dict) and DIGEST_FIELD in loaded:
                del loaded[DIGEST_FIELD]
                meta_path.write_text(
                    json.dumps(loaded, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    else:
        conn = service.backend._conn()
        cols = [r[1] for r in conn.execute("PRAGMA table_info(archived)")]
        if DIGEST_FIELD in cols:
            conn.execute(
                f"UPDATE archived SET {DIGEST_FIELD}=NULL "
                "WHERE scope=? AND key=?", (scope, key))
            conn.commit()


def _recorded_digest_now(service, kind: str, scope: str, key: str):
    """The recorded digest value currently stored for this archive (None when
    absent) — reads the raw record surface, not product behavior."""
    if kind == "local":
        meta_path = _local_archive_paths(service.backend, scope, key)[2]
        if not meta_path.is_file():
            return None
        try:
            loaded = json.loads(meta_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            return None
        return loaded.get(DIGEST_FIELD) if isinstance(loaded, dict) else None
    row = _sqlite_archived_row(service, scope, key)
    cols = [r[1] for r in service.backend._conn().execute("PRAGMA table_info(archived)")]
    if row is None or DIGEST_FIELD not in cols:
        return None
    try:
        return row[DIGEST_FIELD]
    except (IndexError, KeyError):
        return None


# --- full-store snapshots (zero-write evidence; sibling-module pattern — spans
#     active files, the archive itself, and version/history/audit rows) ---------

_SQLITE_TABLES = ("skills", "versions", "runs", "proposals", "audit", "archived")


def _store_snapshot(service, kind: str) -> dict:
    """Committed store state across EVERY surface this family's refusals must
    not move: local = every file under both scope roots (skills/, archive/,
    proposals/, audit.jsonl, index.md …); sqlite = full row dumps of all six
    tables in insertion order."""
    if kind == "local":
        files: dict[str, bytes] = {}
        for name, root in (("home", service.backend.home),
                           ("project", service.backend.project)):
            if root is None or not Path(root).is_dir():
                continue
            for p in sorted(Path(root).rglob("*")):
                # OQ-012 (r051 adjudication): skip advisory lock scaffolding — 0-byte flocks
                # materialized by file_lock's open(path, "a+") (store/lock.py:20; acquired at
                # store/local.py L159 per-skill / L166 scope-level) inside apply()'s pre-write
                # lock chain. Not store state: excluding them keeps the sweep aligned with its
                # five disciplines' intent (no partial skill creation, no dropped stale entries,
                # no archive removal, no status churn, no history row).
                if p.name == ".lock":
                    continue
                if p.is_file():
                    files[f"{name}/{p.relative_to(root)}"] = p.read_bytes()
        return {"files": files}
    tables: dict[str, list[dict]] = {}
    conn = service.backend._conn()
    for t in _SQLITE_TABLES:
        rows = conn.execute(f"SELECT * FROM {t} ORDER BY rowid").fetchall()
        tables[t] = [dict(r) for r in rows]
    return {"tables": tables}


def _snapshot_diff_summary(before: dict, after: dict) -> list[str]:
    problems: list[str] = []
    if "files" in before:
        b_files, a_files = before["files"], after["files"]
        for rel in sorted(set(b_files) | set(a_files)):
            bv, av = b_files.get(rel), a_files.get(rel)
            if bv == av:
                continue
            if bv is None:
                problems.append(f"{rel}: appeared ({len(av)} bytes)")
            elif av is None:
                problems.append(f"{rel}: vanished")
            else:
                problems.append(f"{rel}: changed {len(bv)}→{len(av)} bytes")
    else:
        for t in _SQLITE_TABLES:
            b_rows, a_rows = before["tables"][t], after["tables"][t]
            if b_rows == a_rows:
                continue
            b_ser = Counter(json.dumps(r, sort_keys=True) for r in b_rows)
            a_ser = Counter(json.dumps(r, sort_keys=True) for r in a_rows)
            gone = list((b_ser - a_ser).elements())[:3]
            new = list((a_ser - b_ser).elements())[:3]
            problems.append(
                f"table {t}: {len(b_rows)}→{len(a_rows)} rows; "
                f"gone≈{[g[:160] for g in gone]}; new≈{[n[:160] for n in new]}")
    return problems


def _assert_zero_write_store(before: dict, service, kind: str, *, event: str):
    """Acceptance-critical sweep: a refused apply writes NOTHING anywhere —
    dep-validation §7 zero-write discipline (「no partial skill creation, no dropped stale entries, no archive removal, no status churn, no history row」) + T040 验收 (no active file written, archive kept intact, no version/history row)."""
    after = _store_snapshot(service, kind)
    problems = _snapshot_diff_summary(before, after)
    assert not problems, (
        f"{event}: a refused restore must write NOTHING to the store "
        "(dep-validation §7 zero-write discipline), but the following surfaces "
        f"moved ({len(problems)}): " + "; ".join(problems[:24]))


def _archive_fingerprint(service, kind: str, scope: str, key: str) -> dict:
    """Named 'archive kept intact' evidence (T040 验收 wording), separate from
    the generic sweep so a failure message points straight at the archive."""
    if kind == "local":
        backend = service.backend
        adir, sm, meta_path = _local_archive_paths(backend, scope, key)
        return {
            "dir_exists": adir.is_dir(),
            "skill_md": sm.read_bytes() if sm.is_file() else None,
            "meta_json": meta_path.read_bytes() if meta_path.is_file() else None,
            "listed": [a["key"] for a in backend.list_archives(scope)],
        }
    row = _sqlite_archived_row(service, scope, key)
    listed = [a["key"] for a in service.backend.list_archives(scope)]
    return {"row": dict(row) if row is not None else None, "listed": listed}


def _assert_still_pending(service, pid: str):
    rec = service.get_proposal(pid)
    assert rec is not None, f"proposal {pid} vanished from the store"
    assert rec["status"] == "pending", (
        f"a refused apply must leave its own proposal pending, got {rec['status']!r}")
    assert rec.get("applied_at") is None, (
        f"refused apply set applied_at={rec.get('applied_at')!r}")


# --- refusal capture + gates (T031/T038/T039 gate-helper pattern; decision 4's
#     normalization lives in _capture_apply_checked/_observation so tests 1–3
#     share one observable-outcome vocabulary) ------------------------------------

def _capture_apply_checked(service, pid: str):
    """(kind, payload) for one apply: ('refused', ServiceError) or
    ('proceeded', result-dict). Captures WITHOUT failing — the shared primitive
    behind every gate below and test 3's parity comparison; centralizing it
    guarantees both of test 3's captures are formed identically."""
    try:
        return ("proceeded", service.apply(pid, session="t040"))
    except ServiceError as e:
        return ("refused", e)


def _observation(outcome_payload, ghosts=GHOST_IDS) -> dict:
    """Normalize one apply's observable outcome (decision 3/4): refusal carries
    the verbatim code + frozenset of seeded ghost ids found in the message;
    success collapses to a bare class token (result-dict internals — version
    numbers, timestamps — are NOT part of this check's observable contract)."""
    kind, payload = outcome_payload
    if kind == "refused":
        e: ServiceError = payload
        return {
            "outcome": "refused",
            "code": e.code,
            "named_ghosts": frozenset(g for g in ghosts if g in e.message),
        }
    result = payload
    return {"outcome": "proceeded", "result_keys": sorted(result.keys())}


def _assert_dep_refusal(captured, *, event: str, extra_context: tuple[str, ...] = ()):
    """The module's refusal gate. apply must have raised ``ServiceError`` with
    the verbatim code ``DEPENDENCY_UNRESOLVED``; a silent success fails the test
    immediately with a divergence summary naming what the un-hardened path did
    instead — this is exactly how SC-014 falsifiability ("removing FR-013's
    restore-dependency validation must make this test turn red") bites: removal
    lands every leg in this branch."""
    kind, payload = captured
    ctx = ("\n  " + "\n  ".join(extra_context)) if extra_context else ""
    if kind != "refused":
        result = payload
        pytest.fail(
            f"{event}: apply MUST be refused inside the serialization boundary "
            f"with {DEPENDENCY_UNRESOLVED} naming EACH unresolvable id and write "
            f"nothing (FR-013 restore-dependency clause / SC-014), but it "
            f"SUCCEEDED with result={result!r}{ctx}")
    e: ServiceError = payload
    assert e.code == DEPENDENCY_UNRESOLVED, (
        f"{event}: expected verbatim code {DEPENDENCY_UNRESOLVED!r} — catalog "
        f"§1.2 placement bullet scopes ALL restore dependency refusals to this "
        f"single shared identifier, kept separate from {RESTORE_REJECTED!r} so "
        f"clients can discriminate fault families without parsing messages — "
        f"got {e.code!r}: {e.message}{ctx}")
    return e


def _assert_names_each(e: ServiceError, ghosts=GHOST_IDS, *, event: str):
    """Decision 3's criterion, enforced as INDIVIDUAL per-id assertions (not one
    combined check) so the failing assert names the exact ghost an implementation
    skipped — non-vacuous against first-only naming."""
    for g in ghosts:
        assert g in e.message, (
            f"{event}: the refusal must name EACH unresolvable id explicitly "
            f"(catalog guarantee: 'message names each unresolvable/unparseable "
            f"declaration explicitly'; task text: naming EACH unresolvable id) — "
            f"but {g!r} is missing from the message: {e.message!r}")


# --- fixture-shape builders shared by all three tests ---------------------------

def _seed_dangling_archive(service, kind: str, scope: str, slug: str, *,
                           with_digest: bool):
    """Create → delete-archive (product APIs) → ghost-dep surgery (out-of-band
    premise). Returns (key, stored_content_after_surgery). The digest axis is
    set here so tests 1/2 differ ONLY in this parameter."""
    _seed(service, scope, slug)
    key = _archive_via_delete(service, scope, slug)
    assert service.backend.get_skill(scope, slug) is None, (
        f"precondition: {slug} must be absent after the delete-archive step — "
        "the §1-C5 premise of this whole family (restore requires target "
        "absent ⇒ no stored base exists)")

    stored = _apply_archive_surgery(
        service, kind, scope, key, lambda t: _add_ghost_deps(t))
    if with_digest:
        # Record AFTER surgery over the stored (tampered) bytes ⇒ recorded ==
        # sha(stored); step 4 cannot be this seed's failure source (decision 2).
        _record_digest_of_stored_bytes(service, kind, scope, key)
        digest = _recorded_digest_now(service, kind, scope, key)
        assert digest and len(digest) == 64, (
            f"seed precondition: {DIGEST_FIELD} must be recorded at seed time")
        assert hashlib.sha256(stored.encode("utf-8")).hexdigest() == digest, (
            "seed precondition: recorded digest must MATCH the stored bytes so "
            "the sole co-seeded candidate for refusal is the step-6 existence "
            "fault")
    else:
        # Era-independent legacy shape under either schema era: A6's precondition.
        _clear_recorded_digest(service, kind, scope, key)
        assert _recorded_digest_now(service, kind, scope, key) is None, (
            "seed precondition: the legacy leg must carry NO recorded digest")

    # Unresolvability gates: every ghost id genuinely absent from this store at
    # apply time — the fault has to be real, not shadowed by a seeded skill.
    for g in GHOST_IDS:
        assert service.backend.get_skill(scope, g) is None, (
            f"precondition: {g!r} must not exist — the declared dependency "
            "fault requires it genuinely unresolvable at apply time")
    return key, stored


# --- 1. SC-014 base variant: digest-bearing seed, EACH-id naming ---------------

def test_dangling_dependency_refused_naming_each_id(backend):
    """tasks.md T040 body clause verbatim: 「a seeded archive version whose `depends_on` declares a same-scope id that does not exist ⇒ apply refuses INSIDE the serialization boundary with `DEPENDENCY_UNRESOLVED` naming EACH unresolvable id; zero writes (no active file written, archive kept intact, no version/history row)」 — here in its digest-bearing shape (§5 step 4 records-and-verifies cleanly; decision 2's single-fault isolation leaves step 6 as the ONLY possible first failure). Two ghosts are seeded so 'EACH' is falsifiable against first-only naming (decision 3); the boundary encoding is observable zero-write atomicity + live-pending + unconsumed archive (decision 5)."""
    config, service, kind = backend
    scope = "global"
    key, _stored = _seed_dangling_archive(service, kind, scope, "e-skill",
                                          with_digest=True)

    pid = _propose_restore(service, scope, "e-skill")
    _assert_still_pending(service, pid)
    archive_before = _archive_fingerprint(service, kind, scope, key)
    before = _store_snapshot(service, kind)

    e = _assert_dep_refusal(
        _capture_apply_checked(service, pid),
        event="dangling-dependency restore (digest-bearing seed; SC-014 base "
              "variant / §5 step 6)",
        extra_context=(
            "spec US5-s5 (L94): apply refuses inside the serialization boundary "
            "with an actionable dependency-family error naming each unresolvable "
            "id and writes nothing — upholding FR-023's absolutism against new "
            "dangling edges by any path (full line quoted in this module's docstring).",))
    _assert_names_each(e, event="digest-bearing dangling-dependency refusal")

    # Zero-write sweep + named sub-assertions per the acceptance wording.
    _assert_zero_write_store(before, service, kind,
                             event="refused dangling-dependency restore")
    assert _archive_fingerprint(service, kind, scope, key) == archive_before, (
        "the seeded archive must stay intact and unconsumed on refusal "
        "(dep-validation §7: no archive removal; T040 验收: archive kept intact)")
    # The recorded digest itself is untouched by the refusal — step-6 resolution
    # never rewrites archive records (sibling-module precedent).
    assert _recorded_digest_now(service, kind, scope, key) is not None, (
        "the recorded digest must survive the refusal untouched")
    assert service.backend.get_skill(scope, "e-skill") is None, (
        "a refused restore must not install the dangling-dependency-carrying "
        "payload as an active skill (no active file written)")
    _assert_still_pending(service, pid)


# --- 2. A6-never-exempts: legacy no-digest seed behaves identically ------------

def test_legacy_no_digest_dangling_refused_identically(backend):
    """T040 acceptance line: 「no-digest seed behaves identically to digest-bearing seed (parity + A6-never-exempts)」 — the LEGACY leg of that pair, double-gated per decision 6 against BOTH defect directions with the triple-pin citations attached (spec L94 US5-s5 / L188 FR-013 / L258 SC-014). Seed identical to test 1 except the recorded digest is cleared to the era-independent legacy shape; §5 step 4 then branches A6 proceed-with-warning ("never a refusal source") and step 6 must still refuse. The same-instance EQUALITY carrier lives in test 3."""
    config, service, kind = backend
    scope = "global"
    key, _stored = _seed_dangling_archive(service, kind, scope, "e-skill",
                                          with_digest=False)

    pid = _propose_restore(service, scope, "e-skill")
    _assert_still_pending(service, pid)
    archive_before = _archive_fingerprint(service, kind, scope, key)
    before = _store_snapshot(service, kind)

    captured = _capture_apply_checked(service, pid)
    # Triple-pin citation block: lead-in is annotation; every labeled fragment
    # below is a byte-exact substring of its named artifact (checker-enforced).
    ctx = (
        "TRIPLE PIN — A6's proceed-with-warning path for byte verification NEVER "
        "exempts this check (spec L94/L188/L258):",
        "spec US5-s5: regardless of whether the archive carries a recorded "
        "content digest — A6's proceed-with-warning path for byte verification "
        "does not exempt this check",
        "spec FR-013: it is independent of digest presence — a legacy archive "
        "without a recorded content digest still takes A6's proceed-with-warning "
        "path for byte verification, but this dependency check runs regardless, "
        "so A6 never exempts an unresolvable declared dependency",
        "spec SC-014: including for legacy archives without a recorded content "
        "digest (A6's proceed-with-warning path does not exempt the check)",
    )
    e = _assert_dep_refusal(
        captured,
        event="legacy no-digest dangling-dependency restore (§5 step 6 after "
              "the A6 proceed branch)",
        extra_context=ctx)
    # Decision-6 direction (a): refusing here is only acceptable as the
    # DEPENDENCY refusal — any RESTORE_REJECTED would mean a missing digest
    # itself refused, violating §5 step 4. _assert_dep_refusal already pins the
    # code verbatim; make the misrefusal reading explicit if it ever fires.
    _assert_names_each(e, event="legacy no-digest dangling-dependency refusal")

    _assert_zero_write_store(before, service, kind,
                             event="refused legacy dangling-dependency restore")
    assert _archive_fingerprint(service, kind, scope, key) == archive_before, (
        "the seeded legacy archive must stay intact and unconsumed on refusal "
        "(dep-validation §7: no archive removal; T040 验收: archive kept intact)")
    assert service.backend.get_skill(scope, "e-skill") is None, (
        "a refused restore must not install the dangling-dependency-carrying "
        "legacy payload as an active skill — proceeding past an unresolvable "
        "declared dependency would be exactly what A6 never exempts")
    _assert_still_pending(service, pid)


# --- 3. Parity carrier: digest presence must not change the observation --------

def test_digest_presence_never_changes_refusal_observation(backend):
    """The acceptance line's 「behaves identically」 pinned DIRECTLY (decision
    4's criterion): two independent archives in ONE backend instance carrying
    the SAME structurally valid ghost-dep fault, differing ONLY in recorded-
    digest presence; each apply is captured and normalized to {outcome class,
    verbatim code, frozenset of named ghosts} — the observations must be STRICTLY
    EQUAL. This equality gate catches what per-shape containment assertions
    cannot: shape-dependent naming drift (legacy names fewer ids) and outcome-
    class splits (the A6-exemption defect proper). At HEAD both shapes proceed
    identically — parity holds vacuously and the must-refuse gates fire red on
    root-cause absence first; SC-014 falsifiability is carried per-shape by
    tests 1/2, this gate's teeth materialize post-T044."""
    config, service, kind = backend
    scope = "global"
    # Two independent archives — at HEAD a SUCCESSFUL apply consumes the local
    # archive dir (shutil.rmtree), which would otherwise entangle shape B with
    # shape A's evidence.
    key_a, _ = _seed_dangling_archive(service, kind, scope, "src-one",
                                      with_digest=True)
    key_b, _ = _seed_dangling_archive(service, kind, scope, "src-two",
                                      with_digest=False)

    pid_a = _propose_restore(service, scope, "src-one")
    pid_b = _propose_restore(service, scope, "src-two")

    before_a = _store_snapshot(service, kind)
    cap_a = _capture_apply_checked(service, pid_a)
    obs_a = _observation(cap_a)

    before_b = _store_snapshot(service, kind)
    cap_b = _capture_apply_checked(service, pid_b)
    obs_b = _observation(cap_b)

    # Lead-in annotations carry no artifact quotes; the two labeled fragments
    # are byte-exact substrings of tasks.md T040 验收 and dep-validation §1-C5.
    ctx = (
        f"digest-bearing observation: {obs_a!r}",
        f"legacy no-digest observation: {obs_b!r}",
        "tasks.md T040 验收: named-id refusals verbatim code; archive-intact "
        "assertion; no-digest seed behaves identically to digest-bearing seed "
        "(parity + A6-never-exempts).",
        "dep-validation §1-C5: Applies **regardless of digest presence** — A6's "
        "proceed-with-warning path for byte verification never exempts this "
        "check (FR-013/US5-s5 triple-pinned L94/L188/L258; SC-014 both variants).",
    )
    # (a) Per-shape must-refuse gates (SC-014 falsifiability rides these too).
    e_a = _assert_dep_refusal(cap_a, event="parity shape A (digest-bearing)",
                              extra_context=ctx)
    e_b = _assert_dep_refusal(cap_b, event="parity shape B (legacy no-digest)",
                              extra_context=ctx)
    # (b) The parity criterion itself — strict equality of normalized
    #     observations across the digest axis.
    assert obs_a == obs_b, (
        "PARITY VIOLATION: the same dangling-dependency fault must produce an "
        "IDENTICAL observable refusal with and without a recorded digest — but "
        f"the observations differ:\n  digest-bearing: {obs_a!r}\n  legacy:      "
        f"{obs_b!r}" + "\n  " + "\n  ".join(ctx))

    # Zero-write sweeps around BOTH ops (each snapshot immediately precedes its
    # apply; surgeries all happened up front) + named sub-assertions.
    _assert_zero_write_store(before_a, service, kind,
                             event="refused parity shape A (digest-bearing)")
    _assert_zero_write_store(before_b, service, kind,
                             event="refused parity shape B (legacy no-digest)")
    for slug, key in (("src-one", key_a), ("src-two", key_b)):
        assert service.backend.get_skill(scope, slug) is None, (
            f"a refused restore must not install {slug} — the dangling edge may "
            "not go live through either shape")
    _assert_still_pending(service, pid_a)
    _assert_still_pending(service, pid_b)