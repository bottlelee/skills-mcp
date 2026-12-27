"""T041 — US5 SC-014 unparseable-archive variant seed: fail-closed restore
refusal for STRUCTURALLY BROKEN ``depends_on`` (frozen #10 / DR-R3F01).

Governing text (frozen sources; every quoted fragment below is a byte-exact
substring of its cited artifact and sits on one physical line each — verified
by script diff against the artifact bytes before evidence runs, T031/T032/
T038/T039/T040 precedent):

* tasks.md T041 (the authoritative task definition), body seed clause: "a legacy-style archive whose `depends_on` field is STRUCTURALLY BROKEN — e.g. non-list value, non-str entry, or invalid-slug entry (exactly the `parse_depends_on_value` raise conditions, skill.py L144–167) — WITH NO recorded digest ⇒ apply fails closed with `DEPENDENCY_UNRESOLVED` NAMING THE STRUCTURAL DEFECT, zero writes, BOTH backends observable-identical."
* tasks.md T041 body reachability sentence: "reachability context: NOT reachable via legitimate ingest (frozen #11 conclusion — out-of-band corruption only), landed at full binding strength as defense-in-depth."
* tasks.md T041 验收 line: "refusal names the structural defect (not an id); zero writes incl. archive preserved; both backends identical behavior; DR-R3F01 text quoted unaltered wherever cited in tests/comments."
* contracts/dependency-validation.md §5 DR-R3F01 verbatim blockquote — inner sentence, quoted here and at the ``DR_R3F01_QUOTE`` constant below byte-exactly (acceptance: "DR-R3F01 text quoted unaltered wherever cited in tests/comments"): "If an archived version's `depends_on` field fails to parse at apply time, the apply MUST fail closed with the same dependency-family error rather than dropping or ignoring the declarations — the identical-semantics rule of FR-001/FR-002 applies to restore ingestion as well."
* contracts/dependency-validation.md §5 Operationalization: "parse failure ⇒ refusal naming the structural defect (non-list / non-str entry / invalid slug per `parse_depends_on_value` raise conditions), zero writes, both backends observable-identical."
* contracts/dependency-validation.md §1-C5 row: "the field must also parse structurally (§5 verbatim clause)"
* contracts/dependency-validation.md §1-C5 failure-code cell: "`DEPENDENCY_UNRESOLVED` naming each unresolvable id / the structural defect; zero writes (no active file written, archive kept intact, no version/history row)."
* contracts/dependency-validation.md §1-C5 A6-interaction cell: "Applies **regardless of digest presence** — A6's proceed-with-warning path for byte verification never exempts this check (FR-013/US5-s5 triple-pinned L94/L188/L258; SC-014 both variants)."
* contracts/dependency-validation.md §5 Fault-precedence step 4: "recorded-digest verification when present (mismatch ⇒ `RESTORE_REJECTED`; missing ⇒ A6 proceed-with-warning — never a refusal source)"
* contracts/dependency-validation.md §5 Fault-precedence step 5: "strict structural parse of the archived `depends_on` (failure ⇒ `DEPENDENCY_UNRESOLVED` naming the structural defect — DR-R3F01 verbatim clause unchanged)"
* contracts/dependency-validation.md §5 silent-drop sentence (artifact line numbers are triage-era coordinates; at HEAD b63dc3e the local catch re-anchors to store/local.py L643–648 and the parser raise branches live in store/skill.py L144–167 — semantics unchanged, verified by reading both files): "This eliminates local's current silent-drop (`local.py` L469–474 catch → declarations evaporate) and closes the raw-copy divergence class (#12 parity falls out structurally when both backends write the shared prepared payload)."
* contracts/dependency-validation.md §7 zero-write discipline: "Every refusal in §1 performs all reads/validations **before** the first mutation and writes nothing on failure — no partial skill creation, no dropped stale entries, no archive removal, no status churn, no history row."
* contracts/dependency-validation.md §5 Reachability-context paragraph opener: "structurally broken `depends_on` is **not reachable via legitimate MCP ingest**"
* contracts/dependency-validation.md §5 Reachability-context closing sentence: "The clause still lands at full binding strength as defense-in-depth: parity + fail-closed posture are required regardless, and the SC-014 unparseable-archive variant seed guarantees identical refusal if a corrupted archive ever surfaces."
* contracts/error-and-config-contracts.md §1.1 ``DEPENDENCY_UNRESOLVED`` row — raised_when cell: "(b) restore ingestion — an archived version's `depends_on` declares a same-scope id that does not exist, **or** the field fails to parse structurally"
* contracts/error-and-config-contracts.md §1.1 ``DEPENDENCY_UNRESOLVED`` row — guarantee cell: "message names each unresolvable/unparseable declaration explicitly; zero writes on refusal."
* contracts/error-and-config-contracts.md §1.1 ``RESTORE_REJECTED`` row — separation cell: "Kept separate from `DEPENDENCY_UNRESOLVED` so clients can discriminate fault families without parsing messages."
* contracts/error-and-config-contracts.md §1.2 placement bullet: "apply-time dependency problems on create/update(/rollback) and all restore dependency refusals (incl. parse-failure fail-closed) → `DEPENDENCY_UNRESOLVED`."
* spec FR-013 A6-interaction sentence: "it is independent of digest presence — a legacy archive without a recorded content digest still takes A6's proceed-with-warning path for byte verification, but this dependency check runs regardless, so A6 never exempts an unresolvable declared dependency"
* spec SC-014 falsifiability clause: "removing FR-013's restore-dependency validation must make this test turn red." — tasks.md T058 row (e) extends the probe mapping explicitly to this variant: "remove FR-013 restore dependency validation incl. parse-fail branch ⇒ BOTH SC-014 variant tests red (base T040 + unparseable T041)"
* quickstart §5 walk fragment 1: "legacy-style archive whose `depends_on` field is structurally broken (e.g. non-list) **with no recorded digest** → still refused fail-closed per the R3-F01 verbatim clause"
* quickstart §5 walk fragment 2: "verify identical behavior from local and sqlite backends, archive intact in both cases."
* boxer-findings F6 section header premise token: 「需带外篡改前提」

§5 enumeration consumption discipline (dispatch rule): the canonical locus is
contracts/dependency-validation.md §5 — consumed BY POINTER here; only the
assertion-bearing fragments above (steps 4 and 5, plus the operationalization
and reachability sentences) are quoted where a test or gate depends on them.
Every seed in this module is SINGLE-FAULT: no coexistence combinations, so NO
first-failure-wins / precedence-ordering semantics are asserted here at all —
those belong to T039's landed precedence module (which owns the digest-mismatch
AND broken-depends_on combination; this module never re-authors it).

Reachability context declaration (dispatch obligation —防未来读者误判为高频路径):
per frozen #11 the fault class seeded here is NOT reachable via legitimate MCP
ingest ("structurally broken `depends_on` is **not reachable via legitimate MCP ingest**"):
structural validation gated create/update since 002 delivery and archives only
snapshot validated bytes, so the residual entry is out-of-band corruption only.
The seeds below are therefore built by direct record surgery (the F6 threat
model's attack surface, 「需带外篡改前提」), and the clause they pin lands at FULL
BINDING STRENGTH as defense-in-depth ("The clause still lands at full binding
strength as defense-in-depth: parity + fail-closed posture are required
regardless, and the SC-014 unparseable-archive variant seed guarantees identical
refusal if a corrupted archive ever surfaces.") — not as coverage of a
high-frequency legitimate path.

RED-first attribution table (observed at HEAD b63dc3e; every seeded test asserts
behavior that lands with the T043→T044→T045 chain — real pytest ids below,
per-instance; per-id container captures recorded in the tasks.md implement record):

| test id | observed today (HEAD) | unimplemented behavior it asserts (lands at) |
|---|---|---|
| ``test_non_list_depends_on_failclosed_naming_structural_defect[local-backend]`` | apply SUCCEEDS: local ``restore_skill``'s depends_on guard (store/local.py L643–648 at HEAD — the artifact's "L469–474 catch", triage-era coordinates) swallows the structural ValueError ⇒ ``depends_on = None`` ⇒ declarations evaporate from the canonical rebuild; the skill installs WITHOUT any dependency declaration and the archive dir is consumed (shutil.rmtree) — THE silent-drop this module exists to eliminate | step-5 strict structural parse inside the boundary ⇒ verbatim ``DEPENDENCY_UNRESOLVED`` NAMING THE STRUCTURAL DEFECT + zero writes incl. archive preserved (T044 prepare hoist step 5; DR-R3F01; Constitution III/VI defense-in-depth) |
| ``test_non_list_depends_on_failclosed_naming_structural_defect[sqlite-backend]`` | apply SUCCEEDS: sqlite raw-copies the tampered archive bytes (broken frontmatter line included) into skills+versions rows — no structural parse exists anywhere on this path at HEAD; the corrupt declaration goes live verbatim | same step-5 refusal on both backends, observable-identical (T044 + T045 shared prepared payload — "#12 parity falls out structurally") |
| ``test_non_string_entry_depends_on_failclosed_naming_structural_defect[*]`` | apply SUCCEEDS on both legs via the same two mechanisms (local L643–648 catch swallows the entry-type ValueError ⇒ install without declarations; sqlite raw-copy installs the list[int]) — no refusal of any family surfaces at HEAD | step-5 refusal naming the non-str-entry defect class on both backends (T044) |
| ``test_invalid_slug_entry_depends_on_failclosed_naming_structural_defect[*]`` | apply SUCCEEDS on both legs via the same two mechanisms — no refusal of any family surfaces at HEAD | step-5 refusal naming the invalid-slug defect class on both backends (T044) |

Attribution cross-check against tasks.md task texts (not this dispatch's速览):
every red asserts ONLY behavior whose landing point is named in T043/T044/T045
own text — T044 enumerates prepare step 5 verbatim ("strict structural parse of
archived `depends_on`" per §5) plus the coercion-removal obligation and the
zero-write/parity acceptance line; T043 supplies the digest field era this
module's no-digest fixture mirrors behind a PRAGMA guard (pre-feature archives
legitimately lack it, never refused for absence alone); T045 is the shared
prepared-payload write that makes #12 parse-parity structural. GREEN-first legs:
NONE — no restore-path dependency validation of ANY kind exists at HEAD (the
A6 warning surface on successful legacy restores is T038 t5's territory, not
duplicated here), so nothing already-shipped is pinned by this module.

Design decisions recorded (construction reasons; carrier disclosures required):

1. Structural boundary vs T040/T039 (duplicate-drift prevention, bidirectional):
   this module seeds ONLY STRUCTURALLY BROKEN ``depends_on`` values — the three
   raise-condition families of ``parse_depends_on_value`` at HEAD
   (store/skill.py L144–167: non-list L153–155 / non-str entry L159–161 /
   invalid-slug entry L162–164; the task text's "skill.py L144–167" anchor is
   exact at HEAD). Well-formed list + absent ids (step-6 existence resolution)
   is T040's landed module — ZERO ghost ids are seeded here, and every seeding
   gate below machine-proves parse FAILURE through the product's own parser,
   mirroring T040's gate that machine-proved parse validity. The digest-mismatch
   AND broken-depends_on co-seeded precedence combination is T039 t4's — never
   re-authored here; this module asserts NO §5 ordering semantics (single-fault
   isolation per seed).

2. No-digest seed shape (task text pins "WITH NO recorded digest" — single-fault
   attribution): after surgery the recorded digest is CLEARED to the era-
   independent legacy shape under either schema era (local: ``content_sha256``
   key removed from ``_meta.json``; sqlite: ``archived.content_sha256`` set NULL
   when the PRAGMA-guarded column exists — fixture mirror of T043's additive
   nullable migration, sibling precedent), and absence is asserted at seed time.
   With identity intact (name untouched = key slug ⇒ §5 step 3 clean) and target
   absent after delete-archive (§1-C5 premise "restore requires target absent ⇒
   no stored base exists"; precondition-asserted in the helper), step 4 branches
   A6 proceed-with-warning ("missing ⇒ A6 proceed-with-warning — never a refusal
   source") and CANNOT refuse. The only possible first failing prepare step in a
   conforming implementation is therefore step 5 — exactly this task's seam,
   interlocking with T040's step-4 semantics: under the A6 path this check still
   fails closed (§1-C5: "Applies **regardless of digest presence**…"; spec FR-013:
   "it is independent of digest presence — a legacy archive without a recorded
   content digest still takes A6's proceed-with-warning path for byte
   verification, but this dependency check runs regardless, so A6 never exempts
   an unresolvable declared dependency"). Era honesty post-T043: real pre-feature
   archives legitimately lack the field, so no-digest + broken-depends_on is a
   legitimate legacy shape in every era; a digest-bearing variant would break
   single-fault isolation (post-surgery bytes mismatch a product-recorded
   digest ⇒ step 4 could refuse first).

3. Structural-defect NAMING machine criterion (carrier decision disclosed —
   T038 A6-carrier / T039 decision-4 precedent): message WORDING is unpinned by
   any frozen artifact; the catalog obligation is "message names each
   unresolvable/unparseable declaration explicitly" and §5 operationalization
   names the three classes. Machine-checkable proxy = PER-SHAPE defect-vocabulary
   containment over the ServiceError message, with tolerance sets anchored ONLY
   in artifact vocabulary (no speculative synonyms — escape-hatch phrasings that
   miss these route via acceptance-relaxation OQ rather than silent widening):
   non-list → ("list",) [§5 class name "non-list"; parser message "must be a
   list of skill ids"]; non-str entry → ("string", "str") [§5 "non-str entry";
   parser "entries must be strings"]; invalid-slug → ("slug", "skill id") [§5
   "invalid slug"; parser "is not a valid skill id"]. The seeded defect VALUES
   are chosen so none contains another shape's vocabulary tokens (e.g. the
   invalid-slug entry 'bad_id' contains neither "slug" nor "skill id"), so an
   implementation that merely echoes the value as an unresolvable ID cannot pass
   the naming gate — teeth against exactly the forbidden misreading. The "(not
   an id)" NEGATIVE side of the acceptance line has no separately pinned
   carrier: it is enforced STRUCTURALLY (zero ghost ids seeded anywhere in this
   module) plus the positive per-shape vocabulary gates; a blanket absence
   assertion would be wrong because defect descriptions legitimately quote the
   offending raw value. Residual risk recorded, not silently widened. The raised
   CODE is asserted verbatim ``DEPENDENCY_UNRESOLVED`` (A9 binding name; catalog
   §1.2 placement bullet scopes ALL restore dependency refusals to it), never
   the ``RESTORE_REJECTED`` family ("Kept separate from `DEPENDENCY_UNRESOLVED`
   so clients can discriminate fault families without parsing messages").

4. 「BOTH backends observable-identical」 encoding (dispatch disclosure): every
   test rides tests/conftest.py::backend (local + sqlite) and the SHARED refusal
   gate enforces ONE criterion set on both legs, so backend identity is
   structurally enforced at gate level; a cross-instance equality assertion is
   not black-box-pinnable inside one instance's run, and per the task text #12
   parity "falls out structurally" once T045 lands the shared prepared payload.
   The net still catches BOTH HEAD divergence shapes today: local silent-drop vs
   sqlite raw-copy are captured per-id in the attribution table above (quickstart
   §5 walk: "verify identical behavior from local and sqlite backends, archive
   intact in both cases.").

5. Zero-write encoding ("zero writes incl. archive preserved" — acceptance
   wording): a refused apply raises with NOTHING committed anywhere — full-store
   snapshots around each op (local: every file under both scope roots byte-for-
   byte; sqlite: all-six-table row dumps ⇒ no active file, no version/history
   row, no audit/archive/status churn by construction) + named sub-assertions:
   archive fingerprint intact/unconsumed (bytes + listing), the source skill
   stays absent, its proposal stays live-pending. The mechanism-level hoist into
   lock/transaction interior lands at T044 and is not black-box-pinnable by
   design (T040 decision-5 precedent).

6. Broad capture classes for honest HEAD observation: ``_capture_apply_checked``
   classifies ('refused', ServiceError) / ('proceeded', result) / ('crashed',
   non-ServiceError exception) — the third class exists because a sibling module
   observed an uncaught post-commit crash as a real HEAD failure mode; the gate
   treats ANY non-refusal outcome as red with the observation embedded verbatim.

7. Considered-and-NOT-asserted: (a) whether an A6 proceed-with-warning surface
   also rides an operation doomed to refuse at step 5 — no frozen artifact pins
   warning-carrier behavior for refused ops (T040 decision-7 precedent; the A6
   warning obligation on SUCCESSFUL legacy restores is T038 t5's pin, not
   duplicated here); (b) propose-side behavior for unparseable archives —
   FR-013/SC-014 are apply-time obligations and ``_propose_restore`` stays a
   pure key lookup at HEAD (A8); every refusal here is seeded apply-side;
   (c) the exact ValueError TEXT step 5 surfaces — implement discretion; gates
   target defect-class vocabulary, of which echoing the parser's own message is
   one legitimate carrier among those named in decision 3.

Out-of-band premise (why fixtures touch stored records directly): frozen #11 —
structurally broken ``depends_on`` cannot survive legitimate ingest into an
archive (structural validation gated create/update since 002 delivery; archives
snapshot validated bytes), so a corrupted archive is reachable ONLY via
out-of-band corruption ("需带外篡改前提", boxer-findings F6). Direct record
surgery IS the attack surface this task pins as defense-in-depth; everything up
to each seeded fault runs through product APIs (create → delete-archive via
propose+apply). The sqlite digest-column fixture mirrors T043's persisted
additive-nullable shape behind a PRAGMA guard ⇒ every seed stays valid before
AND after that migration lands; assertions target product behavior, never the
schema mechanism.

Dual-backend: observable divergence between the legs would itself be a defect
(NFR-004). Zero skip/skipif markers; no environment-conditional exits. C-0
citation rule NOT engaged (no lifecycle-contracts §5 retention semantics
discussed, no GC invoked by this module). Standing rule 7 N/A: single-threaded
deterministic constructions only. A9 names verbatim per standing rule 2:
``DEPENDENCY_UNRESOLVED`` / ``RESTORE_REJECTED`` / ``content_sha256`` asserted as
exact strings — no re-derivation, no renaming. T058 removal-probe row (e)
designates this module's unparseable variant + T040's base variant as the
mutation target for "remove FR-013 restore dependency validation incl. parse-fail
branch": a gate that stays green under that removal is not this feature's
acceptance — here the removal lands every leg in the pytest.fail branch below
(the refusal never materializes ⇒ silent install).
"""
from __future__ import annotations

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
DIGEST_FIELD = "content_sha256"                   # data-model §5 field name

# The DR-R3F01 verbatim blockquote inner sentence — ONE canonical copy at source
# level (the module docstring bullet carries an identical copy; both are checker-
# verified byte-exact against contracts/dependency-validation.md §5). Gates
# interpolate this constant so every runtime citation stays unaltered by
# construction (acceptance: "DR-R3F01 text quoted unaltered wherever cited in
# tests/comments").
DR_R3F01_QUOTE = "If an archived version's `depends_on` field fails to parse at apply time, the apply MUST fail closed with the same dependency-family error rather than dropping or ignoring the declarations — the identical-semantics rule of FR-001/FR-002 applies to restore ingestion as well."

# --- the three seeded structural-defect shapes (task text: "non-list value,
#     non-str entry, or invalid-slug entry" = exactly the parse_depends_on_value
#     raise conditions at HEAD store/skill.py L144–167; decision 1). Each raw
#     frontmatter line is inserted verbatim into the archive's canonical
#     frontmatter by surgery; EXPECTED_RAW pins what YAML must hand the parser so
#     the seeding gate proves WHICH raise branch the seed exercises. Defect VALUES
#     are vocabulary-free (decision 3): none contains "list"/"string"/"str"/
#     "slug"/"skill id", so echoing a value as an unresolvable id cannot pass a
#     naming gate vacuously.

DEFECT_NON_LIST_LINE = "depends_on: solo-corrupt-value"    # YAML scalar str → non-list branch (L153–155)
DEFECT_NON_LIST_EXPECTED_RAW = "solo-corrupt-value"
DEFECT_NON_STR_ENTRY_LINE = "depends_on: [1337]"           # list[int] → entry-type branch (L159–161)
DEFECT_NON_STR_ENTRY_EXPECTED_RAW = [1337]
DEFECT_INVALID_SLUG_LINE = "depends_on: ['bad_id']"        # underscore fails SLUG_RE → invalid-slug branch (L162–164)
DEFECT_INVALID_SLUG_EXPECTED_RAW = ["bad_id"]

# Per-shape defect-vocabulary tolerance sets — anchored ONLY in artifact
# vocabulary (§5 operationalization class names + the parser's own raise-message
# words), decision 3. Any() containment: one accurate class descriptor per
# message is the acceptance criterion ("refusal names the structural defect").
DEFECT_VOCABULARY = {
    "non-list": ("list",),
    "non-str-entry": ("string", "str"),
    "invalid-slug": ("slug", "skill id"),
}


# --- seeding helpers (house pattern, T038/T039/T040 sibling modules: everything
#     up to the seeded fault runs through the service API; surgery only on records)

def _seed(service, scope: str, slug: str):
    """Create + apply a skill so an archive/delete flow has a live source."""
    content = build_skill_content(slug, f"description of {slug}", [],
                                  valid_skill_body(), scope=scope)
    p = service.propose(action="create", scope=scope, skill_id=slug,
                        content=content, reason=f"seed {slug}")
    assert p["ok"], p
    res = service.apply(p["proposal_id"], session="t041-seed")
    assert res["ok"], res


def _archive_via_delete(service, scope: str, slug: str) -> str:
    """Delete ``slug`` through the ordinary propose+apply flow so a real archive
    entry exists; returns its storage key (``<slug>__<stamp>`` shape). The target
    is ABSENT afterwards — restore's precondition and §1-C5's newly-declared
    premise ("restore requires target absent ⇒ no stored base exists")."""
    d = service.propose(action="delete", scope=scope, skill_id=slug,
                        reason=f"archive {slug}")
    assert d["ok"], d
    res = service.apply(d["proposal_id"], session="t041-seed")
    assert res["ok"], res
    keys = [a["key"] for a in service.backend.list_archives(scope)
            if a["slug"] == slug]
    assert len(keys) == 1, f"expected exactly one archive for {slug!r}: {keys}"
    return keys[0]


def _propose_restore(service, scope: str, slug: str) -> str:
    """propose(action=restore) is a pure key lookup + presence check at HEAD and
    must keep succeeding for every seeded fault here (all refusals are apply-side;
    decision 7(b) — FR-013/SC-014 pin the APPLY-time seam, A8)."""
    p = service.propose(action="restore", scope=scope, skill_id=slug,
                        reason=f"restore {slug}")
    assert p["ok"], p
    return p["proposal_id"]


# --- out-of-band archive surgery (the frozen-#11 attack surface; decision 1/7) --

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


def _add_structural_defect(text: str, defect_line: str, expected_raw, token: str) -> str:
    """THE seeded fault (decision 1): insert ONE raw frontmatter line whose value
    is STRUCTURALLY BROKEN — just before the closing fence so every other byte
    stays identical.

    Seeding gates (all product-parser-based, so a slip fails loudly at seed time):
    (a) frontmatter must NOT degrade to ``{}`` — split_markdown silently returns an
        empty dict on YAML failure and the fault would evaporate before step 5;
    (b) the parsed raw value equals ``expected_raw`` EXACTLY ⇒ the seed exercises
        precisely the intended raise branch, nothing adjacent;
    (c) ``parse_depends_on_value`` RAISES ValueError on it ⇒ any conforming step-5
        strict parse must fire (this is T040's validity gate mirrored — this module
        may only ever seed structural defects);
    (d) every other frontmatter key stays byte-equal pre/post surgery (identity
        intact ⇒ §5 step 3 cannot be this seed's failure source);
    (e) no incidental body collision with the defect token."""
    fm, body = _tamper_frontmatter_lines(text)
    out = _join_parts(fm[:-1] + [defect_line, fm[-1]], body)
    assert out != text, "surgery did not change the archive content"
    parsed = split_markdown(out)
    got_fm = parsed.frontmatter
    assert isinstance(got_fm, dict) and "name" in got_fm, (
        f"surgery gate: frontmatter degraded to {got_fm!r} — a YAML-level break "
        "would evaporate the fault before step 5 instead of seeding it")
    assert "depends_on" in got_fm, (
        "surgery gate: depends_on must be PRESENT with a broken value — absence "
        "is 'no dependencies', not this task's fault class")
    assert got_fm["depends_on"] == expected_raw, (
        f"surgery gate: raw parsed value must equal {expected_raw!r} exactly so "
        f"the seed exercises precisely the intended raise branch, got {got_fm['depends_on']!r}")
    raised = None
    try:
        parse_depends_on_value(got_fm["depends_on"])
    except ValueError as exc:
        raised = exc
    assert raised is not None, (
        "surgery gate: the product's OWN parser must raise on the seeded value — "
        "this module may only seed STRUCTURAL defects (T040 boundary mirrored)")
    before = split_markdown(text).frontmatter
    after = {k: v for k, v in got_fm.items() if k != "depends_on"}
    assert before == after, (
        "dep surgery must not touch any other frontmatter key — identity stays "
        "intact so §5 step 3 cannot be this seed's failure source")
    assert token not in parsed.body, (
        f"no incidental body collision with the defect token {token!r}")
    return out


def _local_archive_paths(backend, scope: str, key: str):
    adir = Path(backend.scope_root(scope)) / "archive" / key
    return adir, adir / "skill.md", adir / "_meta.json"


def _tamper_local_archive(backend, scope: str, key: str, transform) -> None:
    _adir, sm, _meta = _local_archive_paths(backend, scope, key)
    assert sm.is_file(), f"archive skill.md missing for {key!r}"
    sm.write_text(transform(sm.read_text(encoding="utf-8")), encoding="utf-8")


def _sqlite_archived_row(service, scope: str, key: str):
    conn = service.backend._conn()   # house pattern (T026/T037/T040 surgery precedent)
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


# --- digest axis: forced LEGACY shape (task text pins "WITH NO recorded digest";
#     decision 2 — sibling-module precedent, era-independent under both eras) ----

def _clear_recorded_digest(service, kind: str, scope: str, key: str) -> None:
    """Force the LEGACY no-digest shape under EITHER schema era: pre-T043 this is
    native; post-T043 a real legacy row carries NULL / lacks the key entirely.
    Without clearing, a post-surgery archive in the T043+ era would carry a
    product-recorded digest over PRE-surgery bytes (mismatch ⇒ step 4 could refuse
    first) and single-fault attribution would break."""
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
            # Fixture-side mirror of T043's additive nullable column (the guarded
            # connect-time migration shape); assertions below target product
            # behavior, never this schema mechanism.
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
                # materialized by file_lock's open(path, "a+") (store/lock.py; acquired inside
                # apply()'s pre-write lock chain). Not store state: excluding them keeps the
                # sweep aligned with its disciplines' intent (no partial skill creation, no
                # dropped stale entries, no archive removal, no status churn, no history row).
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
    dep-validation §7 zero-write discipline (「Every refusal in §1 performs all reads/validations **before** the first mutation and writes nothing on failure — no partial skill creation, no dropped stale entries, no archive removal, no status churn, no history row.") + T041 验收 ("zero writes incl. archive preserved")."""
    after = _store_snapshot(service, kind)
    problems = _snapshot_diff_summary(before, after)
    assert not problems, (
        f"{event}: a refused restore must write NOTHING to the store "
        "(dep-validation §7 zero-write discipline), but the following surfaces "
        f"moved ({len(problems)}): " + "; ".join(problems[:24]))


def _archive_fingerprint(service, kind: str, scope: str, key: str) -> dict:
    """Named 'archive preserved' evidence (T041 验收 wording), separate from the
    generic sweep so a failure message points straight at the archive."""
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


# --- refusal capture + gates (T040 gate-helper pattern extended with the honest
#     observation classes of decision 6) ------------------------------------------

def _capture_apply_checked(service, pid: str):
    """(class, payload) for one apply: ('refused', ServiceError) | ('proceeded',
    result-dict) | ('crashed', non-ServiceError exception). Captures WITHOUT
    failing — the third class exists because a sibling module observed an
    uncaught post-commit crash as a real HEAD failure mode (decision 6); any
    outcome that is not a catalog refusal fails the gate below."""
    try:
        return ("proceeded", service.apply(pid, session="t041"))
    except ServiceError as e:
        return ("refused", e)
    except Exception as e:   # noqa: BLE001 — honest observation, routed to pytest.fail
        return ("crashed", e)


def _assert_failclosed_refusal(captured, *, event: str, shape: str,
                               extra_context: tuple[str, ...] = ()):
    """The module's refusal gate. apply must have raised ``ServiceError`` with the
    verbatim code ``DEPENDENCY_UNRESOLVED``; a silent success (proceeded/crashed)
    or any other family fails the test immediately with the observation embedded —
    this is how DR-R3F01 and SC-014 falsifiability bite ("removing FR-013's
    restore-dependency validation must make this test turn red." / T058 row (e)):
    removal lands every leg in this branch."""
    obs_class, payload = captured
    ctx = ("\n  " + "\n  ".join(extra_context)) if extra_context else ""
    if obs_class != "refused":
        pytest.fail(
            f"{event}: apply MUST fail closed with {DEPENDENCY_UNRESOLVED} naming "
            f"the structural defect ({shape}) and write nothing — DR-R3F01 verbatim: "
            f"{DR_R3F01_QUOTE} — but the observation was {obs_class!r}: {payload!r}{ctx}")
    e: ServiceError = payload
    assert e.code == DEPENDENCY_UNRESOLVED, (
        f"{event}: expected verbatim code {DEPENDENCY_UNRESOLVED!r} — catalog §1.2 "
        f"placement bullet scopes ALL restore dependency refusals (incl. parse-failure "
        f"fail-closed) to this single shared identifier, kept separate from "
        f"{RESTORE_REJECTED!r} so clients can discriminate fault families without "
        f"parsing messages; a {RESTORE_REJECTED!r} here could ALSO mean the missing "
        f"digest itself refused (violating §5 step 4: recorded-digest verification "
        f"when present (mismatch ⇒ `RESTORE_REJECTED`; missing ⇒ A6 proceed-with-warning "
        f"— never a refusal source)) — got {e.code!r}: {e.message}{ctx}")
    return e


def _assert_names_structural_defect(e: ServiceError, shape: str, *, event: str):
    """Decision 3's criterion: the message must carry at least one defect-vocabulary
    token of THIS shape (any-of containment — naming the structural defect is one
    requirement per message, unlike T040's EACH-id individual assertions). The
    seeded value is vocabulary-free so echoing it as an unresolvable id cannot pass
    vacuously; wording beyond artifact vocabulary routes via acceptance-relaxation
    OQ, not silent widening."""
    vocab = DEFECT_VOCABULARY[shape]
    assert any(tok in e.message for tok in vocab), (
        f"{event}: the refusal must NAME THE STRUCTURAL DEFECT ({shape}) — task "
        f"验收: refusal names the structural defect (not an id); §5 operationalization: "
        f"parse failure ⇒ refusal naming the structural defect; catalog guarantee: "
        f"message names each unresolvable/unparseable declaration explicitly — but no "
        f"defect vocabulary {vocab} for shape {shape!r} appears in the message: "
        f"{e.message!r}")


# --- seed builder shared by all three tests (single-fault isolation, decision 1/2)

def _seed_unparseable_archive(service, kind: str, scope: str, slug: str, *,
                              defect_line: str, expected_raw, token: str):
    """Create → delete-archive (product APIs) → structural-defect surgery
    (out-of-band premise) → digest cleared to the legacy shape. Returns the
    archive key. Identity intact + target absent + NO recorded digest are all
    asserted here ⇒ step 5 is the ONLY possible first failing prepare step in a
    conforming implementation."""
    _seed(service, scope, slug)
    key = _archive_via_delete(service, scope, slug)
    assert service.backend.get_skill(scope, slug) is None, (
        f"precondition: {slug} must be absent after the delete-archive step — "
        "the §1-C5 premise of this whole family (restore requires target absent "
        "⇒ no stored base exists)")

    _apply_archive_surgery(
        service, kind, scope, key,
        lambda t: _add_structural_defect(t, defect_line, expected_raw, token))

    # No-digest shape pinned by the task text ("WITH NO recorded digest") —
    # era-independent legacy shape under either schema era (decision 2).
    _clear_recorded_digest(service, kind, scope, key)
    assert _recorded_digest_now(service, kind, scope, key) is None, (
        "seed precondition: the archive must carry NO recorded digest — with one "
        "present, step-4 verification could become this seed's failure source and "
        "single-fault attribution would break")
    return key


# --- 1. non-list value shape -----------------------------------------------------

def test_non_list_depends_on_failclosed_naming_structural_defect(backend):
    """tasks.md T041 body clause, non-list leg: a legacy-style archive whose depends_on field is STRUCTURALLY BROKEN (non-list scalar here) WITH NO recorded digest ⇒ apply fails closed with DEPENDENCY_UNRESOLVED NAMING THE STRUCTURAL DEFECT. DR-R3F01 verbatim (constant above; docstring bullet carries the identical copy): "If an archived version's `depends_on` field fails to parse at apply time, the apply MUST fail closed with the same dependency-family error rather than dropping or ignoring the declarations — the identical-semantics rule of FR-001/FR-002 applies to restore ingestion as well." This is THE regression net eliminating local's silent-drop (store/local.py L643–648 catch at HEAD)."""
    config, service, kind = backend
    scope = "global"
    key = _seed_unparseable_archive(
        service, kind, scope, "e-skill",
        defect_line=DEFECT_NON_LIST_LINE,
        expected_raw=DEFECT_NON_LIST_EXPECTED_RAW,
        token="solo-corrupt-value")

    pid = _propose_restore(service, scope, "e-skill")
    _assert_still_pending(service, pid)
    archive_before = _archive_fingerprint(service, kind, scope, key)
    before = _store_snapshot(service, kind)

    captured = _capture_apply_checked(service, pid)
    ctx = (
        "tasks.md T041 验收: refusal names the structural defect (not an id); zero writes incl. archive preserved; both backends identical behavior.",
        "quickstart §5 walk: legacy-style archive whose `depends_on` field is structurally broken (e.g. non-list) **with no recorded digest** → still refused fail-closed per the R3-F01 verbatim clause",
        "dep-validation §1-C5 A6-interaction cell: Applies **regardless of digest presence** — A6's proceed-with-warning path for byte verification never exempts this check (FR-013/US5-s5 triple-pinned L94/L188/L258; SC-014 both variants).",
        "dep-validation §5 step 5: strict structural parse of the archived `depends_on` (failure ⇒ `DEPENDENCY_UNRESOLVED` naming the structural defect — DR-R3F01 verbatim clause unchanged)",
    )
    e = _assert_failclosed_refusal(
        captured, event="non-list depends_on restore (structural-defect seed; "
                         "DR-R3F01 fail-closed net vs local silent-drop)",
        shape="non-list", extra_context=ctx)
    _assert_names_structural_defect(e, "non-list",
                                    event="non-list structural-defect refusal")

    # Zero-write sweep + named sub-assertions per the acceptance wording.
    _assert_zero_write_store(before, service, kind,
                             event="refused non-list depends_on restore")
    assert _archive_fingerprint(service, kind, scope, key) == archive_before, (
        "the seeded archive must stay intact and unconsumed on refusal — task 验收: "
        "zero writes incl. archive preserved; §7: no archive removal")
    assert service.backend.get_skill(scope, "e-skill") is None, (
        "a refused restore must not install the structurally-broken-depends_on "
        "payload as an active skill — dropping or ignoring the declarations is "
        "exactly what DR-R3F01 forbids")
    _assert_still_pending(service, pid)


# --- 2. non-str entry shape -------------------------------------------------------

def test_non_string_entry_depends_on_failclosed_naming_structural_defect(backend):
    """tasks.md T041 body clause, non-str-entry leg: a legacy-style archive whose depends_on field is STRUCTURALLY BROKEN (list containing a non-string entry here) WITH NO recorded digest ⇒ apply fails closed with DEPENDENCY_UNRESOLVED NAMING THE STRUCTURAL DEFECT. DR-R3F01 verbatim (constant above): "If an archived version's `depends_on` field fails to parse at apply time, the apply MUST fail closed with the same dependency-family error rather than dropping or ignoring the declarations — the identical-semantics rule of FR-001/FR-002 applies to restore ingestion as well." Single-fault isolation (decisions 1/2): structurally a LIST, so step-6 existence resolution never comes into play — the parse itself must fail at the entry-type branch."""
    config, service, kind = backend
    scope = "global"
    key = _seed_unparseable_archive(
        service, kind, scope, "e-skill",
        defect_line=DEFECT_NON_STR_ENTRY_LINE,
        expected_raw=DEFECT_NON_STR_ENTRY_EXPECTED_RAW,
        token="1337")

    pid = _propose_restore(service, scope, "e-skill")
    _assert_still_pending(service, pid)
    archive_before = _archive_fingerprint(service, kind, scope, key)
    before = _store_snapshot(service, kind)

    captured = _capture_apply_checked(service, pid)
    ctx = (
        "tasks.md T041 body: a legacy-style archive whose `depends_on` field is STRUCTURALLY BROKEN — e.g. non-list value, non-str entry, or invalid-slug entry (exactly the `parse_depends_on_value` raise conditions, skill.py L144–167) — WITH NO recorded digest ⇒ apply fails closed with `DEPENDENCY_UNRESOLVED` NAMING THE STRUCTURAL DEFECT",
        "dep-validation §5 step 5: strict structural parse of the archived `depends_on` (failure ⇒ `DEPENDENCY_UNRESOLVED` naming the structural defect — DR-R3F01 verbatim clause unchanged)",
    )
    e = _assert_failclosed_refusal(
        captured, event="non-str-entry depends_on restore (structural-defect "
                        "seed; entry-type raise branch of parse_depends_on_value)",
        shape="non-str-entry", extra_context=ctx)
    _assert_names_structural_defect(e, "non-str-entry",
                                    event="non-str-entry structural-defect refusal")

    _assert_zero_write_store(before, service, kind,
                             event="refused non-str-entry depends_on restore")
    assert _archive_fingerprint(service, kind, scope, key) == archive_before, (
        "the seeded archive must stay intact and unconsumed on refusal — task 验收: "
        "zero writes incl. archive preserved; §7: no archive removal")
    assert service.backend.get_skill(scope, "e-skill") is None, (
        "a refused restore must not install the structurally-broken-depends_on "
        "payload as an active skill — dropping or ignoring the declarations is "
        "exactly what DR-R3F01 forbids")
    _assert_still_pending(service, pid)


# --- 3. invalid-slug entry shape ---------------------------------------------------

def test_invalid_slug_entry_depends_on_failclosed_naming_structural_defect(backend):
    """tasks.md T041 body clause, invalid-slug leg: a legacy-style archive whose depends_on field is STRUCTURALLY BROKEN (a string entry failing SLUG_RE here) WITH NO recorded digest ⇒ apply fails closed with DEPENDENCY_UNRESOLVED NAMING THE STRUCTURAL DEFECT. DR-R3F01 verbatim (constant above): "If an archived version's `depends_on` field fails to parse at apply time, the apply MUST fail closed with the same dependency-family error rather than dropping or ignoring the declarations — the identical-semantics rule of FR-001/FR-002 applies to restore ingestion as well." Decision 3 teeth: the seeded entry value 'bad_id' is vocabulary-free, so an implementation naming it as an unresolvable ID instead of the defect class fails the naming gate."""
    config, service, kind = backend
    scope = "global"
    key = _seed_unparseable_archive(
        service, kind, scope, "e-skill",
        defect_line=DEFECT_INVALID_SLUG_LINE,
        expected_raw=DEFECT_INVALID_SLUG_EXPECTED_RAW,
        token="bad_id")

    pid = _propose_restore(service, scope, "e-skill")
    _assert_still_pending(service, pid)
    archive_before = _archive_fingerprint(service, kind, scope, key)
    before = _store_snapshot(service, kind)

    captured = _capture_apply_checked(service, pid)
    ctx = (
        "tasks.md T041 验收: refusal names the structural defect (not an id); zero writes incl. archive preserved; both backends identical behavior.",
        "dep-validation §5 step 5: strict structural parse of the archived `depends_on` (failure ⇒ `DEPENDENCY_UNRESOLVED` naming the structural defect — DR-R3F01 verbatim clause unchanged)",
        "spec FR-013 A6-interaction sentence: it is independent of digest presence — a legacy archive without a recorded content digest still takes A6's proceed-with-warning path for byte verification, but this dependency check runs regardless, so A6 never exempts an unresolvable declared dependency",
    )
    e = _assert_failclosed_refusal(
        captured, event="invalid-slug depends_on restore (structural-defect seed; "
                        "SLUG_RE violation branch of parse_depends_on_value)",
        shape="invalid-slug", extra_context=ctx)
    _assert_names_structural_defect(e, "invalid-slug",
                                    event="invalid-slug structural-defect refusal")

    _assert_zero_write_store(before, service, kind,
                             event="refused invalid-slug depends_on restore")
    assert _archive_fingerprint(service, kind, scope, key) == archive_before, (
        "the seeded archive must stay intact and unconsumed on refusal — task 验收: "
        "zero writes incl. archive preserved; §7: no archive removal")
    assert service.backend.get_skill(scope, "e-skill") is None, (
        "a refused restore must not install the structurally-broken-depends_on "
        "payload as an active skill — dropping or ignoring the declarations is "
        "exactly what DR-R3F01 forbids")
    _assert_still_pending(service, pid)