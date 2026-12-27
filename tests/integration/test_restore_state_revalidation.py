"""T039 — US5 restore state-revalidation seeds + seven-step fault-precedence
first-failure-wins coverage (FR-013 / contracts §C5 i-a & i-b / frozen C-3).

Governing text (frozen sources; every quoted fragment below is a byte-exact
substring of its cited artifact and sits on one physical line each — verified
by script diff against the artifact bytes before evidence runs, T031/T032/
T038 precedent):

* tasks.md T039 (the authoritative task definition), seed clauses:
  「(i) US5-sc2 unexpected-state seed — target's presence/state changed under lock at apply time ⇒ `RESTORE_REJECTED` naming the failed check, zero writes」 and
  「(ii) validator-rerun corrupted-payload seed — prepared canonical payload fails a create-side stored-content validation gate ⇒ `RESTORE_REJECTED`, zero writes」;
  precedence clause: 「coexist multiple faults in one archive (e.g., name-mismatch AND unresolvable dependency; digest-mismatch AND broken depends_on) and assert the ENUMERATED-ORDER winner per contracts/dependency-validation.md §5 normative enumeration」.
* tasks.md T039 验收 line: 「验收: each variant refuses with `RESTORE_REJECTED` + zero writes on both backends; precedence table honored for every coexisting-fault combination seeded.」
* spec US5-sc2 (the scenario seed (i) instantiates): "**Given** a restore of skill `e` where `e` no longer exists as expected at apply time (or existence changed under lock), **When** apply runs, **Then** the target's presence/state is re-validated inside the serialization boundary before any overwrite; an unexpected state fails the apply rather than blind-writing."
* spec FR-013 first sentence: "Restore MUST revalidate the target skill's presence/state inside the lock/transaction before overwriting anything — this revalidation includes a validator re-run on the stored content, so a corrupted/degraded skill cannot pass as mere existence; an unexpected state fails the apply rather than performing a blind overwrite."
* contracts/dependency-validation.md §1-C5 (i-a): "restore requires its target to be absent; unexpected presence or state ⇒ `RESTORE_REJECTED`, zero writes"
* contracts/dependency-validation.md §1-C5 (i-b): "create-side validator-family re-run on the prepared canonical payload" … "'a corrupted/degraded skill cannot pass as mere existence.'"
* contracts/error-and-config-contracts.md §1.1 ``RESTORE_REJECTED`` row — guarantee cell: "Raises and writes nothing; message states which check failed."
* contracts/error-and-config-contracts.md §1.1 ``RESTORE_REJECTED`` row — family separation: "Kept separate from `DEPENDENCY_UNRESOLVED` so clients can discriminate fault families without parsing messages." (the machine-checkable surface every precedence assertion below rides)
* tasks.md T044 re-home note: "The current apply-time presence refusal (`PROPOSAL_STALE`, ACTION_RESTORE branch) is re-homed into step 2 under family code `RESTORE_REJECTED`; propose-time staleness codes remain untouched elsewhere (A8)."
* contracts/dependency-validation.md §5 Operationalization — coercion removal adjacent to seed (ii): "a degraded value fails step 7 instead of being repaired into clean payload"
* data-model.md §5 digest-addition row: "recorded content digest `content_sha256` of the archived skill.md bytes"
* contracts/dependency-validation.md §7 zero-write discipline: "Every refusal in §1 performs all reads/validations **before** the first mutation and writes nothing on failure — no partial skill creation, no dropped stale entries, no archive removal, no status churn, no history row."

§5 enumeration consumption discipline (dispatch rule): the canonical locus is
contracts/dependency-validation.md §5 「Fault precedence (pinned)」 paragraph
(L57) — consumed BY POINTER here, never re-typed in full. Its governing rule,
quoted once: "when multiple faults coexist, D-05's enumerated order governs and
the first failure wins". Only the assertion-bearing step fragments are quoted
below where a test actually depends on them (steps 3/4/5/6 by number + short
verbatim fragments), per the task text's 「consume by pointer, no re-typing」.

RED-first attribution table (observed at pre-hardening HEAD 07b2b45; every
seeded test asserts behavior that lands with the T043→T044(→T045) chain —
real pytest ids below, per-instance):

| test id | observed today | unimplemented behavior it asserts (lands at) |
|---|---|---|
| ``test_unexpected_presence_at_apply_refused_zero_writes[*]`` | apply REFUSES but with the WRONG code: the service.py ACTION_RESTORE presence check (L1262–1263 at HEAD) raises ``PROPOSAL_STALE`` — exactly the refusal T044's re-home note moves into step 2 under the family code; both legs identical because the check is service-layer, pre-backend | step-2 re-home ⇒ verbatim ``RESTORE_REJECTED`` naming the failed check + zero writes inside the boundary (T044; FR-013 first sentence / US5-sc2) |
| ``test_validator_rerun_corrupted_payload_refused_zero_writes[*]`` | apply SUCCEEDS and installs the >50 KB payload as a new active version on both backends — no validator re-run exists on the restore path at HEAD (local rebuilds canonical preserving body bytes; sqlite raw-copies) | step-7 create-side validator-family re-run on the prepared canonical payload ⇒ ``RESTORE_REJECTED`` + zero writes (T044 step 7; prepared-payload write unification T045) |
| ``test_fault_precedence_identity_beats_unresolved_dependency[*]`` | apply SUCCEEDS on both legs — local redirects the write to the tampered in-archive name (no identity check at HEAD), sqlite installs under the key slug; NEITHER leg runs any dependency resolution, so no family code surfaces at all | winner step 3 ``RESTORE_REJECTED`` first-failure-wins over step-6 ``DEPENDENCY_UNRESOLVED`` (T044 steps 3+6; identity refusal itself is T038's single-fault family — co-seeded here ONLY as a precedence foil) |
| ``test_fault_precedence_digest_beats_structural_dep_parse[*]`` | apply SUCCEEDS on both legs — no digest field/verification exists at HEAD and local silently drops the non-list ``depends_on`` (restore region catch ⇒ declarations evaporate), sqlite raw-copies it | winner step 4 ``RESTORE_REJECTED`` first-failure-wins over step-5 structural parse refusal (T043 records the digest; T044 steps 4+5; the unparseable variant ALONE is T041's — co-seeded here ONLY as a precedence foil) |

Design decisions recorded (construction reasons, dispatch-required):

1. Seed (i) route — cross-scope MOVE, not same-scope re-create: ``_invalidate_siblings``
   (service.py L1323–1330) flips every pending proposal sharing the APPLYING
   proposal's scope AND skill_id on any successful apply (D-02/T028). Re-creating
   the target via a global-scope create+apply would therefore invalidate the very
   restore proposal under test, and its apply would die at ``PROPOSAL_NOT_PENDING``
   before ever reaching the presence check — masking §C5 i-a entirely. A MOVE of
   an identically-named skill from PROJECT into GLOBAL lands the unexpected
   presence while the global-scope pending restore survives untouched (the sweep
   is project-scoped by construction). Everything up to the refused apply runs
   through product APIs only; this instantiates US5-sc2's 「(or existence changed
   under lock)」 with a legitimate concurrent operator action instead of store
   surgery. The propose-time presence refusal (``_propose_restore``, A8-frozen)
   is deliberately NOT seeded — task text: propose-time staleness codes remain
   untouched elsewhere; only the apply-time path is re-homed.

2. Seed (ii) construction — body-size bloat, single deterministic gate: the
   prepared canonical payload is made to carry a body over ``BODY_REJECT_BYTES``
   (skill.py L21 / validate_create hard-error branch), which any faithful
   step-7 wiring MUST reject under every create-side validator shape. Recorded
   alternative considered and NOT used: degraded adjacent fields (non-list
   ``tags``, empty ``description``) — §5 says 「a degraded value fails step 7
   instead of being repaired into clean payload」, but WHETHER a post-T044/
   T045 prepared payload preserves the degraded RAW shape for the re-run is
   implement discretion (the carrier of "prepared canonical payload" is not
   frozen), so asserting on it would pin an unspecified mechanism. The size
   gate fails under any implementation that actually re-runs the validators;
   today both backends install the bloated content symmetrically (local's
   canonical rebuild preserves body bytes verbatim; sqlite raw-copies), keeping
   the RED attribution clean: apply succeeds ⇒ step-7 re-run absent. Digest is
   recorded AFTER padding and MATCHES the stored (corrupted) bytes, so step 4
   verification passes and the seeded single fault is uniquely step 7.

3. Step-1 coexistence combination NOT seeded — reasoned exclusion: the natural
   product-API construction of "archive absent + unexpected presence" (two
   restores of one archive; apply #1 consumes the archive AND invalidates the
   sibling proposal because both share scope+skill_id — see decision 1) never
   reaches ``_do_apply`` for proposal #2. A surgery-based reconstruction would
   assert an apply-time ``PROPOSAL_NOT_FOUND`` mapping that HEAD does not even
   implement (today a missing archive at restore-apply surfaces as a raw
   backend KeyError, not a catalog code), adding fragility without coverage the
   task text requires; both of its named example combinations are landed below.

4. Seed (i) naming predicate — tolerance set disclosed: acceptance says the
   refusal names the failed check and the catalog guarantee is "message states
   which check failed", but no frozen artifact pins message WORDING. The
   machine-checkable proxy asserted here: the ServiceError message contains the
   target skill id OR a presence-family token (``exist|presen|state``,
   case-insensitive). A faithful implementation naming the step-2 check hits one
   of these; an implementation that refuses WITHOUT naming anything (or names a
   different check) fails. Same carrier-decision class as T038's A6 warning-surface
   note — residual risk recorded, not silently widened.

5. Division vs sibling US5 task modules (duplicate-drift prevention): single-fault
   identity/digest refusal assertions are T038's landed module — NOT re-authored
   here; this module seeds those fault CLASSES only as co-existing precedence
   foils and never asserts dependency-code message content, id naming, or A6
   interactions. Standalone dangling-dependency refusals (SC-014 base variant)
   are T040's; the unparseable-archive variant seed is T041's; post-success
   history/index honesty is T042's (no success legs here at all — every test in
   this module ends in a refusal). In both precedence tests the winner claim is
   expressed EXCLUSIVELY through the raised error-code family: §5 first-failure-
   wins plus the catalog's never-merged guarantee make "code == RESTORE_REJECTED
   (not DEPENDENCY_UNRESOLVED)" the complete ordering evidence for steps-vs-steps
   pairs whose codes differ; no intra-family message parsing is attempted.

Out-of-band premise (why fixtures touch stored records directly): same as the
T038 family — corrupted/degraded archive states are NOT reachable via legitimate
MCP ingest at any HEAD (archives snapshot validated bytes; create-side gates
would reject bloated bodies and dangling/broken depends_on at propose time —
FR-003 landed), so direct record surgery per boxer-findings F6's 「需带外篡改前提」
IS the attack surface. Everything up to each seeded fault runs through product
APIs (create → delete-archive via propose+apply; the seed-(i) presence change
rides a real cross-scope MOVE apply).

Dual-backend: every test rides ``tests/conftest.py::backend`` (local + sqlite);
observable divergence between the legs would itself be a defect (NFR-004). Zero
skip/skipif markers; no environment-conditional exits. C-0 citation rule NOT
engaged (no lifecycle-contracts §5 retention semantics discussed, no GC invoked
by this module). Standing rule 7 N/A: single-threaded deterministic constructions
only — seed (i)'s "concurrent operator action" is ORDERED deterministically via
the product's own apply calls, never a contention harness. A9 names verbatim per
standing rule 2: ``RESTORE_REJECTED`` / ``DEPENDENCY_UNRESOLVED`` /
``PROPOSAL_STALE`` / ``content_sha256`` asserted as exact strings — no
re-derivation, no renaming.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import pytest

from mcp_skills.service import ServiceError
from mcp_skills.store.skill import BODY_REJECT_BYTES, split_markdown
from tests.helpers import build_skill_content, valid_skill_body


# --- contract vocabulary pins (A9 / standing rule 2: verbatim, no re-derivation)

RESTORE_REJECTED = "RESTORE_REJECTED"          # error catalog §1.1 binding name
DEPENDENCY_UNRESOLVED = "DEPENDENCY_UNRESOLVED"  # error catalog §1.1 — the family
                                                 # a wrong-order implementation would
                                                 # surface instead in tests 3/4
PROPOSAL_STALE = "PROPOSAL_STALE"              # HEAD's apply-time presence code,
                                               # re-homed into step 2 by T044
DIGEST_FIELD = "content_sha256"                # data-model §5 field name

# Seed (i) naming predicate tolerance set — see module docstring decision 4.
_PRESENCE_TOKEN_RE = re.compile(r"exist|presen|state", re.IGNORECASE)


# --- seeding helpers (house pattern, T038 sibling module: everything up to the
#     seeded fault runs through the service API; surgery only on archive records)

def _seed(service, scope: str, slug: str, description: str | None = None):
    """Create + apply a skill so an archive/delete flow has a live source."""
    content = build_skill_content(
        slug, description or f"description of {slug}", [],
        valid_skill_body(), scope=scope)
    p = service.propose(action="create", scope=scope, skill_id=slug,
                        content=content, reason=f"seed {slug}")
    assert p["ok"], p
    res = service.apply(p["proposal_id"], session="t039-seed")
    assert res["ok"], res


def _archive_via_delete(service, scope: str, slug: str) -> str:
    """Delete ``slug`` through the ordinary propose+apply flow so a real archive
    entry exists; returns its storage key (``<slug>__<stamp>`` shape)."""
    d = service.propose(action="delete", scope=scope, skill_id=slug,
                        reason=f"archive {slug}")
    assert d["ok"], d
    res = service.apply(d["proposal_id"], session="t039-seed")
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


def _insert_frontmatter_key(text: str, key_line: str) -> str:
    """Insert one raw frontmatter line just before the closing fence — keeps
    every existing line byte-identical (house surgery discipline)."""
    fm, body = _tamper_frontmatter_lines(text)
    out = _join_parts(fm[:-1] + [key_line] + [fm[-1]], body)
    assert split_markdown(out) is not None
    return out


def _corrupt_name_and_add_ghost_dep(text: str) -> str:
    """Test-3 composite surgery: (a) rewrite ONLY the frontmatter ``name`` line
    to a different valid slug (the T038 mismatch class), and (b) declare a
    STRUCTURALLY VALID but unresolvable dependency id. Both faults coexist so
    §5's enumerated order decides the winner — identity step 3 must beat
    existence-resolution step 6."""
    fm, body = _tamper_frontmatter_lines(text)
    name_idx = [i for i in range(1, len(fm) - 1) if fm[i].startswith("name:")]
    assert len(name_idx) == 1, f"expected exactly one name: line, got {name_idx}"
    new_fm = list(fm)
    new_fm[name_idx[0]] = "name: f-skill"
    out = _join_parts(new_fm[:-1] + ["depends_on: [ghost-dep]", new_fm[-1]], body)
    assert out != text, "surgery did not change the archive content"
    parsed = split_markdown(out)
    fm2 = parsed.frontmatter
    assert fm2.get("name") == "f-skill", "name corruption failed to land"
    # Structurally valid list per parse_depends_on_value (valid slug entry) so
    # the dependency fault class is EXACTLY unresolvable-id, never structural —
    # a wrong-order implementation must surface DEPENDENCY_UNRESOLVED naming it.
    assert fm2.get("depends_on") == ["ghost-dep"], fm2.get("depends_on")
    assert "ghost-dep" not in parsed.body  # no incidental body collision
    return out


def _tamper_body_and_break_deps(text: str) -> str:
    """Test-4 composite surgery: (a) flip one BODY byte run after the matching
    digest was already recorded ⇒ step-4 mismatch, and (b) declare ``depends_on``
    as a non-list SCALAR — exactly the structural-defect class named in §5's
    operationalization (non-list / non-str entry / invalid slug; the raise lives
    at skill.py parse_depends_on_value L153–155). Frontmatter ``name`` stays
    byte-identical so step 3 passes and the first failing prepare step can only
    be step 4 in a conforming implementation."""
    marker = "適合在需要壓縮或重啟服務時使用。"
    assert text.count(marker) == 1, "body marker must be unique in the fixture"
    tampered_body = text.replace(marker, marker + "[TAMPERED]", 1)
    out = _insert_frontmatter_key(tampered_body, "depends_on: ghost-dep-not-a-list")
    assert out != text, "surgery did not change the archive content"
    parsed = split_markdown(out)
    fm = parsed.frontmatter
    assert isinstance(fm.get("depends_on"), str), (
        f"broken depends_on must parse as a SCALAR (non-list defect class): "
        f"{fm.get('depends_on')!r}")
    assert "[TAMPERED]" in parsed.body, "body tamper failed to land"
    # Identity intact — precondition for attributing the winner to step 4.
    assert fm.get("name") == "e-skill", fm.get("name")
    before_fm = split_markdown(text).frontmatter
    after_fm = {k: v for k, v in fm.items() if k != "depends_on"}
    assert before_fm == after_fm, "body/dep surgery must not touch other frontmatter"
    return out


def _bloat_body_past_reject_gate(text: str) -> str:
    """Test-2 surgery: grow ONLY the body past ``BODY_REJECT_BYTES`` with inert
    filler (no SECRET_RE-matchable content — plain 'x' runs). The payload stays
    structurally perfect everywhere else, so the seeded fault is uniquely the
    create-side stored-content size gate that step 7 must re-run (module
    docstring decision 2). Frontmatter dict compared byte-for-byte pre/post."""
    fm_before = split_markdown(text).frontmatter
    filler = "x" * 1024 + "\n"
    fm_lines, body_lines = _tamper_frontmatter_lines(text)
    body = "\n".join(body_lines)
    target = BODY_REJECT_BYTES + 4096   # margin past the strict '>' gate
    while len(body.encode("utf-8")) < target:
        body += filler
    out = _join_parts(fm_lines, body.split("\n"))
    parsed = split_markdown(out)
    assert len(parsed.body.encode("utf-8")) > BODY_REJECT_BYTES, (
        "bloat surgery failed to cross the reject gate")
    assert parsed.frontmatter == fm_before, "body bloat must not touch frontmatter"
    return out


# --- out-of-band archive surgery channels (both backends; T038 sibling pattern)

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
    predates the field). Mirrors data-model §5 — 「recorded content digest
    `content_sha256` of the archived skill.md bytes」. Era-independent: pre-T043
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


# --- full-store snapshots (zero-write evidence; T038 sibling pattern — spans
#     active files, the archive itself, and version/history/audit rows) ---------

_SQLITE_TABLES = ("skills", "versions", "runs", "proposals", "audit", "archived")


def _store_snapshot(service, kind: str) -> dict:
    """Committed store state across EVERY surface this family's refusals must
    not move: local = every file under both scope roots; sqlite = full row
    dumps of all six tables in insertion order."""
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
    dep-validation §7 zero-write discipline (「no partial skill creation, no
    dropped stale entries, no archive removal, no status churn, no history
    row」) + T039 验收 (zero writes on both backends)."""
    after = _store_snapshot(service, kind)
    problems = _snapshot_diff_summary(before, after)
    assert not problems, (
        f"{event}: a refused restore must write NOTHING to the store "
        "(dep-validation §7 zero-write discipline), but the following surfaces "
        f"moved ({len(problems)}): " + "; ".join(problems[:24]))


def _archive_fingerprint(service, kind: str, scope: str, key: str) -> dict:
    """Named 'archive intact' evidence (T038 acceptance wording carried by the
    zero-write discipline), separate from the generic sweep so a failure message
    points straight at the archive."""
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
                            event: str, naming_check=None) -> ServiceError:
    """Refusal gate (T031/T038 gate-helper pattern for readable RED logs): apply
    must raise ``ServiceError`` with the verbatim code RESTORE_REJECTED — never
    the dependency family (§5 first-failure-wins + catalog never-merged
    guarantee make the CODE the complete winner evidence) — and a silent success
    fails the test immediately with a divergence summary naming what the
    un-hardened path did instead. ``naming_check`` optionally enforces the
    'message states which check failed' obligation (test 1 only)."""
    try:
        result = service.apply(pid, session="t039")
    except ServiceError as e:
        assert e.code == RESTORE_REJECTED, (
            f"{event}: expected verbatim code {RESTORE_REJECTED!r} — the "
            f"enumerated-order winner must surface the restore-integrity family, "
            f"NEVER {DEPENDENCY_UNRESOLVED!r} (error catalog §1.1 guarantee: "
            f"'Kept separate from `DEPENDENCY_UNRESOLVED` so clients can "
            f"discriminate fault families without parsing messages.'), got "
            f"{e.code!r}: {e.message}")
        if naming_check is not None:
            assert naming_check(e.message), (
                f"{event}: {RESTORE_REJECTED} must name the failed check "
                f"(catalog guarantee: 'message states which check failed'; T039 "
                f"task text: 'naming the failed check') — message does not carry "
                f"the target id or any presence-family token "
                f"({_PRESENCE_TOKEN_RE.pattern!r}): {e.message!r}")
        return e
    after = _store_snapshot(service, kind)
    moved = _snapshot_diff_summary(before, after)
    pytest.fail(
        f"{event}: apply MUST be refused with {RESTORE_REJECTED} and write "
        f"nothing (FR-013 + dep-validation §5 enumerated order), but it "
        f"SUCCEEDED with result={result!r}; store moved: "
        + ("; ".join(moved[:24]) if moved else "<no observable divergence>"))


def _assert_still_pending(service, pid: str):
    rec = service.get_proposal(pid)
    assert rec is not None, f"proposal {pid} vanished from the store"
    assert rec["status"] == "pending", (
        f"a refused apply must leave its own proposal pending, got {rec['status']!r}")
    assert rec.get("applied_at") is None, (
        f"refused apply set applied_at={rec.get('applied_at')!r}")


def _names_failed_check(message: str, skill_id: str) -> bool:
    """Seed (i) naming predicate — tolerance set recorded in module docstring
    decision 4 (skill id OR presence-family token; wording itself unpinned)."""
    return skill_id in message or bool(_PRESENCE_TOKEN_RE.search(message))


# --- 1. C-3 seed (i): US5-sc2 unexpected presence at apply time -------------

def test_unexpected_presence_at_apply_refused_zero_writes(backend):
    """spec US5-sc2 verbatim: 「**Given** a restore of skill `e` where `e` no longer exists as expected at apply time (or existence changed under lock), **When** apply runs, **Then** the target's presence/state is re-validated inside the serialization boundary before any overwrite; an unexpected state fails the apply rather than blind-writing.」 §C5 i-a: 「restore requires its target to be absent; unexpected presence or state ⇒ `RESTORE_REJECTED`, zero writes」. Construction (module docstring decision 1): the pending restore is proposed while the target is ABSENT, then a legitimate cross-scope MOVE lands an identically-named skill into scope BEFORE apply — existence genuinely changed under lock, and the D-02 sibling sweep cannot touch the global-scope pending because it keys on the applying proposal's own scope+skill_id. HEAD today refuses with the WRONG code (``PROPOSAL_STALE``, service.py ACTION_RESTORE presence check) — T044 re-homes exactly this refusal into step 2 under ``RESTORE_REJECTED`` naming the failed check."""
    config, service, kind = backend
    scope = "global"
    _seed(service, scope, "e-skill")                 # archived source (gets deleted)
    key = _archive_via_delete(service, scope, "e-skill")
    assert service.backend.get_skill(scope, "e-skill") is None, (
        "precondition: target must be absent after the delete-archive step")

    pid_restore = _propose_restore(service, scope, "e-skill")   # target absent ✓

    # Existence changed under lock — via product APIs only: a same-named skill
    # is created in PROJECT scope and MOVED into global. The move's sibling
    # invalidation sweep keys on the proposal's own (project, e-skill) pair, so
    # the pending GLOBAL restore survives; gate it explicitly below.
    _seed(service, "project", "e-skill")
    m = service.propose(action="move", scope="project", skill_id="e-skill",
                        target_scope=scope, reason="promote e-skill back in")
    assert m["ok"], m
    res_m = service.apply(m["proposal_id"], session="t039-seed")
    assert res_m["ok"] is True, res_m

    # Fixture-arithmetic gates BEFORE the refusal assertion: presence really
    # landed, and the restore proposal under test is still live-pending.
    landed = service.backend.get_skill(scope, "e-skill")
    assert landed is not None, (
        "precondition: the cross-scope move must have landed e-skill in global")
    rec_r = service.get_proposal(pid_restore)
    assert rec_r is not None and rec_r["status"] == "pending", (
        f"precondition: the pending restore must survive the move's sibling "
        f"sweep, got {rec_r!r}")

    archive_before = _archive_fingerprint(service, kind, scope, key)
    before = _store_snapshot(service, kind)

    e = _expect_restore_refusal(
        service, kind, pid_restore, before,
        event="unexpected presence at apply time (US5-sc2 / §C5 i-a)",
        naming_check=lambda msg: _names_failed_check(msg, "e-skill"))

    # Zero-write sweep + named sub-assertions (acceptance wording: names the
    # failed check; nothing written or overwritten).
    _assert_zero_write_store(before, service, kind,
                             event="refused unexpected-presence restore")
    landed_after = service.backend.get_skill(scope, "e-skill")
    assert (landed_after.version, landed_after.content) == (
        landed.version, landed.content), (
        "the unexpectedly-present skill must not be overwritten by a refused "
        "restore (FR-013: 'an unexpected state fails the apply rather than "
        f"blind-writing'): v{landed.version}→v{landed_after.version}")
    assert _archive_fingerprint(service, kind, scope, key) == archive_before, (
        "the archive must stay intact and unconsumed on refusal "
        "(dep-validation §7: no archive removal)")
    _assert_still_pending(service, pid_restore)


# --- 2. C-3 seed (ii): validator-rerun corrupted payload --------------------

def test_validator_rerun_corrupted_payload_refused_zero_writes(backend):
    """§C5 i-b verbatim: 「create-side validator-family re-run on the prepared canonical payload」 — 「'a corrupted/degraded skill cannot pass as mere existence.'」 spec FR-013 first sentence carries the same obligation: 「this revalidation includes a validator re-run on the stored content, so a corrupted/degraded skill cannot pass as mere existence; an unexpected state fails the apply rather than performing a blind overwrite.」 Construction (module docstring decision 2): body bloated past ``BODY_REJECT_BYTES`` — validate_create's hard-error branch any faithful step-7 re-run MUST hit — with the recorded digest seeded AFTER padding so it MATCHES the stored bytes and the single fault is uniquely the size gate (steps 3–6 all pass cleanly). HEAD today has no validator re-run on restore at all: both backends install the bloated payload."""
    config, service, kind = backend
    scope = "global"
    _seed(service, scope, "e-skill")
    key = _archive_via_delete(service, scope, "e-skill")

    # Bloat surgery FIRST, then record the matching digest over the corrupted
    # bytes ⇒ step-4 verification passes; single-fault attribution to step 7.
    stored = _apply_archive_surgery(
        service, kind, scope, key, _bloat_body_past_reject_gate)
    _record_digest_of_stored_bytes(service, kind, scope, key)
    digest = _recorded_digest_now(service, kind, scope, key)
    assert digest and len(digest) == 64, (
        f"seed precondition: {DIGEST_FIELD} must be recorded at seed time")
    # Single-fault gate: the recorded digest MATCHES the stored (bloated) bytes,
    # so step-4 verification cannot be this test's failure source — the seeded
    # fault is uniquely the create-side size gate step 7 must re-run.
    assert hashlib.sha256(stored.encode("utf-8")).hexdigest() == digest, (
        "seed precondition: recorded digest must match the stored bytes so the "
        "sole co-seeded candidate for refusal is the validator-rerun fault")

    archive_before = _archive_fingerprint(service, kind, scope, key)
    pid = _propose_restore(service, scope, "e-skill")
    before = _store_snapshot(service, kind)

    _expect_restore_refusal(
        service, kind, pid, before,
        event="validator-rerun corrupted payload (§C5 i-b / step 7)")
    _assert_zero_write_store(before, service, kind,
                             event="refused validator-rerun restore")

    assert _archive_fingerprint(service, kind, scope, key) == archive_before, (
        "the corrupted-payload archive must stay intact and unconsumed on "
        "refusal (dep-validation §7: no archive removal)")
    restored = service.backend.get_skill(scope, "e-skill")
    assert restored is None, (
        "a corrupted/degraded skill cannot pass as mere existence — the "
        f"bloated payload must NOT be installed as an active skill, got {restored!r}")
    _assert_still_pending(service, pid)


# --- 3. Precedence: identity mismatch beats unresolvable dependency ----------

def test_fault_precedence_identity_beats_unresolved_dependency(backend):
    """Seven-step fault-precedence first-failure-wins coverage — coexistence
    combination #1 (tasks.md T039's own example): 「name-mismatch AND unresolvable
    dependency」. Both faults are seeded in ONE archive; §5's enumerated order
    governs and the first failure wins — identity refusal at step 3
    («FR-012 in-archive `name` == storage-key slug (`RESTORE_REJECTED` on
    mismatch/missing/corrupt identity)») precedes existence resolution at step
    6 («in-scope existence resolution of every entry»), so the winner is
    verbatim ``RESTORE_REJECTED`` and — because the catalog keeps the families
    separate precisely 「so clients can discriminate fault families without
    parsing messages」 — a raised ``DEPENDENCY_UNRESOLVED`` here would be direct
    evidence of out-of-order execution. Division declaration: the dangling id is
    a PRECEDENCE FOIL only; standalone dependency refusals, their naming and
    A6 interactions are T040's module, never re-authored here."""
    config, service, kind = backend
    scope = "global"
    _seed(service, scope, "e-skill")
    key = _archive_via_delete(service, scope, "e-skill")

    stored = _apply_archive_surgery(
        service, kind, scope, key, _corrupt_name_and_add_ghost_dep)
    parsed = split_markdown(stored)
    # Precondition gates: both faults really coexist, and the dependency is
    # unresolvable in this store (no ghost-dep skill was ever seeded).
    assert parsed.frontmatter.get("name") == "f-skill"
    assert parsed.frontmatter.get("depends_on") == ["ghost-dep"]
    assert service.backend.get_skill(scope, "ghost-dep") is None, (
        "precondition: ghost-dep must not exist — the co-seeded dependency "
        "fault has to be genuinely unresolvable at apply time")

    archive_before = _archive_fingerprint(service, kind, scope, key)
    pid = _propose_restore(service, scope, "e-skill")
    before = _store_snapshot(service, kind)

    e = _expect_restore_refusal(
        service, kind, pid, before,
        event="coexisting identity mismatch + unresolvable dependency — "
              "§5 step 3 must win over step 6")
    assert DEPENDENCY_UNRESOLVED not in (e.code, e.message), (
        "first-failure-wins violation: the dependency family surfaced even "
        "though the identity check enumerates earlier (§5 steps 3 < 6)")

    _assert_zero_write_store(before, service, kind,
                             event="refused precedence-foiled restore (identity)")
    assert _archive_fingerprint(service, kind, scope, key) == archive_before, (
        "the coexisting-fault archive must stay intact and unconsumed on refusal")
    # Neither fault may land: no redirect-write under the tampered name…
    assert service.backend.get_skill(scope, "f-skill") is None, (
        "a refused restore must not write under the tampered in-archive name")
    # …and no resurrection of the archived source either.
    assert service.backend.get_skill(scope, "e-skill") is None, (
        "a refused restore must not install the ghost-dep-carrying payload")
    _assert_still_pending(service, pid)


# --- 4. Precedence: digest mismatch beats structural depends_on parse --------

def test_fault_precedence_digest_beats_structural_dep_parse(backend):
    """Seven-step fault-precedence first-failure-wins coverage — coexistence
    combination #2 (tasks.md T039's own example): 「digest-mismatch AND broken
    depends_on」. The recorded digest matches the bytes at record time, then an
    out-of-band body corruption breaks verification (step 4, «recorded-digest
    verification when present (mismatch ⇒ `RESTORE_REJECTED`; missing ⇒ A6
    proceed-with-warning — never a refusal source)»); co-seeded, the
    frontmatter declares a non-list ``depends_on`` SCALAR — the structural-defect
    class step 5 («strict structural parse of the archived `depends_on`») would
    refuse with ``DEPENDENCY_UNRESOLVED`` naming it. §5 order puts digest (4)
    BEFORE structural parse (5), so the winner here is verbatim
    ``RESTORE_REJECTED`` and any dependency-family surfacing is an ordering
    violation. Division declaration: the unparseable-archive variant ALONE is
    T041's module (DR-R3F01 territory); this co-seed asserts ONLY which step
    wins — never the structural-defect naming itself."""
    config, service, kind = backend
    scope = "global"
    _seed(service, scope, "e-skill")
    key = _archive_via_delete(service, scope, "e-skill")

    # Record a digest that MATCHES the archived bytes first…
    _record_digest_of_stored_bytes(service, kind, scope, key)
    digest_before = _recorded_digest_now(service, kind, scope, key)
    assert digest_before and len(digest_before) == 64, (
        f"seed precondition: {DIGEST_FIELD} must be recorded at seed time")

    # …then corrupt bytes AFTER recording ⇒ step-4 mismatch, plus the co-seeded
    # structural depends_on defect (one composite surgery pass).
    stored = _apply_archive_surgery(
        service, kind, scope, key, _tamper_body_and_break_deps)
    parsed = split_markdown(stored)
    assert isinstance(parsed.frontmatter.get("depends_on"), str), (
        "co-seeded depends_on must be the non-list SCALAR defect class")
    digest_after = _recorded_digest_now(service, kind, scope, key)
    current_sha = hashlib.sha256(stored.encode("utf-8")).hexdigest()
    assert digest_before == digest_after and digest_after != current_sha, (
        f"seed precondition: recorded digest must mismatch the corrupted bytes "
        f"(recorded={digest_after!r}, stored-sha={current_sha!r})")

    archive_before = _archive_fingerprint(service, kind, scope, key)
    pid = _propose_restore(service, scope, "e-skill")
    before = _store_snapshot(service, kind)

    e = _expect_restore_refusal(
        service, kind, pid, before,
        event="coexisting digest mismatch + broken depends_on — §5 step 4 must "
              "win over step 5")
    assert DEPENDENCY_UNRESOLVED not in (e.code, e.message), (
        "first-failure-wins violation: the dependency family surfaced even "
        "though the digest check enumerates earlier (§5 steps 4 < 5)")

    _assert_zero_write_store(before, service, kind,
                             event="refused precedence-foiled restore (digest)")
    intact = _archive_fingerprint(service, kind, scope, key)
    assert intact == archive_before, (
        "the coexisting-fault archive must stay intact and unconsumed on refusal")
    # The recorded digest itself is untouched by the refusal — verification
    # READS it; a refused restore never rewrites archive records.
    digest_final = _recorded_digest_now(service, kind, scope, key)
    assert digest_before == digest_final, (
        f"recorded {DIGEST_FIELD} must survive the refusal untouched: "
        f"{digest_before!r} → {digest_final!r}")
    restored = service.backend.get_skill(scope, "e-skill")
    assert restored is None, (
        "a refused restore must not install the mismatched/broken-dep payload "
        f"as an active skill, got {restored!r}")
    _assert_still_pending(service, pid)