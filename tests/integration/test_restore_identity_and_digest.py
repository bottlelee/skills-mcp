"""T038 — US5 restore identity + digest family seeds (FR-012 / FR-015 / A6).

Governing text (frozen sources; every quoted fragment below is a byte-exact
substring of its cited artifact and sits on one physical line each — verified
by script diff against the artifact bytes before evidence runs):

* tasks.md T038 (the authoritative task definition), 验收 line: "验收: refusal code verbatim `RESTORE_REJECTED`; zero-write assertions (no active file touched, archive intact, no version/history row); A6 warning path still refuses bad deps — cross-checked in T040."
* spec FR-012: "Applying a restore MUST assert that the archived version's frontmatter `name` equals the slug recorded in its own archive storage key; on mismatch it MUST raise and write nothing."
* data-model.md §5 Restore identity rule (FR-012): "the write target id is derived **only** from the archive storage key (local: `key.split("__")[0]`; sqlite: `archived.skill_id`) — in-archive frontmatter `name` is validated for equality, never trusted as the target (removes local.py L441–443 trust). Mismatch or missing/corrupt identity data ⇒ `RESTORE_REJECTED`, zero writes."
* contracts/dependency-validation.md §5 Fault precedence step 3: "FR-012 in-archive `name` == storage-key slug (`RESTORE_REJECTED` on mismatch/missing/corrupt identity)"
* spec FR-015: "Archived versions MUST record a content digest at archive time; restore MUST verify stored bytes against it and refuse on mismatch. Legacy archives lacking a recorded digest follow the documented proceed-with-warning path (Assumptions)."
* contracts/dependency-validation.md §5 Fault precedence step 4: "recorded-digest verification when present (mismatch ⇒ `RESTORE_REJECTED`; missing ⇒ A6 proceed-with-warning — never a refusal source)"
  A MISSING digest is NEVER a refusal source; the proceed-with-warning branch must be assertably warn-carrying, never silent.
* spec US5-s4: "**Given** an archive recorded with a content digest, **When** restore reads it and bytes mismatch, **Then** apply refuses; given a legacy archive without a recorded digest, **Then** restore proceeds with a warning (see Assumptions)."
* spec Assumptions A6: "archives created before this feature carry no recorded content digest; restore skips verification for them (with a warning) instead of refusing, keeping existing installations functional; strict verification applies from the first archive written by this feature onward."
* data-model.md §5 digest-addition row (field definition): "recorded content digest `content_sha256` of the archived skill.md bytes"
* data-model.md §5 digest-addition row (lifecycle semantics): "written at archive time from this feature onward; **legacy archives lack it** ⇒ A6 proceed-with-warning path on restore (warning shown, not refusal); strict verify+refuse-on-mismatch when present (FR-015/US5-s4)"
* contracts/error-and-config-contracts.md §1.1 ``RESTORE_REJECTED`` row — raised_when cell: "apply-time restore integrity failures other than the dependency family: archived frontmatter `name` ≠ storage-key slug (FR-012), missing/corrupt identity data, recorded content-digest mismatch (FR-015), or restore validator-rerun detecting unexpected target state"
* contracts/error-and-config-contracts.md §1.1 ``RESTORE_REJECTED`` row — guarantee cell: "Raises and writes nothing; message states which check failed. Kept separate from `DEPENDENCY_UNRESOLVED` so clients can discriminate fault families without parsing messages."
  Families never merged with the dependency codes (error catalog preamble + plan D-04 item 8).
* contracts/dependency-validation.md §7 zero-write discipline: "Every refusal in §1 performs all reads/validations **before** the first mutation and writes nothing on failure — no partial skill creation, no dropped stale entries, no archive removal, no status churn, no history row."
* boxer-findings F6 Trigger (the SC-001-F6 replayed here): "archive 内 name 被改为 f-skill → propose(restore,"e-skill") → apply 后 f-skill v1 被 e 旧内容静默覆盖；返回值 skill_id='f-skill' 与 proposal 身份不一致。"
* boxer-findings F6 section header premise: "需带外篡改前提"
* spec SC-001 (replay framing): "replaying each finding's trigger sequence yields the specified refusal/error and zero unintended state changes"

RED-first attribution table (observed at pre-hardening HEAD 7ca1f78; every
seeded test asserts behavior that lands with the T043→T044→T045 chain — real
pytest ids below, per-instance):

| test id | observed today | unimplemented behavior it asserts (lands at) |
|---|---|---|
| ``test_f6_canonical_tamper_refused_zero_writes[local-backend]`` | apply SUCCEEDS: local ``restore_skill`` takes the write target from the in-archive frontmatter name (the F6 trust, local.py restore region at HEAD), silently overwrites the victim skill with the archived content and consumes the archive dir; the result carries the redirected id ≠ proposal identity | step-3 identity refusal inside the boundary ⇒ verbatim ``RESTORE_REJECTED`` + zero writes (T044 prepare hoist; key-only derivation per data-model §5) |
| ``test_f6_canonical_tamper_refused_zero_writes[sqlite-backend]`` | apply SUCCEEDS: sqlite already derives the target from ``archived.skill_id`` but runs NO name==slug equality check — tampered identity passes silently into stored content | same step-3 refusal on both backends (T044; NFR-004 parity) |
| ``test_missing_or_corrupt_identity_refused_same_family[local-backend-name-absent]`` / ``[sqlite-backend-name-absent]`` / ``[local-backend-name-nonstring]`` | local falls back to the key slug and SUCCEEDS when the name is missing (archive consumed, corrupt-identity flow carried forward); sqlite never checks at all and also SUCCEEDS on the absent leg | "Mismatch or missing/corrupt identity data ⇒ `RESTORE_REJECTED`, zero writes." (data-model §5; precedence step 3) ⇒ refusal + zero writes on both backends for every unusable-identity class (T044) |
| ``test_missing_or_corrupt_identity_refused_same_family[sqlite-backend-name-nonstring]`` | sqlite SUCCEEDS past validation then crashes post-commit: the raw-copied non-str ``name`` reaches index regeneration and raises ``AttributeError: 'list' object has no attribute 'lower'`` (index.py sort key) — apply escapes as an uncaught AttributeError AFTER writing; local's leg instead silently REPAIRS the name via canonical rebuild (the coercion family T044 removes), so the same corrupt archive diverges observably between backends today | step-3 refusal before any write kills both shapes: no carry-forward, no downstream crash, NFR-004 parity (T044); this seed is direct evidence that carrying unvalidated identity forward is not merely untidy but behaviorally divergent |
| ``test_recorded_digest_mismatch_refused_zero_writes[*]`` | no digest field exists anywhere at HEAD and nothing verifies bytes — apply SUCCEEDS and installs the CORRUPTED content as a new active version on both backends | T043 records ``content_sha256`` of archived skill.md bytes; T044 step 4 verifies recorded-vs-stored inside the boundary ⇒ mismatch refuses with verbatim ``RESTORE_REJECTED``, zero writes, archive intact (unconsumed) |
| ``test_legacy_archive_without_recorded_digest_proceeds_with_warning[*]`` | apply proceeds SILENTLY — no warning surface exists anywhere in the product today; the PROCEED leg is GREEN-first by construction, the A6 WARNING leg is the seeded red | T044 step 4 A6 branch: missing digest ⇒ proceed WITH WARNING (never a refusal source); the warning must ride an observable output surface of the operation (carrier unpinned — see decision note below) |
| ``test_recorded_digest_match_proceeds[*]`` | GREEN today by construction (no verification exists; clean archive restores fine) — regression net, NOT a seeded red | pins that step-4 verification is mismatch-triggered, never digest-presence-triggered: recorded AND matching ⇒ proceed. SC-002 zero-false-rejection guard for the digest family; T043/T044/T045 must keep it green (plus positive key-derived-target evidence on both legs) |

Out-of-band premise (why fixtures touch stored records directly): F6's threat
model is explicitly out-of-band archive tampering — boxer-findings F6 header
「需带外篡改前提」— and the plan frozen #11 reachability conclusion records
that corrupted archives are NOT reachable via legitimate MCP ingest (archives
only snapshot validated bytes; dep-validation §5 Reachability-context). The
tampered / recorded-digest states this module seeds therefore CANNOT be
constructed through product APIs at any HEAD; direct record surgery is the
attack surface itself. Everything up to the seeded fault goes through the
service API (create → delete-archive via propose+apply), and the sqlite
digest-column fixture surgery mirrors T043's own persisted shape (additive
nullable ``archived.content_sha256`` per data-model §5) so every seed stays
valid before AND after that migration lands — assertions target product
behavior (record / verify / refuse / warn), never the schema mechanism.

A6 warning-surface decision (residual risk recorded, not silently widened): no
frozen artifact pins WHICH apply-time surface carries the A6 warning (the
contract vocabulary is only "proceeds with a warning" — spec US5-s4/A6 — and
「warning shown, not refusal」— data-model §5). The proceed-leg assertions in
:func:`test_legacy_archive_without_recorded_digest_proceeds_with_warning`
therefore scan the UNION of observable output surfaces of this operation — the
``apply`` result dict, the stored proposal record after apply, and the audit
rows appended by the operation — for a non-empty string matching the contract's
own digest vocabulary (tokens ``digest`` / ``sha256``, per spec FR-015
"recorded content digest" + data-model §5 field name ``content_sha256``). Any
faithful implementation quoting A6 hits these tokens; a pure-CJK phrasing
containing neither token would require an acceptance-relaxation OQ route
rather than a silent widening of this pin.

Fault-precedence step-4 encoding (how the missing-digest branch is pinned):
test 3 seeds a SINGLE fault — identity intact (step 3 passes), no
``depends_on`` declared (steps 5/6 vacuous) — so the only possible first
failure inside D-05's enumerated order is the step-4 digest check. Test 5 pins
the other side of the same clause from both directions: (a) ANY ServiceError
raised on a no-digest archive fails the test with the contract citation
attached ("never a refusal source"); (b) the proceed leg must complete AND
carry a warn token on at least one output surface — a silent proceed is exactly
the undocumented middle step 4 forbids. Tests 1/2 carry NO recorded digest and
still expect ``RESTORE_REJECTED`` from step 3 — first-failure-wins means the
identity fault wins regardless of digest state (coexisting-fault precedence
enumeration itself belongs to T039's module, not here).

Scope boundary vs sibling US5 tasks (tasks.md): T039 owns the C-3
unexpected-state / validator-rerun seeds and the seven-step coexisting-fault
precedence enumeration; T040 owns restore dangling-dependency refusals — its
acceptance line "A6 warning path still refuses bad deps — cross-checked in
T040." routes that cross-check there (and SC-014/US5-s5); T041 owns the C-4
unparseable-``depends_on`` variant; T042 owns post-success history/index
honesty. None of those surfaces is seeded here; the success legs below
deliberately do NOT assert version/history rows (T042 territory).

Dual-backend: every test rides ``tests/conftest.py::backend`` (local + sqlite);
observable divergence between the legs would itself be a defect (NFR-004 — the
structural parity this family pins is what T045 lands). Zero skip/skipif
markers; no environment-conditional exits. C-0 citation rule NOT engaged: this
module discusses no lifecycle-contracts §5 retention semantics and invokes no
GC path of its own. Standing rule 7 N/A (no contention harness — single-threaded
refusal/warning proofs only).
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import pytest

from mcp_skills.service import ServiceError
from mcp_skills.store.skill import split_markdown
from tests.helpers import build_skill_content, valid_skill_body


# --- contract vocabulary pins (A9 / standing rule 2: verbatim, no re-derivation)

RESTORE_REJECTED = "RESTORE_REJECTED"          # error catalog §1.1 binding name
DIGEST_FIELD = "content_sha256"                # data-model §5 field name
_DIGEST_TOKEN_RE = re.compile(r"digest|sha256", re.IGNORECASE)


# --- seeding helpers (house pattern: everything up to the seeded fault runs
#     through the service API; see module docstring for the out-of-band premise)

def _seed(service, scope: str, slug: str):
    """Create + apply a skill so an archive/delete flow has a live source."""
    content = build_skill_content(slug, f"description of {slug}", [],
                                  valid_skill_body(), scope=scope)
    p = service.propose(action="create", scope=scope, skill_id=slug,
                        content=content, reason=f"seed {slug}")
    assert p["ok"], p
    res = service.apply(p["proposal_id"], session="t038-seed")
    assert res["ok"], res


def _archive_via_delete(service, scope: str, slug: str) -> str:
    """Delete ``slug`` through the ordinary propose+apply flow so a real archive
    entry exists; returns its storage key (``<slug>__<stamp>`` shape)."""
    d = service.propose(action="delete", scope=scope, skill_id=slug,
                        reason=f"archive {slug}")
    assert d["ok"], d
    res = service.apply(d["proposal_id"], session="t038-seed")
    assert res["ok"], res
    keys = [a["key"] for a in service.backend.list_archives(scope)
            if a["slug"] == slug]
    assert len(keys) == 1, f"expected exactly one archive for {slug!r}: {keys}"
    return keys[0]


def _propose_restore(service, scope: str, slug: str) -> str:
    """propose(action=restore) is a pure key lookup at HEAD and must keep
    succeeding for every seeded fault here (all refusals are apply-side)."""
    p = service.propose(action="restore", scope=scope, skill_id=slug,
                        reason=f"restore {slug}")
    assert p["ok"], p
    return p["proposal_id"]


# --- out-of-band archive surgery (the F6 attack surface itself) -------------

def _local_archive_paths(backend, scope: str, key: str):
    adir = Path(backend.scope_root(scope)) / "archive" / key
    return adir, adir / "skill.md", adir / "_meta.json"


def _corrupt_identity_text(text: str, mode: str) -> str:
    """Rewrite ONLY the frontmatter ``name`` line of an archived skill.md.

    Modes mirror data-model §5's fault classes verbatim: mismatch (a different
    valid slug), missing identity (key removed), corrupt identity (non-string
    value). The frontmatter block must stay YAML-parseable for every mode so
    the seeded fault is exactly the identity class under test — never an
    incidental parse breakage (that family belongs to T041/T039)."""
    lines = text.split("\n")
    assert lines[0] == "---", "expected canonical frontmatter-first content"
    end = next(i for i in range(1, len(lines)) if lines[i] == "---")
    name_idx = [i for i in range(1, end) if lines[i].startswith("name:")]
    assert len(name_idx) == 1, f"expected exactly one name: line, got {name_idx}"
    i = name_idx[0]
    if mode == "mismatch":
        lines[i] = "name: f-skill"
    elif mode == "absent":
        del lines[i]
    elif mode == "nonstring":
        lines[i] = "name: [tampered-list]"
    else:  # pragma: no cover — guards against typos in this module
        raise AssertionError(f"unknown corruption mode {mode!r}")
    out = "\n".join(lines)
    assert out != text, f"{mode} surgery did not change the archive content"
    fm = split_markdown(out).frontmatter
    if mode == "absent":
        assert "name" not in fm
    elif mode == "nonstring":
        assert isinstance(fm.get("name"), list)
    else:
        assert fm.get("name") == "f-skill"
    return out


def _tamper_body_once(text: str) -> str:
    """Flip exactly one BODY byte run, leaving the frontmatter block identical.

    Used by the digest-mismatch seed so the FIRST failing prepare step is the
    digest check (step 4) — identity stays intact (step 3 passes) and no
    ``depends_on`` is declared (steps 5/6 vacuous)."""
    marker = "適合在需要壓縮或重啟服務時使用。"
    assert text.count(marker) == 1, "body marker must be unique in the fixture"
    out = text.replace(marker, marker + "[TAMPERED]", 1)
    assert out != text
    before_fm = split_markdown(text).frontmatter
    after_fm = split_markdown(out).frontmatter
    assert before_fm == after_fm, "body tamper must not touch frontmatter"
    return out


def _tamper_local_archive(backend, scope: str, key: str, transform) -> None:
    adir, sm, _meta = _local_archive_paths(backend, scope, key)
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


def _record_digest_of_stored_bytes(service, kind: str, scope: str, key: str) -> None:
    """Seed a recorded digest that MATCHES the currently stored archived bytes.

    local: additive ``content_sha256`` key in ``_meta.json``; sqlite: value for
    ``archived.content_sha256``, adding the column via the same guarded
    PRAGMA-check shape T043 will migrate with when it is still absent (HEAD
    predates the field). Mirrors data-model §5 — "recorded content digest
    `content_sha256` of the archived skill.md bytes" — and the T043 task text's
    "Digest computed over archived skill.md bytes". Era-independent: pre-T043
    this is the only way such an archive can exist; post-T043 it reproduces
    what product ``archive_skill`` writes for unmodified bytes."""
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


def _clear_recorded_digest(service, kind: str, scope: str, key: str) -> None:
    """Force the LEGACY shape — no recorded digest present under EITHER schema
    era. Pre-T043 this is native (nothing records digests); post-T043 a real
    legacy row would carry NULL / lack the key entirely, so clearing keeps this
    seed valid when the migration lands and new archives self-record."""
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


# --- full-store snapshots (zero-write evidence; broader than T026's
#     proposal-only layer because this family's acceptance text spans active
#     files, the archive itself, and version/history/audit rows) ---------------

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
    dep-validation §7 ("no partial skill creation, no dropped stale entries, no
    archive removal, no status churn, no history row") + T038 acceptance (no
    active file touched, archive intact, no version/history row)."""
    after = _store_snapshot(service, kind)
    problems = _snapshot_diff_summary(before, after)
    assert not problems, (
        f"{event}: a refused restore must write NOTHING to the store "
        "(dep-validation §7 zero-write discipline), but the following surfaces "
        f"moved ({len(problems)}): " + "; ".join(problems[:24]))


def _archive_fingerprint(service, kind: str, scope: str, key: str) -> dict:
    """Named 'archive intact' evidence (T038 acceptance wording), separate from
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


def _expect_restore_refusal(service, kind: str, pid: str, before: dict, *,
                            event: str) -> ServiceError:
    """Refusal gate (T031 gate-helper pattern for readable RED logs): apply must
    raise ``ServiceError`` with the verbatim code; a silent success fails the
    test immediately with a divergence summary naming what the un-hardened path
    did instead."""
    try:
        result = service.apply(pid, session="t038")
    except ServiceError as e:
        assert e.code == RESTORE_REJECTED, (
            f"{event}: expected verbatim code {RESTORE_REJECTED!r} "
            "(error catalog §1.1 — identity/digest/state family is NEVER merged "
            f"with the dependency codes), got {e.code!r}: {e.message}")
        return e
    after = _store_snapshot(service, kind)
    moved = _snapshot_diff_summary(before, after)
    pytest.fail(
        f"{event}: apply MUST be refused with {RESTORE_REJECTED} and write "
        f"nothing (FR-012/FR-015 + dep-validation §5 steps 3–4), but it SUCCEEDED "
        f"with result={result!r}; store moved: "
        + ("; ".join(moved[:24]) if moved else "<no observable divergence>"))


def _assert_still_pending(service, pid: str):
    rec = service.get_proposal(pid)
    assert rec is not None, f"proposal {pid} vanished from the store"
    assert rec["status"] == "pending", (
        f"a refused apply must leave its own proposal pending, got {rec['status']!r}")
    assert rec.get("applied_at") is None, (
        f"refused apply set applied_at={rec.get('applied_at')!r}")


def _strings_deep(obj) -> list[str]:
    """All string values nested in dicts/lists — the warning-surface scanner."""
    out: list[str] = []
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            out.extend(_strings_deep(v))
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            out.extend(_strings_deep(v))
    return out


def _audit_row_count(service, kind: str) -> int:
    if kind == "local":
        path = Path(service.backend.scope_root("global")) / "audit.jsonl"
        if not path.is_file():
            return 0
        return len([ln for ln in path.read_text(encoding="utf-8").splitlines()
                    if ln.strip()])
    row = service.backend._conn().execute(
        "SELECT COUNT(*) AS n FROM audit").fetchone()
    return int(row["n"])


def _new_audit_rows(service, kind: str, before_n: int) -> list[dict]:
    """Audit rows appended by the operation under test (warning-surface union)."""
    if kind == "local":
        path = Path(service.backend.scope_root("global")) / "audit.jsonl"
        lines = ([ln for ln in path.read_text(encoding="utf-8").splitlines()
                  if ln.strip()] if path.is_file() else [])
        rows = []
        for ln in lines[before_n:]:
            try:
                rows.append(json.loads(ln))
            except ValueError:
                rows.append({"_unparsed": ln})
        return rows
    cur = service.backend._conn().execute(
        "SELECT * FROM audit ORDER BY rowid LIMIT -1 OFFSET ?", (before_n,))
    return [dict(r) for r in cur.fetchall()]


# --- 1. SC-001-F6 replay: canonical tamper refusal + zero writes -------------

def test_f6_canonical_tamper_refused_zero_writes(backend):
    """boxer-findings F6 Trigger verbatim (the SC-001-F6 replay tasks.md T038
    places in this module — "SC-001-F6 replay lives here"): 「archive 内 name 被改为 f-skill → propose(restore,"e-skill") → apply 后 f-skill v1 被 e 旧内容静默覆盖；返回值 skill_id='f-skill' 与 proposal 身份不一致。」 Post-hardening the same sequence MUST raise with the verbatim family code and move NOTHING — the victim keeps its exact stored state, the source stays absent, the (tampered) archive stays intact and unconsumed."""
    config, service, kind = backend
    scope = "global"
    _seed(service, scope, "f-skill")          # the victim named inside the archive
    _seed(service, scope, "e-skill")          # the archived source (gets deleted)
    key = _archive_via_delete(service, scope, "e-skill")

    def transform(t):
        return _corrupt_identity_text(t, "mismatch")

    if kind == "local":
        _tamper_local_archive(service.backend, scope, key, transform)
    else:
        _tamper_sqlite_archive(service, scope, key, transform)

    victim_before = service.backend.get_skill(scope, "f-skill")
    archive_before = _archive_fingerprint(service, kind, scope, key)
    pid = _propose_restore(service, scope, "e-skill")
    before = _store_snapshot(service, kind)

    _expect_restore_refusal(service, kind, pid, before,
                            event="F6 tamper replay (in-archive name ≠ key slug)")
    _assert_zero_write_store(before, service, kind,
                             event="refused F6-tampered restore")

    # Named acceptance sub-assertions (failure messages quote the clauses).
    victim_after = service.backend.get_skill(scope, "f-skill")
    assert (victim_after.version, victim_after.content) == (
        victim_before.version, victim_before.content), (
        "the victim skill must not be written or overwritten by a refused "
        f"restore: v{victim_before.version}→v{victim_after.version}")
    assert service.backend.get_skill(scope, "e-skill") is None, (
        "a refused restore must not resurrect the archived source as an active skill")
    assert _archive_fingerprint(service, kind, scope, key) == archive_before, (
        "the tampered archive must stay intact and unconsumed on refusal "
        "(dep-validation §7: no archive removal)")
    _assert_still_pending(service, pid)


# --- 2. missing / corrupt identity data ⇒ same family ------------------------

@pytest.mark.parametrize("corruption", ["absent", "nonstring"],
                         ids=["name-absent", "name-nonstring"])
def test_missing_or_corrupt_identity_refused_same_family(backend, corruption):
    """data-model §5 names the whole fault class in one sentence: 「Mismatch or missing/corrupt identity data ⇒ `RESTORE_REJECTED`, zero writes.」 Precedence step 3 enumerates the same three classes (mismatch/missing/corrupt). HEAD today validates nothing on any leg — local silently falls back to the key slug when the name is absent and its canonical rebuild SILENTLY REPAIRS a non-str name (the coercion family T044 removes); sqlite never checks and carries the identity forward raw (a non-str name then crashes post-commit in index regeneration, see attribution table). Every variant is therefore a seeded red asserting that unusable identity fails closed with zero writes inside the boundary instead."""
    config, service, kind = backend
    scope = "global"
    _seed(service, scope, "e-skill")
    key = _archive_via_delete(service, scope, "e-skill")

    def transform(t):
        return _corrupt_identity_text(t, corruption)

    if kind == "local":
        _tamper_local_archive(service.backend, scope, key, transform)
    else:
        _tamper_sqlite_archive(service, scope, key, transform)

    archive_before = _archive_fingerprint(service, kind, scope, key)
    pid = _propose_restore(service, scope, "e-skill")
    before = _store_snapshot(service, kind)

    _expect_restore_refusal(
        service, kind, pid, before,
        event=f"missing/corrupt identity restore ({corruption}) — data-model §5 family rule")
    _assert_zero_write_store(before, service, kind,
                             event=f"refused {corruption}-identity restore")

    assert service.backend.get_skill(scope, "e-skill") is None, (
        "a refused restore must not resurrect the archived source as an active skill")
    assert _archive_fingerprint(service, kind, scope, key) == archive_before, (
        "the corrupt-identity archive must stay intact and unconsumed on refusal")
    _assert_still_pending(service, pid)


# --- 3. US5-s4 recorded-digest mismatch ⇒ refusal -----------------------------

def test_recorded_digest_mismatch_refused_zero_writes(backend):
    """FR-015/US5-s4 first half: spec US5-s4 pairs 「an archive recorded with a content digest」 whose read bytes mismatch with 「**Then** apply refuses」; precedence step 4 names the code — 「mismatch ⇒ `RESTORE_REJECTED`」. Seed shape: clean archived bytes + a recorded digest that matched them at record time, THEN an out-of-band body corruption so stored bytes no longer verify. Frontmatter untouched and no ``depends_on`` declared, so the first failing prepare step can only be the digest check — attribution stays inside this family (identity/state/dependency seeds belong to T039/T040/T041). HEAD has no digest field at all, so both legs are seeded reds: apply succeeds today and installs the CORRUPTED content."""
    config, service, kind = backend
    scope = "global"
    _seed(service, scope, "e-skill")
    key = _archive_via_delete(service, scope, "e-skill")

    # Recorded digest matching the stored bytes AT RECORD TIME (T043 shape).
    _record_digest_of_stored_bytes(service, kind, scope, key)
    digest_before = _recorded_digest_now(service, kind, scope, key)
    assert digest_before and len(digest_before) == 64, (
        f"seed precondition: {DIGEST_FIELD} must be recorded at seed time")

    # Out-of-band byte corruption AFTER recording ⇒ mismatch.
    if kind == "local":
        _tamper_local_archive(service.backend, scope, key, _tamper_body_once)
    else:
        _tamper_sqlite_archive(service, scope, key, _tamper_body_once)

    archive_before = _archive_fingerprint(service, kind, scope, key)
    pid = _propose_restore(service, scope, "e-skill")
    before = _store_snapshot(service, kind)

    _expect_restore_refusal(
        service, kind, pid, before,
        event="recorded-digest mismatch restore (FR-015 / step 4)")
    _assert_zero_write_store(before, service, kind,
                             event="refused digest-mismatch restore")

    intact = _archive_fingerprint(service, kind, scope, key)
    assert intact == archive_before, (
        "the mismatched archive must stay intact and unconsumed on refusal "
        "(dep-validation §7: no archive removal)")
    # The recorded digest itself is untouched by the refusal — verification
    # READS it; a refused restore never rewrites archive records.
    digest_after = _recorded_digest_now(service, kind, scope, key)
    assert digest_before == digest_after and len(digest_after or "") == 64, (
        f"recorded {DIGEST_FIELD} must survive the refusal untouched: "
        f"{digest_before!r} → {digest_after!r}")
    assert service.backend.get_skill(scope, "e-skill") is None, (
        "a refused restore must not install the corrupted archived content as "
        "an active skill")
    _assert_still_pending(service, pid)


# --- 4. recorded-digest match ⇒ proceed (GREEN-first regression net) ----------

def test_recorded_digest_match_proceeds(backend):
    """Regression net — NOT a seeded red: verification must be
    mismatch-triggered, never digest-presence-triggered. FR-015's positive half
    + SC-002 zero-false-rejection discipline: a recorded digest that MATCHES the
    stored bytes proceeds exactly like the clean path (and keeps proceeding when
    T043 makes product ``archive_skill`` record digests natively). Also pins the
    FR-012 positive half on both legs: the write target derives from the archive
    storage key, never from anything else."""
    config, service, kind = backend
    scope = "global"
    _seed(service, scope, "e-skill")
    key = _archive_via_delete(service, scope, "e-skill")
    _record_digest_of_stored_bytes(service, kind, scope, key)

    pid = _propose_restore(service, scope, "e-skill")
    result = service.apply(pid, session="t038")

    assert isinstance(result, dict) and result.get("ok") is True, (
        f"a matching recorded digest must never refuse the restore "
        f"(precedence step 4 fires on MISMATCH only): {result!r}")
    restored = service.backend.get_skill(scope, "e-skill")
    assert restored is not None, "matching-digest restore did not install the skill"
    assert result.get("skill_id") == "e-skill", (
        f"write target must derive from the storage key only: {result.get('skill_id')!r}")


# --- 5. US5-s4 legacy no-digest path ⇒ proceeds WITH WARNING ------------------

def test_legacy_archive_without_recorded_digest_proceeds_with_warning(backend):
    """FR-015 second half + A6: spec US5-s4 — 「**given** a legacy archive without a recorded digest, **Then** restore proceeds with a warning (see Assumptions)」; precedence step 4 pins the other side of the same clause — missing digest is 「never a refusal source」. Two legs asserted here: (a) the proceed leg MUST NOT be refused on digest absence alone (today green by construction, and it must stay green when T043/T044 land); (b) the A6 warning leg — some observable output surface of this operation carries a non-empty string from the contract's digest vocabulary. RED today on both backends via (b): HEAD proceeds SILENTLY; no warning surface exists anywhere in the product yet."""
    config, service, kind = backend
    scope = "global"
    _seed(service, scope, "e-skill")
    key = _archive_via_delete(service, scope, "e-skill")
    # Legacy shape under EITHER schema era (see helper docstring): no recorded
    # digest anywhere — the A6 precondition.
    _clear_recorded_digest(service, kind, scope, key)

    pid = _propose_restore(service, scope, "e-skill")
    audit_n_before = _audit_row_count(service, kind)

    try:
        result = service.apply(pid, session="t038")
    except ServiceError as e:
        pytest.fail(
            "A6 legacy path (missing recorded digest) must NEVER be refused on "
            "digest absence alone — contracts/dependency-validation.md §5 step 4: "
            "「missing ⇒ A6 proceed-with-warning — never a refusal source」; spec "
            "A6: 「restore skips verification for them (with a warning) instead of "
            "refusing, keeping existing installations functional」. Got "
            f"{e.code!r}: {e.message}")

    # (a) proceed leg — correct key-derived target, nothing else created.
    assert isinstance(result, dict) and result.get("ok") is True, (
        f"A6 legacy restore must proceed, got {result!r}")
    restored = service.backend.get_skill(scope, "e-skill")
    assert restored is not None, "A6 legacy restore did not install the skill"
    assert result.get("skill_id") == "e-skill", (
        f"write target must derive from the storage key only: {result.get('skill_id')!r}")
    active = set(service.backend.list_skill_ids(scope))
    assert active == {"e-skill"}, (
        f"A6 legacy restore must create exactly the archived skill, got {sorted(active)}")

    # (b) A6 warning leg — union scan over this operation's observable output
    #     surfaces (module docstring records the carrier decision + residual
    #     risk): apply result, stored proposal record after apply, audit rows
    #     appended by the operation. At least one non-empty string must carry
    #     the contract's digest vocabulary (FR-015 "recorded content digest" /
    #     data-model §5 field name ``content_sha256``).
    surfaces = [result, service.get_proposal(pid),
                *_new_audit_rows(service, kind, audit_n_before)]
    hits = [t for s in surfaces for t in _strings_deep(s)
            if t and _DIGEST_TOKEN_RE.search(t)]
    assert hits, (
        "A6 requires the legacy no-digest restore to proceed WITH WARNING — spec "
        "A6 「restore skips verification for them (with a warning)」 / data-model §5 "
        "「warning shown, not refusal」— but no observable output surface of this "
        f"operation mentions the digest vocabulary: scanned {len(surfaces)} surface "
        "objects (apply result + proposal record + new audit rows), zero matches for "
        f"{_DIGEST_TOKEN_RE.pattern!r}. A silent proceed is exactly the undocumented "
        "middle this leg forbids.")