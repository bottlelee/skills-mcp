"""T041 — US5 SC-014 unparseable-archive variant seeds (frozen #10 / R3-F01).

Governing text (frozen sources; every quoted fragment below is a byte-exact
substring of its cited artifact and sits on one physical line each — verified
by script diff against the artifact bytes before evidence runs, T031/T032/
T038/T039/T040 precedent):

* tasks.md T041 (the authoritative task definition), body clause: "a legacy-style archive whose `depends_on` field is STRUCTURALLY BROKEN — e.g. non-list value, non-str entry, or invalid-slug entry (exactly the `parse_depends_on_value` raise conditions, skill.py L144–167) — WITH NO recorded digest ⇒ apply fails closed with `DEPENDENCY_UNRESOLVED` NAMING THE STRUCTURAL DEFECT, zero writes, BOTH backends observable-identical."
* tasks.md T041 验收 line: "refusal names the structural defect (not an id); zero writes incl. archive preserved; both backends identical behavior; DR-R3F01 text quoted unaltered wherever cited in tests/comments."
* contracts/dependency-validation.md §5 DR-R3F01 verbatim blockquote — this module's highest-priority citation, quoted UNALTERED per the acceptance line above (the fidelity checker verifies byte-identity against the contract file itself, and every other mention in this module points here instead of re-quoting): "If an archived version's `depends_on` field fails to parse at apply time, the apply MUST fail closed with the same dependency-family error rather than dropping or ignoring the declarations — the identical-semantics rule of FR-001/FR-002 applies to restore ingestion as well."
* contracts/dependency-validation.md §5 Operationalization: "The prepare step parses strictly before any write; parse failure ⇒ refusal naming the structural defect (non-list / non-str entry / invalid slug per `parse_depends_on_value` raise conditions), zero writes, both backends observable-identical."
* contracts/dependency-validation.md §5 Operationalization (this module's regression-net target): "This eliminates local's current silent-drop (`local.py` L469–474 catch → declarations evaporate) and closes the raw-copy divergence class"
  Coordinate note: the contract's ``local.py`` L469–474 is a triage-era coordinate; at HEAD 63d6528 the silent-drop catch lives in ``restore_skill`` at local.py **L643–648** (the ``except ValueError: depends_on = None`` branch under ``if "depends_on" in fm:``) — re-anchored this round per dispatch and recorded; the quoted contract bytes keep their original coordinates.
* contracts/dependency-validation.md §5 Fault-precedence step 5 (this module's seam): "strict structural parse of the archived `depends_on` (failure ⇒ `DEPENDENCY_UNRESOLVED` naming the structural defect — DR-R3F01 verbatim clause unchanged)"
* contracts/dependency-validation.md §5 Fault-precedence step 4 (the no-digest seed shape's isolation premise): "recorded-digest verification when present (mismatch ⇒ `RESTORE_REJECTED`; missing ⇒ A6 proceed-with-warning — never a refusal source)"
* contracts/dependency-validation.md §5 Reachability-context: "structurally broken `depends_on` is **not reachable via legitimate MCP ingest**" + "Residual entry = out-of-band corruption only (excluded attacker model, NFR-005)." + "The clause still lands at full binding strength as defense-in-depth"
* contracts/dependency-validation.md §7 zero-write discipline: "Every refusal in §1 performs all reads/validations **before** the first mutation and writes nothing on failure — no partial skill creation, no dropped stale entries, no archive removal, no status churn, no history row."
* contracts/error-and-config-contracts.md §1.1 ``DEPENDENCY_UNRESOLVED`` row — raised_when cell (restore clause): "(b) restore ingestion — an archived version's `depends_on` declares a same-scope id that does not exist, **or** the field fails to parse structurally"
* contracts/error-and-config-contracts.md §1.1 ``DEPENDENCY_UNRESOLVED`` row — guarantee cell: "message names each unresolvable/unparseable declaration explicitly; zero writes on refusal."
* contracts/error-and-config-contracts.md §1.1 ``RESTORE_REJECTED`` row — guarantee cell (family separation): "Kept separate from `DEPENDENCY_UNRESOLVED` so clients can discriminate fault families without parsing messages."
* contracts/error-and-config-contracts.md §1.2 placement bullet: "apply-time dependency problems on create/update(/rollback) and all restore dependency refusals (incl. parse-failure fail-closed) → `DEPENDENCY_UNRESOLVED`."
* quickstart.md §5 walk: "legacy-style archive whose `depends_on` field is structurally broken (e.g. non-list) **with no recorded digest** → still refused fail-closed per the R3-F01 verbatim clause" + "A6 warning path never exempts it; verify identical behavior from local and sqlite backends, archive intact in both cases."
* boxer-findings F6 section header premise: 「需带外篡改前提」
* src/mcp_skills/store/skill.py HEAD raise-message anchors (classification evidence — current-source bytes, NOT contract-frozen wording); the three ValueError branches of ``parse_depends_on_value`` at HEAD 63d6528 (function span L144–167 exactly as the task text anchors): "frontmatter 'depends_on' must be a list of skill ids" (non-list branch, L153–155) / "frontmatter 'depends_on' entries must be strings" (non-str-entry branch, L159–161) / invalid-slug branch rendered tail "is not a valid skill id" (f-string at L162–164).

Reachability context — declaration duty (frozen #11 conclusion; recorded here
AND in the tasks.md implement record so future readers do NOT misjudge these
seeds as a high-frequency legitimate path): structurally broken ``depends_on``
in an archive is not reachable via legitimate MCP ingest — structural validation
gated create/update since 002 delivery and archives only snapshot validated
bytes; on the residual entry the contract is verbatim: "Residual entry = out-of-band corruption only (excluded attacker model, NFR-005)." The faults are therefore seeded by direct record surgery (boxer-findings F6's 「需带外篡改前提」 framing — the surgery IS the attack surface), yet the clause lands at FULL BINDING STRENGTH: "The clause still lands at full binding strength as defense-in-depth", and the contract pins this module's role verbatim — "the SC-014 unparseable-archive variant seed guarantees identical refusal if a corrupted archive ever surfaces". A red here is evidence the fail-closed guarantee is absent — never evidence that users can hit the shape through normal tool use.

§5 enumeration consumption discipline (dispatch rule): the canonical locus is
contracts/dependency-validation.md §5 「Fault precedence (pinned)」 paragraph —
consumed BY POINTER, never re-typed; only the assertion-bearing step fragments
above (steps 4 and 5) are quoted where a test depends on them. This module
seeds SINGLE-FAULT no-digest archives ONLY: no coexistence combinations (those
are T039's landed precedence module), so first-failure-wins itself is not
re-asserted here. Single-fault design consequence: with the archive present, the target absent (precondition-gated), identity untouched (surgery-gated) and no recorded digest (§5 step 4 branches A6 proceed-with-warning — "never a refusal source"), the ONLY possible first failing prepare step in a conforming implementation is step 5 — exactly this task's seam.

RED-first attribution table (observed at pre-hardening HEAD 63d6528; every
seeded test asserts behavior that lands with the T043→T044→T045 chain — real
pytest ids below, per-instance; the local/sqlite failure modes are listed
SEPARATELY because this task's raison d'être is the regression net over their
split — local evaporates the declarations, sqlite installs them raw):

| test id | observed today (HEAD) | unimplemented behavior it asserts (lands at) |
|---|---|---|
| ``test_non_list_depends_on_refused_naming_defect[local-backend]`` | apply SUCCEEDS: local ``restore_skill``'s catch at re-anchored local.py L643–648 swallows the structural ValueError ⇒ ``depends_on = None``, the canonical rebuild silently DROPS the declaration (「declarations evaporate」 — exactly the silent-drop class DR-R3F01 forbids), installs the skill as a new version and consumes the archive dir | step-5 strict structural parse inside the boundary ⇒ verbatim ``DEPENDENCY_UNRESOLVED`` naming the non-list defect + zero writes incl. archive preserved (T044 prepare hoist step 5; DR-R3F01) |
| ``test_non_list_depends_on_refused_naming_defect[sqlite-backend]`` | apply SUCCEEDS: sqlite ``restore_skill`` raw-copies the tampered archive bytes into skills+versions rows — the broken non-list field is installed verbatim (the raw-copy divergence class; #12 parity falls out structurally when both backends write the shared prepared payload) | same step-5 refusal on both backends (T044 + T045 shared payload; NFR-004) |
| ``test_non_string_entry_refused_naming_defect[local-backend]`` | apply SUCCEEDS — identical silent-drop mechanism to the non-list form (the per-entry ValueError is swallowed by the same catch ⇒ declarations evaporate) | step-5 refusal naming the non-str-entry defect; zero writes + archive preserved (T044) |
| ``test_non_string_entry_refused_naming_defect[sqlite-backend]`` | apply SUCCEEDS — raw-copy installs ``depends_on: [7]`` verbatim into the store | same step-5 refusal (T044/T045; NFR-004) |
| ``test_invalid_slug_entry_refused_naming_defect[local-backend]`` | apply SUCCEEDS — identical silent-drop mechanism (invalid-slug ValueError swallowed ⇒ declarations evaporate) | step-5 refusal naming the invalid-slug defect (not an unresolvable-id framing); zero writes + archive preserved (T044) |
| ``test_invalid_slug_entry_refused_naming_defect[sqlite-backend]`` | apply SUCCEEDS — raw-copy installs ``depends_on: [BAD_SLUG_X]`` verbatim into the store | same step-5 refusal (T044/T045; NFR-004) |

HEAD mechanism capture (throwaway diagnostic run against both backends this
round — /tmp scratch only, never committed; the delivery evidence remains the
container runs): every leg's apply PROCEEDS with ``ok=True``. On LOCAL all
three forms install a skill whose frontmatter carries NO ``depends_on`` key at
all — the declaration evaporated through the re-anchored L643–648 catch, which
is "rather than dropping or ignoring the declarations" (DR-R3F01 fragment) made
concrete — and the archive dir is consumed. On SQLITE the raw tampered value is
installed verbatim (``42`` int / ``[7]`` list / ``['BAD_SLUG_X']`` list; reading
the installed bytes back through the product parser STILL RAISES each form's
branch error) and the archived row is deleted. Same proceed-observation,
divergent downstream corruption: the local half is this module's silent-drop
regression net ("declarations evaporate"), the sqlite half is the raw-copy
divergence class that #12 parity closes structurally when both backends write
the shared prepared payload (T045).

GREEN-first legs declared: **NONE this round** — no restore-path dependency
validation of ANY kind exists at HEAD, so all six instances are designed reds
(contrast T038's t4/t5 nets and T040's vacuous-parity note, which remain in
their own modules).

Design decisions recorded (construction reasons, dispatch-required):

1. Form coverage = the HEAD raise-branch enumeration, one case per branch:
   non-list value (``depends_on: 42`` — an int scalar; yaml yields ``int``, so
   no reading can mistake it for a declared id), non-str entry
   (``depends_on: [7]`` — list-shaped but the entry fails the str check, i.e.
   strictly deeper than form A in the parser's own order), invalid-slug entry
   (``depends_on: [BAD_SLUG_X]`` — strings throughout, SLUG_RE rejects). The
   task text anchors the raise conditions at skill.py L144–167; VERIFIED exact
   at HEAD 63d6528 (branch spans L153–155 / L159–161 / L162–164 — quoted as
   source anchors above, not contract wording). Value-choice rationale for the
   "(not an id)" contrast: forms A/B contain NO slug-shaped token anywhere in
   the fault, so a pure id-naming implementation has nothing legitimate to
   name; form C's single string entry IS the defect — a faithful naming must
   describe its slug-validity failure (leg-P vocabulary below requires
   exactly that), and an existence-framed refusal over it trips leg N.

2. Single-fault isolation per seed (§5 steps 1–7 walked): archive present via
   the real product create→delete-archive flow (step 1 clean); target absent
   after delete-archive, precondition-asserted (step 2 clean — restore requires
   its target absent, so this is the EXPECTED state, not a fault); frontmatter
   ``name`` untouched = storage-key slug, every other key byte-equal pre/post
   surgery (step 3 clean, gate-enforced); digest CLEARED to the era-independent
   legacy shape and absence asserted at seed time (§5 step 4 branches A6
   proceed-with-warning and cannot refuse; the verbatim-code gate simultaneously
   proves this direction — a ``RESTORE_REJECTED`` for MISSING digest would fail
   it). The seeded structural fault is step 5; steps 6–7 sit behind it in the
   enumeration and are unreachable once parsing fails. This is the task-text-
   pinned seed shape ("WITH NO recorded digest"): with no digest interference,
   ANY refusal necessarily belongs to the dependency family — single-fault
   isolation interlocks with T040's step-4 「never a refusal source」 semantics
   from the other side (T040 test 2 proved it for ghost ids; this module proves
   it for structural defects).

3. Naming machine criterion (MY design per dispatch — disclosed, not silent):
   NO frozen artifact pins refusal-message WORDING anywhere (the catalog binds only the code name and "message names each unresolvable/unparseable declaration explicitly"); carrier surface unpinned ⇒ same decision class as T038's A6-carrier note / T039 decision 4, residual risk recorded below. Quotation discipline for this paragraph: backticked items are designed machine-literal vocabulary (mirroring the HEAD parser-message fragments quoted in the header bullets), NOT artifact quotations; double-quoted spans remain byte-exact artifact citations. Two legs per form, both machine-checked:
   - leg P (defect-naming containment): the message must contain ≥1 token from a disclosed per-form tolerance set — HEAD parser-message fragments' own vocabulary (`must be a list` / `not a list` / `list of skill ids`; `entries must be strings` / `must be strings` / `not a string` / `non-string`; `valid skill id` / `not a valid` / `invalid slug` / `slug`) PLUS the shared generic structural-family tokens (`structural`, `parse`). §5 operationalization itself names the failure family, so an implementation faithfully wording its refusal as a strict structural parse failure — or simply saying it could not be parsed — passes via the shared tokens. Case-insensitive containment.
   - leg N (anti-misreading tripwire): the message must NOT contain the pure existence-refusal phrases (`does not exist` / `not found` — mirroring FORBIDDEN_EXISTENCE_TOKENS) — a step-5 parse refusal cannot legitimately speak of STORE existence, because a failed parse yields zero ids to resolve; any such phrasing is exactly the forbidden id-only misreading ("names the structural defect (not an id)").
   Teeth direction verified by construction: removing FR-013 restore dependency
   validation incl. the parse-fail branch (T058 removal-probe row (e)) lands
   every leg in the silent-success ``pytest.fail`` of ``_assert_dep_refusal``,
   and an implementation that refuses but names only ids fails BOTH legs for
   forms A/B (no form vocabulary present; existence phrasing trips N) — the
   criterion is not vacuous against exactly the misreading it polices.
   Residual risk (both directions, honest): a faithful naming using wording
   outside every tolerance set could false-red (mitigated by the breadth above
   incl. the generic family); leg N's phrase list is deliberately narrow to
   avoid over-pinning unpinned carrier prose.

4. Zero-write encoding (acceptance: "zero writes incl. archive preserved"):
   full-store snapshots around every demanded refusal — local = every file
   under both scope roots byte-for-byte; sqlite = all-six-table row dumps ⇒ no
   active file, no version/history row, no audit/archive/status churn by
   construction (dep-validation §7 discipline) — PLUS named sub-assertions per
   the acceptance wording: archive fingerprint intact/unconsumed, target stays
   absent (no active file written), recorded digest still ABSENT after the
   refusal (the refusal never annotates or repairs the record into a digest-bearing shape — legacy shape preserved), proposal live-pending with no applied_at. The mechanism-level hoist "executed BEFORE any write and INSIDE the apply serialization boundary" is T044's task text and is not black-box-pinnable here (T040 decision-5 precedent); this module pins the observable atomicity only.

5. 「both backends identical behavior」 encoding: the tasks.md dual-backend rule
   IS the canonical house encoding — every behavior test rides conftest
   ``backend`` parametrization and "observable divergence = defect" (NFR-004);
   both legs execute IDENTICAL gate code forming the same observation
   vocabulary, so any local/sqlite semantic split flips exactly one leg red.
   Considered-and-declined: an env-swapped in-test cross-kind parity carrier
   à la T040 test 3's digest-axis equality — (a) parametrization is the pinned
   dual-backend mechanism repo-wide; (b) two-services-in-one-fn construction
   carries this repo's demonstrated fixture-fragility class (T034 §7 env-leak);
   (c) the dispatch's backend obligation for THIS task is per-id HEAD
   failure-mode capture across the local-evaporate/sqlite-raw-copy split, which
   the parametrized run + attribution table above delivers. Declared here so
   the choice is auditable rather than silent; cross-kind refusal equality
   post-T044/T045 additionally falls out STRUCTURALLY (D-05: both backends feed
   on one shared service-layer prepare step — "parity falls out structurally").

6. Division declarations (duplicate-drift prevention, BOTH directions):
   - vs T039 t4 (landed module test_restore_state_revalidation.py): that seed
     co-seeds digest-mismatch AND a non-list SCALAR to pin the FIRST-FAILURE
     winner (step 4 beats step 5) — precedence/ordering semantics. This module
     seeds SINGLE faults with NO recorded digest and asserts ZERO ordering
     semantics (§5 consumed by pointer; only steps 4/5 fragments quoted); the
     two modules never re-author each other's combination, and no co-seeded foil
     appears here (decision: single-fault isolation is what makes every demanded
     refusal attributable to step 5 alone). The non-list CLASS appears in both
     modules by design — different assertion targets (winner ordering vs
     standalone defect naming), not duplicate drift.
   - vs T040 (landed module test_restore_dangling_dependencies.py): that module owns the STRUCTURALLY VALID absent-id class (well-formed list of valid slugs, step-6 existence resolution, EACH-id naming). This module's forms are exactly the classes its surgery gate REFUSES to seed — tasks.md's T040 implement record characterizes that gate as "(non-list / non-str-entry / invalid-slug classes NEVER seeded here)" — the boundary is machine-checked in BOTH directions: T040's gate asserts the product parser RETURNS the ghost list; mine asserts the product parser RAISES with this form's branch anchor. No seed here can drift into ghost-id semantics (no form yields a parsed id at all), and no valid-slug-only list is seeded.
   - A6 warning surface on a SUCCESSFUL legacy restore stays T038 t5's pin; whether an A6 warning also rides an operation doomed to refuse at step 5 is NOT asserted here (carrier unpinned for refused ops — T040 decision-7 precedent). Propose-side behavior deliberately unseeded: SC-014 pins the apply-time seam — spec records it "is refused at apply time inside the serialization boundary" (spec.md SC-014; quickstart §5 walks apply-time refusals) and ``_propose_restore`` is a pure key lookup at HEAD.

7. Considered-and-recorded adjacent-field coercion note (NOT asserted here):
   local's restore region also repairs degraded ``description``/``tags`` at the
   same site (`description=str(fm.get("description") or "")`,
   `tags=list(raw_tags) if isinstance(raw_tags, list) else []` — HEAD local.py
   L651–L652). §5 operationalization assigns their removal from the prepare
   path to T044 ("a degraded value fails step 7 instead of being repaired");
   this module seeds only the ``depends_on`` structural classes and asserts
   nothing about adjacent fields.

Out-of-band premise (why fixtures touch stored records directly): archives only
snapshot validated bytes and structurally broken declarations cannot survive
legitimate ingest into an archive (structural validation gated create/update
since 002; frozen #11 reachability conclusion quoted above), so the seeded
shape is reachable ONLY via out-of-band corruption — boxer-findings F6's
「需带外篡改前提」. Direct record surgery is therefore the attack surface itself;
everything up to each seeded fault runs through product APIs (create →
delete-archive via propose+apply). The sqlite digest helpers mirror T043's
persisted additive-nullable column shape behind a PRAGMA guard ⇒ every seed
stays valid before AND after that migration lands (era-independent legacy
shape); assertions target product behavior, never the schema mechanism.

Dual-backend: every test rides ``tests/conftest.py::backend`` (local + sqlite);
observable divergence between the legs would itself be a defect (NFR-004). Zero
skip/skipif markers; no environment-conditional exits. C-0 citation rule NOT
engaged (no lifecycle-contracts §5 retention semantics discussed, no GC invoked
by this module). Standing rule 7 N/A: single-threaded deterministic
constructions only. A9 names verbatim per standing rule 2: ``DEPENDENCY_UNRESOLVED``
/ ``RESTORE_REJECTED`` / ``content_sha256`` asserted as exact strings — no
re-derivation, no renaming. T058 removal-probe row (e) designates this module's three variants as mutation targets for "remove FR-013 restore dependency validation incl. parse-fail branch ⇒ BOTH SC-014 variant tests red" — base variant rides with T040's landed module.
"""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pytest

from mcp_skills.service import ServiceError
from mcp_skills.store.skill import parse_depends_on_value, split_markdown
from tests.helpers import build_skill_content, valid_skill_body


# --- contract vocabulary pins (A9 / standing rule 2: verbatim, no re-derivation)

DEPENDENCY_UNRESOLVED = "DEPENDENCY_UNRESOLVED"   # error catalog §1.1 binding name —
                                                  # §1.2 placement bullet scopes ALL
                                                  # restore dependency refusals here
RESTORE_REJECTED = "RESTORE_REJECTED"             # the never-merged sibling family;
                                                  # a MISSING-digest refusal surfacing
                                                  # under this code would violate §5
                                                  # step 4 and is caught by the
                                                  # verbatim-code gate below
DIGEST_FIELD = "content_sha256"                   # data-model §5 field name

# Leg N's anti-misreading tripwire (decision 3): pure existence-refusal phrases.
# A step-5 parse refusal yields ZERO ids to resolve, so it cannot legitimately
# speak of store existence; any such phrasing is the id-only misreading the
# acceptance line forbids ("names the structural defect (not an id)"). Deliberately
# narrow — over-pinning unpinned carrier prose is rejected (decision 3 residual risk).
FORBIDDEN_EXISTENCE_TOKENS = ("does not exist", "not found")

# Shared generic structural-family tokens accepted across all three forms: §5's
# operationalization names the failure family itself, so a faithful implementation
# wording "...fails strict structural parse..." / "...could not be parsed..." passes.
SHARED_DEFECT_TOKENS = frozenset({"structural", "parse"})


@dataclass(frozen=True)
class DefectForm:
    """One ``parse_depends_on_value`` raise branch — exactly the task text's
    enumeration ("non-list value, non-str entry, or invalid-slug entry").
    HEAD re-anchor coordinates per form live in the module docstring."""

    key: str                     # attribution-table token ("non-list" / ...)
    raw_line: str                # exact frontmatter line seeded into archive
    expected_parsed: object      # value YAML must yield — class-certainty gate
    parser_anchor: str           # HEAD raise-message fragment proving the branch
    vocabulary: frozenset        # leg-P accepted defect-naming tokens (lowercase)


# The three seeded forms, one per HEAD raise branch (decision 1). Value choices
# keep every fault free of unambiguous id-shaped tokens except form C's entry,
# which IS the seeded defect (see decision 1 for the "(not an id)" rationale).
FORM_NON_LIST = DefectForm(
    key="non-list value",
    raw_line="depends_on: 42",
    expected_parsed=42,
    parser_anchor="must be a list of skill ids",
    vocabulary=frozenset({"must be a list", "not a list", "list of skill ids"})
    | SHARED_DEFECT_TOKENS,
)
FORM_NON_STR_ENTRY = DefectForm(
    key="non-str entry",
    raw_line="depends_on: [7]",
    expected_parsed=[7],
    parser_anchor="entries must be strings",
    vocabulary=frozenset({"entries must be strings", "must be strings",
                          "not a string", "non-string"}) | SHARED_DEFECT_TOKENS,
)
FORM_INVALID_SLUG = DefectForm(
    key="invalid-slug entry",
    raw_line="depends_on: [BAD_SLUG_X]",
    expected_parsed=["BAD_SLUG_X"],
    parser_anchor="is not a valid skill id",
    vocabulary=frozenset({"valid skill id", "not a valid", "invalid slug",
                          "slug"}) | SHARED_DEFECT_TOKENS,
)


# --- seeding helpers (house pattern — T038/T039/T040 sibling modules: everything
#     up to the seeded fault runs through the service API; surgery only on records.
#     Reimplemented module-local per the self-contained-fixtures boundary.)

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
    is ABSENT afterwards — restore's precondition and FR-013's newly-declared
    premise (§1-C5: "restore requires target absent ⇒ no stored base exists")."""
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
    decision 6 — SC-014 pins the APPLY-time seam)."""
    p = service.propose(action="restore", scope=scope, skill_id=slug,
                        reason=f"restore {slug}")
    assert p["ok"], p
    return p["proposal_id"]


# --- out-of-band archive surgery (the F6 attack surface; decision-1 gates) ------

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


def _insert_broken_depends_on(text: str, form: DefectForm) -> str:
    """THE seeded fault (decision 1): insert ONE raw frontmatter line whose value
    is STRUCTURALLY BROKEN per exactly one ``parse_depends_on_value`` raise branch.

    This gate is the INVERSE of T040's parse-validity gate — machine-proofed in
    both directions so the module boundary can never drift silently: here the
    product parser MUST RAISE with this form's anchor, which proves the seed
    belongs to T041's structural-defect class and NEVER to T040's absent-id
    class nor an incidental whole-frontmatter degradation.

    Gates asserted on every seed:
      (a) no pre-existing ``depends_on`` key — the inserted line is the sole
          fault injection;
      (b) after surgery the product parser yields EXACTLY ``form.expected_parsed``
          for the field value (value equality AND type identity) — YAML class
          certainty (an int stays an int, a flow-list keeps its element types);
          a degraded/absent frontmatter fails here loudly instead of morphing
          the fault (§4 silent-degradation trap: ``split_markdown`` returns
          ``fm={}`` on corrupt YAML — that shape would erase depends_on and is
          NOT this module's class);
      (c) ``parse_depends_on_value`` RAISES ValueError carrying this form's HEAD
          parser-anchor fragment — branch classification machine-checked;
      (d) every other frontmatter key equal pre/post — identity/description/tags
          untouched so §5 step 3 cannot be this seed's failure source;
      (e) body bytes identical and the defect token absent from the original
          content (collision hygiene)."""
    fm, body = _tamper_frontmatter_lines(text)
    before_fm = split_markdown(text).frontmatter
    assert "depends_on" not in before_fm, (
        "surgery gate: canonical create/archive content must carry no depends_on "
        f"key — the inserted line is the sole fault injection; got {before_fm!r}")

    out = _join_parts(fm[:-1] + [form.raw_line, fm[-1]], body)
    assert out != text, "surgery did not change the archive content"

    parsed = split_markdown(out)
    after_fm = parsed.frontmatter
    assert isinstance(after_fm, dict) and "depends_on" in after_fm, (
        f"surgery gate: frontmatter must survive parsing with the depends_on key "
        f"present — degradation to fm={{}} is §4's silent-degradation class, not "
        f"this module's structural-defect class; got {after_fm!r}")
    value = after_fm["depends_on"]
    assert value == form.expected_parsed and type(value) is type(form.expected_parsed), (
        f"surgery gate: seeded depends_on must parse to exactly "
        f"{form.expected_parsed!r} (type {type(form.expected_parsed).__name__}), "
        f"got {value!r}")

    with pytest.raises(ValueError) as excinfo:
        parse_depends_on_value(value)
    assert form.parser_anchor in str(excinfo.value), (
        f"surgery gate: the raise must come from this form's parser branch "
        f"({form.key!r}); anchor {form.parser_anchor!r} missing from "
        f"{str(excinfo.value)!r}")

    before = split_markdown(text).frontmatter
    after = {k: v for k, v in after_fm.items() if k != "depends_on"}
    assert before == after, (
        "dep surgery must not touch any other frontmatter key — identity stays "
        "intact so §5 step 3 cannot be this seed's failure source")
    assert parsed.body == split_markdown(text).body, (
        "surgery must leave the body bytes untouched")
    if form is FORM_INVALID_SLUG:
        assert "BAD_SLUG_X" not in text, (
            "collision hygiene: the defect token must appear nowhere else in the "
            "original archive content")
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


def _clear_recorded_digest(service, kind: str, scope: str, key: str) -> None:
    """Force the LEGACY shape — no recorded digest present under EITHER schema
    era (sibling-module precedent, reimplemented module-local): pre-T043 this is
    native; post-T043 a real legacy row carries NULL / lacks the key entirely.
    Keeps every seed's task-pinned "WITH NO recorded digest" contract valid when
    T043's migration lands and new archives self-record."""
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
    """Acceptance-critical sweep ("zero writes incl. archive preserved"): a
    refused apply writes NOTHING anywhere — dep-validation §7 zero-write discipline (「no partial skill creation, no dropped stale entries, no archive removal, no status churn, no history row」) + T041 验收 wording."""
    after = _store_snapshot(service, kind)
    problems = _snapshot_diff_summary(before, after)
    assert not problems, (
        f"{event}: a refused restore must write NOTHING to the store "
        "(dep-validation §7 zero-write discipline; T041 验收: zero writes incl. "
        f"archive preserved), but the following surfaces moved ({len(problems)}): "
        + "; ".join(problems[:24]))


def _archive_fingerprint(service, kind: str, scope: str, key: str) -> dict:
    """Named 'archive kept intact' evidence (T041 验收 wording), separate from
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


# --- refusal capture + gates (T038/T039/T040 gate-helper pattern; the naming
#     criterion lives in _assert_defect_naming per decision 3) -------------------

def _capture_apply_checked(service, pid: str):
    """(kind, payload) for one apply: ('refused', ServiceError) or
    ('proceeded', result-dict). Captures WITHOUT failing — the shared primitive
    behind every gate below; centralizing it guarantees both legs and all three
    forms form observations identically."""
    try:
        return ("proceeded", service.apply(pid, session="t041"))
    except ServiceError as e:
        return ("refused", e)


def _assert_dep_refusal(captured, *, event: str, extra_context: tuple[str, ...] = ()):
    """The module's refusal gate. apply must have raised ``ServiceError`` with the verbatim code ``DEPENDENCY_UNRESOLVED``; a silent success fails the test immediately with the observed result in its message — this is exactly how T058 removal-probe row (e) ("remove FR-013 restore dependency validation incl. parse-fail branch ⇒ BOTH SC-014 variant tests red") bites: removal lands every leg in this branch, and at HEAD the un-hardened path lands here too (local proceeds with declarations evaporated / sqlite raw-copies)."""
    kind, payload = captured
    ctx = ("\n  " + "\n  ".join(extra_context)) if extra_context else ""
    if kind != "refused":
        result = payload
        pytest.fail(
            f"{event}: apply MUST fail closed with {DEPENDENCY_UNRESOLVED} naming "
            f"the structural defect and write nothing (DR-R3F01 verbatim clause, "
            f"quoted unaltered in this module's docstring; T041 验收: refusal names "
            f"the structural defect), but it SUCCEEDED with result={result!r}{ctx}")
    e: ServiceError = payload
    assert e.code == DEPENDENCY_UNRESOLVED, (
        f"{event}: expected verbatim code {DEPENDENCY_UNRESOLVED!r} — catalog "
        f"§1.2 placement bullet scopes ALL restore dependency refusals to this "
        f"single shared identifier, and it is Kept separate from "
        f"{RESTORE_REJECTED!r} 「so clients can discriminate fault families "
        f"without parsing messages」 — a {RESTORE_REJECTED!r} here would mean the "
        f"missing digest itself refused (§5 step 4: missing ⇒ A6 proceed-with-"
        f"warning — never a refusal source) or an identity/validator family "
        f"misfire; got {e.code!r}: {e.message}{ctx}")
    return e


def _assert_defect_naming(e: ServiceError, form: DefectForm, *, event: str):
    """Decision-3's criterion in both legs (carrier unpinned by any frozen
    artifact — design + residual risk disclosed in the module docstring).

    leg P: the refusal names the STRUCTURAL DEFECT — ≥1 token of this form's
    tolerance vocabulary must appear in the message. An implementation refusing
    with a bare id-only framing carries no form vocabulary and fails here; the
    acceptance line is quoted in the failure text so the gate points at its own
    obligation.
    leg N: anti-misreading tripwire — no pure existence-refusal phrase may
    appear ("names the structural defect (not an id)"); a failed parse yields
    zero ids, so store-existence language can only be the step-6 misreading."""
    msg_lower = e.message.lower()
    hits = sorted(tok for tok in form.vocabulary if tok in msg_lower)
    assert hits, (
        f"{event}: leg P — the refusal must NAME THE STRUCTURAL DEFECT "
        f"({form.key!r}), not an id (T041 验收: 「refusal names the structural "
        f"defect (not an id)」; §5 operationalization: parse failure ⇒ refusal "
        f"naming the structural defect). Accepted vocabulary for this form: "
        f"{sorted(form.vocabulary)} — none appears in the message: {e.message!r} "
        f"(residual-risk direction recorded in docstring decision 3: faithful "
        f"wording outside every tolerance set would false-red)")
    forbidden = [tok for tok in FORBIDDEN_EXISTENCE_TOKENS if tok in msg_lower]
    assert not forbidden, (
        f"{event}: leg N — the refusal must name the structural defect, NOT an "
        f"id (T041 验收); a step-5 parse refusal yields zero ids to resolve, so "
        f"existence phrasing {forbidden} in the message is the forbidden id-only "
        f"(step-6) misreading: {e.message!r}")


# --- seed builder shared by all three tests --------------------------------------

def _seed_unparseable_archive(service, kind: str, scope: str, slug: str,
                              form: DefectForm):
    """Create → delete-archive (product APIs) → structurally-broken depends_on
    surgery (out-of-band premise; decision-1 gates enforce the raise branch) →
    digest cleared to the era-independent legacy shape. Returns
    (key, stored_content_after_surgery). The task-pinned seed shape is
    single-fault: WITH NO recorded digest, so any refusal necessarily belongs to
    the dependency family (decision 2's §5 walk)."""
    _seed(service, scope, slug)
    key = _archive_via_delete(service, scope, slug)
    assert service.backend.get_skill(scope, slug) is None, (
        f"precondition: {slug} must be absent after the delete-archive step — "
        "the §1-C5 premise of this whole family (restore requires target "
        "absent ⇒ no stored base exists)")

    stored = _apply_archive_surgery(
        service, kind, scope, key, lambda t: _insert_broken_depends_on(t, form))
    # Era-independent legacy shape under either schema era (decision 2 / §5 step
    # 4: missing digest "never a refusal source" — the seed must stay that shape
    # after T043's migration lands too).
    _clear_recorded_digest(service, kind, scope, key)
    assert _recorded_digest_now(service, kind, scope, key) is None, (
        "seed contract: WITH NO recorded digest — the legacy-style shape this "
        "task pins must hold at seed time under either schema era")
    return key, stored


# Shared failure context for every form's gate (byte-exact fragments; DR-R3F01
# itself is cited once canonically in the module docstring and pointed to from
# here per the acceptance line's "quoted unaltered wherever cited" discipline).
_REFUSAL_CTX = (
    "§5 Fault-precedence step 5: strict structural parse of the archived "
    "`depends_on` (failure ⇒ `DEPENDENCY_UNRESOLVED` naming the structural "
    "defect — DR-R3F01 verbatim clause unchanged)",
    "T041 验收: refusal names the structural defect (not an id); zero writes "
    "incl. archive preserved",
    "quickstart §5 walk: legacy-style archive whose `depends_on` field is "
    "structurally broken (e.g. non-list) **with no recorded digest** → still "
    "refused fail-closed per the R3-F01 verbatim clause "
    "(contracts/dependency-validation.md §5) — A6 warning path never exempts "
    "it; verify identical behavior from local and sqlite backends, archive "
    "intact in both cases.",
)


# --- 1. Form A: non-list value --------------------------------------------------

def test_non_list_depends_on_refused_naming_defect(backend):
    """T041 body clause in its first enumerated form — a legacy-style archive whose ``depends_on`` is STRUCTURALLY BROKEN as a NON-LIST VALUE (int scalar here; the L153–155 raise branch at HEAD), WITH NO recorded digest. The DR-R3F01 verbatim clause (module docstring) demands fail-closed refusal — "the identical-semantics rule of FR-001/FR-002 applies to restore ingestion as well" — while local's silent-drop catch (re-anchored L643–648) currently EVAPORATES the declaration and sqlite raw-copies it; this instance is the regression net over exactly that split. Naming criterion = decision 3 legs P+N; zero-write + archive-preservation = acceptance wording via the snapshot sweep + named sub-assertions."""
    config, service, kind = backend
    scope = "global"
    key, _stored = _seed_unparseable_archive(service, kind, scope, "e-skill",
                                             FORM_NON_LIST)

    pid = _propose_restore(service, scope, "e-skill")
    _assert_still_pending(service, pid)
    archive_before = _archive_fingerprint(service, kind, scope, key)
    before = _store_snapshot(service, kind)

    e = _assert_dep_refusal(
        _capture_apply_checked(service, pid),
        event="unparseable-archive restore (non-list form; §5 step 5 seam)",
        extra_context=_REFUSAL_CTX)
    _assert_defect_naming(e, FORM_NON_LIST,
                          event="non-list structural-defect refusal")

    # Acceptance: zero writes incl. archive preserved — generic sweep first…
    _assert_zero_write_store(before, service, kind,
                             event="refused unparseable-archive restore "
                                   "(non-list form)")
    # …then the named sub-assertions per the acceptance wording.
    assert _archive_fingerprint(service, kind, scope, key) == archive_before, (
        "the seeded archive must stay intact and unconsumed on refusal "
        "(dep-validation §7: no archive removal; T041 验收: zero writes incl. "
        "archive preserved)")
    assert _recorded_digest_now(service, kind, scope, key) is None, (
        "the refusal must not annotate the record into a digest-bearing shape — "
        "the legacy no-digest form survives byte-intact (§5 step 4: missing "
        "digest branches A6 proceed-with-warning and never refuses nor repairs)")
    assert service.backend.get_skill(scope, "e-skill") is None, (
        "a refused restore must not install the structurally-broken depends_on "
        "payload as an active skill (no active file written; DR-R3F01: fail "
        "closed rather than dropping or ignoring the declarations)")
    _assert_still_pending(service, pid)


# --- 2. Form B: non-str entry -----------------------------------------------------

def test_non_string_entry_refused_naming_defect(backend):
    """T041 body clause in its second enumerated form — STRUCTURALLY BROKEN as a
    NON-STR ENTRY (``depends_on: [7]``; list-shaped, so the fault sits strictly
    deeper in ``parse_depends_on_value`` than form A: the L159–161 raise branch at
    HEAD), WITH NO recorded digest, single-fault per decision 2. Same DR-R3F01
    fail-closed demand and same local-evaporate/sqlite-raw-copy HEAD split as
    form A; the entry-level anchor in leg P's vocabulary is what distinguishes a
    faithful naming of THIS branch from a list-shape misdescription."""
    config, service, kind = backend
    scope = "global"
    key, _stored = _seed_unparseable_archive(service, kind, scope, "e-skill",
                                             FORM_NON_STR_ENTRY)

    pid = _propose_restore(service, scope, "e-skill")
    _assert_still_pending(service, pid)
    archive_before = _archive_fingerprint(service, kind, scope, key)
    before = _store_snapshot(service, kind)

    e = _assert_dep_refusal(
        _capture_apply_checked(service, pid),
        event="unparseable-archive restore (non-str-entry form; §5 step 5 seam)",
        extra_context=_REFUSAL_CTX)
    _assert_defect_naming(e, FORM_NON_STR_ENTRY,
                          event="non-str-entry structural-defect refusal")

    _assert_zero_write_store(before, service, kind,
                             event="refused unparseable-archive restore "
                                   "(non-str-entry form)")
    assert _archive_fingerprint(service, kind, scope, key) == archive_before, (
        "the seeded archive must stay intact and unconsumed on refusal "
        "(dep-validation §7: no archive removal; T041 验收: zero writes incl. "
        "archive preserved)")
    assert _recorded_digest_now(service, kind, scope, key) is None, (
        "the refusal must not annotate the record into a digest-bearing shape — "
        "the legacy no-digest form survives byte-intact (§5 step 4: missing "
        "digest branches A6 proceed-with-warning and never refuses nor repairs)")
    assert service.backend.get_skill(scope, "e-skill") is None, (
        "a refused restore must not install the structurally-broken depends_on "
        "payload as an active skill (no active file written; DR-R3F01: fail "
        "closed rather than dropping or ignoring the declarations)")
    _assert_still_pending(service, pid)


# --- 3. Form C: invalid-slug entry ------------------------------------------------

def test_invalid_slug_entry_refused_naming_defect(backend):
    """T041 body clause in its third enumerated form — STRUCTURALLY BROKEN as an
    INVALID-SLUG ENTRY (``depends_on: [BAD_SLUG_X]``; strings throughout, SLUG_RE
    rejects the entry — the L162–164 raise branch at HEAD), WITH NO recorded
    digest. This is the form where "(not an id)" carries the most teeth: the
    seeded string LOOKS nameable as a token, so leg P must require its
    slug-validity-defect framing and leg N forbids existence phrasing over it —
    a step-6-style `does not exist` / `not found` reading of BAD_SLUG_X is exactly
    the misreading T041's acceptance line rules out (the entry never parses into
    an id, so there is nothing to resolve)."""
    config, service, kind = backend
    scope = "global"
    key, _stored = _seed_unparseable_archive(service, kind, scope, "e-skill",
                                             FORM_INVALID_SLUG)

    pid = _propose_restore(service, scope, "e-skill")
    _assert_still_pending(service, pid)
    archive_before = _archive_fingerprint(service, kind, scope, key)
    before = _store_snapshot(service, kind)

    e = _assert_dep_refusal(
        _capture_apply_checked(service, pid),
        event="unparseable-archive restore (invalid-slug form; §5 step 5 seam)",
        extra_context=_REFUSAL_CTX)
    _assert_defect_naming(e, FORM_INVALID_SLUG,
                          event="invalid-slug structural-defect refusal")

    _assert_zero_write_store(before, service, kind,
                             event="refused unparseable-archive restore "
                                   "(invalid-slug form)")
    assert _archive_fingerprint(service, kind, scope, key) == archive_before, (
        "the seeded archive must stay intact and unconsumed on refusal "
        "(dep-validation §7: no archive removal; T041 验收: zero writes incl. "
        "archive preserved)")
    assert _recorded_digest_now(service, kind, scope, key) is None, (
        "the refusal must not annotate the record into a digest-bearing shape — "
        "the legacy no-digest form survives byte-intact (§5 step 4: missing "
        "digest branches A6 proceed-with-warning and never refuses nor repairs)")
    assert service.backend.get_skill(scope, "e-skill") is None, (
        "a refused restore must not install the structurally-broken depends_on "
        "payload as an active skill (no active file written; DR-R3F01: fail "
        "closed rather than dropping or ignoring the declarations)")
    _assert_still_pending(service, pid)