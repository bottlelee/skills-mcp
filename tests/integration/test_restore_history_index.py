"""T042 — US5-s3 history/index honesty after a SUCCESSFUL restore (FR-014).

Authoritative task definition (tasks.md T042, consumed verbatim):
「验收: post-restore index-vs-files consistency asserted on both backends through the public read surfaces.」
Task-text fragments governing this module's three gates:
「BOTH backends carry a history/versions row for the restored minted version」
「the rollback/version index agrees with the versions files actually present (no `VERSION_NOT_FOUND` vs existing-file contradiction)」
「local's today-missing append (gap at local.py L484–491; parity target sqlite.py L457–462) is asserted.」

Governing frozen text (every quoted fragment below is a byte-exact substring of
its cited artifact and sits on one physical line each — script-diff verified,
checker at /tmp/opencode/t042-fidelity/check_quotes.py, throwaway):

* spec FR-014: 「After a successful restore, both backends MUST have a history record for the restored version such that the rollback/version index agrees with the version files actually present (local backend aligned to existing sqlite behavior).」
* spec US5-s3: 「**Given** a successful restore, **When** inspected afterward on both backends, **Then** a history row exists for the restored version and the rollback index agrees with the versions files actually present (no `VERSION_NOT_FOUND` vs existing-file contradiction).」
* spec US5 story context (the F6 root cause this feature closes): 「records no history row for the restored version (the sqlite backend does) — leaving the rollback index contradicting the files on disk」
* data-model.md §5 Restore-lifecycle-honesty paragraph: 「after success both backends carry a history/versions row for the restored minted version and the rollback/version index agrees with files present」 and 「local gains the missing history append today absent at local.py L484–491 (parity with sqlite.py L457–462)」
* plan.md coverage-map FR-014 row: 「D-05 prepared-write path adds local `append_history` for restored version (parity with sqlite.py L457–462; missing today at local.py L484–491); rollback/version index consistency asserted」 — verification surface cell: 「US5-s3 both-backends history/index agreement test」
* tasks.md Coverage Ledger FR-014 row pairs this seed task with its implementation task (「T042, T045」) and names the closure target: 「local parity gap L484–491 closed」
* quickstart.md §2 F6 row, legitimate leg: 「legitimate restore: history row present, index agrees with files, both backends」 — the success shape constructed here (well-formed archive, no seeded fault, target absent).
* contracts/dependency-validation.md §7 zero-write discipline (the REFUSAL-side boundary this module complements, quoted so the split stays machine-checkable): 「no partial skill creation, no dropped stale entries, no archive removal, no status churn, no history row.」
* tasks.md T038 implement record, division declaration: 「version/history honesty is T042's (success legs assert no history rows by design)」 — T038 deferred exactly this assertion surface to the present module and its own success legs deliberately avoid it; nothing here re-asserts T038 t4/t5 surfaces.
* tasks.md T040 implement record, division declaration: 「T042 keeps post-success history/index honesty」 — consistent with that module's all-refusal design.
* error catalog preamble (A9 binding-name list): `VERSION_NOT_FOUND` is an established catalog code — asserted as this exact string, never re-derived; the two shipped raise sites are `_propose_rollback`'s history-membership and version-content lookups in service.py, plus the ``skills://skill/{scope}/{name}/version/{version}`` resource renderer.

HEAD RE-ANCHOR (dispatch-required; both task-text anchors are triage-era and
were re-verified against HEAD d190a55 line bytes before authoring — T041's
re-anchor precedent, text L469 → actual L643 for the silent-drop catch):

* Task text 「gap at local.py L484–491」 is triage-era; at HEAD those lines sit
  inside ``create_proposal`` and are unrelated to restore. The ACTUAL missing
  append at HEAD is in ``local.py::restore_skill`` (def L606): the write region
  L656–663 writes ``skill.md`` + ``versions/v{new_version}.md`` (L659), replays
  the ARCHIVED history rows via ``append_history`` (L660–661) and the archived
  runs (L662–663) — but never calls ``append_history`` for the freshly minted
  ``new_version`` itself. That absence is the FR-014 gap this module asserts.
* Task text 「parity target sqlite.py L457–462」 likewise drifted (HEAD those
  lines sit inside ``archive_skill``). The ACTUAL parity block at HEAD is
  ``sqlite.py::restore_skill`` L491–496: the minted-version
  ``INSERT INTO versions(...)`` carrying new_version with action/reason literals
  「"restore", "restore from archive"」 and ``content_sha256=_sha(content)``.
* The T041-record silent-drop catch remains at local.py L643–648 (no further
  drift since that record) — recorded here so the two re-anchor audits stay
  comparable; it is context only, not this module's assertion surface.

PUBLIC READ SURFACES (acceptance wording: 「through the public read surfaces」):
the statutory criteria ride exactly what the shipped MCP resources call —
``service._history(scope, name)`` backs ``skills://skill/{scope}/{name}/history``
(the version-listing resource) and ``service._version(scope, name, N)`` backs
``skills://skill/{scope}/{name}/version/{N}`` (its None renders the shipped
``VERSION_NOT_FOUND: ...`` text in server.py). The ``StoreBackend.get_history /
get_version`` base-interface reads appear only as labelled cross-checks on the
same ledgers; no raw backend peek (no ``_conn()`` row dumps, no direct file
reads) is a statutory criterion anywhere in this module — internal observations
appear exclusively inside failure-message context, listed separately per
dispatch. The t3 leg additionally rides the SHIPPED CONSUMER of these surfaces:
``service.propose(action="rollback", target_version=minted)``, whose two
lookups (history membership → version content) are precisely where the named
contradiction class can escape as ``VERSION_NOT_FOUND`` against a version whose
content exists — no internal is re-implemented by the test.

CRITERION DESIGN DISCLOSURES:

1. One-directional implication, per the frozen text's own parenthetical: the
   banned class: 「no `VERSION_NOT_FOUND` vs existing-file contradiction」
   (= content present via the version surface while the index lacks the row).
   lacks the row. The REVERSE direction (ledger row without stored version
   content) is deliberately NOT gated: on local, history.jsonl is a permanent
   append-only ledger while version FILES are FIFO-pruned independently
   (``put_skill`` prunes files only), so row-without-file exists in ordinary
   create/update flows as shipped design; and restore replays archived history
   rows whose old-version files were consumed at archive time. A bidirectional
   equivalence pin would red a fully conforming T045 implementation — over-pinning
   beyond every frozen artifact (rule 8/10). The resulting cross-backend read
   asymmetry (sqlite materializes replayed archived version content, local does
   not) is recorded as an edge note in the implement record, pinned by nothing.
2. Scan bound: versions are scanned over ``1..minted`` — after a fresh restore
   no version above the minted one can exist yet, and the seed's own history
   lives below it; the bound is derived from ``result["version"]``, never a
   hardcoded constant (the mint ARITHMETIC itself is unpinned by FR-014; only
   the row-for-the-MINTED-version obligation is frozen).
3. Field honesty, carrier-conservative: no frozen artifact pins the action /
   reason / ts WORDING of a restore history row on either backend (contrast the
   A9-bound error-code names), so this module does NOT pin those strings — that
   would freeze T045's implementation mechanism (T038's carrier-decision
   precedent). What IS pinned: (a) version identity — exactly one row whose
   ``version`` equals the minted number, per data-model §5 「for the restored minted version」;
   (b) conditional digest self-consistency — IF a history row carries
   a non-empty ``content_sha256``, it MUST equal sha256 of that version's stored
   content read through the public surface. An index whose recorded verdict
   (digest) drifts from the evidence (stored bytes) is exactly the honesty break
   this feature exists to eliminate; a row omitting the field stays conformant
   (the local ledger is schema-free), so the pin binds presence, not shape.

RED-first attribution (observed at HEAD d190a55 via throwaway probe
/tmp/opencode/t042-analysis/probe_head.py — every seeded red asserts only
behavior whose landing point is named in tasks.md T045's OWN text: 「gains the missing `append_history` call for the restored minted version」 + 验收
「history/index consistency GREEN via T042」; NOT T043's digest field and NOT
T044's prepare hoist — chain order acknowledged, but the asserted unimplemented
behavior lands at T045 per its text, its 验收, and the Coverage Ledger pairing):

| test id | observed today (HEAD) | unimplemented behavior it asserts (lands at) |
|---|---|---|
| ``test_restored_minted_version_carries_honest_history_row[local-backend]`` | restore succeeds and mints v2, but the public history listing carries ONLY the replayed archived row (versions {1}); the minted version has no row — the missing local append | T045: local ``restore_skill`` gains ``append_history`` for the restored MINTED version ⇒ FR-014 core gate green on local |
| ``test_rollback_index_agrees_with_present_versions_no_contradiction[local-backend]`` | v2 content IS present via the version surface (versions/v{N}.md written at HEAD L659) while the index lacks its row — scan finds contradiction {2} — content-present-but-unindexed = the US5-s3 named ``VERSION_NOT_FOUND``-vs-existing-file class realized read-surface-side | T045: with the minted row appended, every content-present version is indexed ⇒ named-direction consistency green on local |
| ``test_no_VERSION_NOT_FOUND_vs_existing_file_contradiction_after_restore[local-backend]`` | shipped consumer reproduces the class verbatim: propose(rollback, target_version=2) raises ``VERSION_NOT_FOUND`` with probe-captured HEAD message "version 2 pruned for e-skill" while the v2 file exists | T045: index membership restored ⇒ the rollback proposal against present content proceeds instead of claiming a vanished version |
| same three ids ``[sqlite-backend]`` | ALL GREEN-first by construction — sqlite already inserts the minted versions row at HEAD L491–496 (probe-captured rows {1,2}, action 「restore」); these are parity regression nets, NOT seeded reds; T043–T045 must keep them green (NFR-004) | — |

Construction: NO record surgery anywhere in this module. The success scenario is
the plain product-API path only — create v1 via propose+apply → delete-archive
via propose+apply → target-absent precondition gate → propose(restore)+apply —
because the legitimate leg needs no out-of-band fault (contrast T038–T041, whose
seeds ARE the attack surface). The anti-vacuity gates below protect scenario
integrity: minted ≥ 2 is asserted as a CONSTRUCTION precondition (the seed's
archived version was observed at v1 and HEAD mints beyond it on both backends) —
if a future change ever made restore re-install the archived version number, the
replayed history row could mask a missing append; every identity gate still keys
off ``result["version"]`` dynamically rather than pinning the arithmetic.

Division / complementary boundary (duplicate-drift prevention, stated per
dispatch): T038–T041's landed modules pin the REFUSAL side — 「no history row」
and zero writes when a restore is refused (dependency-validation §7 quoted
above); THIS module pins the SUCCESS side — history/index honesty once a restore
legitimately lands. The two surfaces share no assertion: no refusal, no digest
mismatch, no identity tamper, no precedence foil appears here; T038 t4/t5's
proceed + key-derived-target and A6-warning assertions are NOT re-authored (this
module's precondition gates assert only that a successful restore landed at all).
T039 owns co-seeded precedence enumeration; T040 ghost-id refusals; T041
structural-defect naming — none is touched here.

Dual-backend encoding: every test rides ``tests/conftest.py::backend`` (local +
sqlite) per the tasks.md dual-backend rule and NFR-004 (observable divergence =
defect). Zero skip/skipif markers; no environment-conditional exits; single-
threaded deterministic constructions only (standing rule 7 N/A — no contention
harness exists to prove). C-0 citation rule NOT engaged: this module discusses
no lifecycle-contracts §5 retention semantics and invokes no GC path. No legacy
test is modified ⇒ the §SC-002 Legacy-Test Register stays at exactly one entry.

Mutation/satisfiability rehearsal declaration (dispatch option exercised, house
precedent T033/T037 — sandbox never committed, non-authoritative): Experiment A
(teeth) = /tmp/opencode/t042-sandbox with the sqlite minted-row INSERT removed ⇒
all three [sqlite-backend] legs must turn RED (the assertion set detects index
drift even on today's parity backend); Experiment B (satisfiability) = sandbox
local ``restore_skill`` given a faithful minimal ``append_history`` for the
minted version (mini-T045 shape mirroring the parity block) ⇒ all six instances
GREEN. Both results recorded in the implement record; real src/ untouched
throughout both experiments.
"""
from __future__ import annotations

import hashlib

import pytest

from mcp_skills.service import ServiceError
from tests.helpers import build_skill_content, valid_skill_body


# --- contract vocabulary pins (A9 / standing rule 2: verbatim, no re-derivation)

VERSION_NOT_FOUND = "VERSION_NOT_FOUND"        # error catalog preamble binding name
DIGEST_FIELD_LABEL = "content_sha256"          # data-model §5 field name
SCOPE = "global"                               # house scope for US5 integration seeds
SLUG = "e-skill"


# --- construction helpers (house pattern re-derived module-local per the
#     self-contained-fixtures boundary; conftest.py untouched) -----------------

def _seed(service, scope: str, slug: str) -> None:
    """Create + apply a skill through product APIs so an archive/delete flow has
    a live source (T038 ``_seed`` shape)."""
    content = build_skill_content(slug, f"description of {slug}", [],
                                  valid_skill_body(), scope=scope)
    p = service.propose(action="create", scope=scope, skill_id=slug,
                        content=content, reason=f"seed {slug}")
    assert p["ok"], p
    res = service.apply(p["proposal_id"], session="t042-seed")
    assert res["ok"] and res.get("version") == 1, (
        f"seed construction precondition: create must land at v1, got {res!r}")


def _archive_via_delete(service, scope: str, slug: str) -> str:
    """Delete ``slug`` through the ordinary propose+apply flow so a real archive
    entry exists; returns its storage key (T038 shape)."""
    d = service.propose(action="delete", scope=scope, skill_id=slug,
                        reason=f"archive {slug}")
    assert d["ok"], d
    res = service.apply(d["proposal_id"], session="t042-seed")
    assert res["ok"], res
    keys = [a["key"] for a in service.backend.list_archives(scope)
            if a["slug"] == slug]
    assert len(keys) == 1, f"expected exactly one archive for {slug!r}: {keys}"
    return keys[0]


def _surface_state(service, scope: str, slug: str, minted: int) -> dict:
    """Public-surface observation dump used ONLY inside failure messages
    (attribution context — never a statutory criterion): the version-listing
    rows and per-N content presence over the scan bound."""
    rows = service._history(scope, slug) or []
    return {
        "history_row_versions": sorted(int(h["version"]) for h in rows),
        "content_present_by_version": {
            n: service._version(scope, slug, n) is not None
            for n in range(1, int(minted) + 1)
        },
    }


def _successful_legitimate_restore(service, scope: str, slug: str):
    """Run the quickstart §2 legitimate-leg construction end to end and return
    ``(result, minted)``. Pure product APIs; every gate here is a scenario
    precondition (the restore genuinely landed), not an FR-014 assertion."""
    _seed(service, scope, slug)
    key = _archive_via_delete(service, scope, slug)
    assert service.backend.get_skill(scope, slug) is None, (
        "construction precondition: the delete-archive leg must leave the "
        f"restore target absent (legitimate-restore shape), yet {slug!r} exists")

    p = service.propose(action="restore", scope=scope, skill_id=slug,
                        reason=f"restore {slug}")
    assert p["ok"], p
    result = service.apply(p["proposal_id"], session="t042-seed")

    assert isinstance(result, dict) and result.get("ok") is True, (
        f"the legitimate restore must succeed cleanly before any honesty "
        f"criterion applies (quickstart §2 F6 row shape): {result!r}")
    assert service.backend.get_skill(scope, slug) is not None, (
        "the successful restore did not install the archived skill")

    minted = int(result["version"])
    # Anti-vacuity construction precondition (NOT an FR-014 arithmetic pin —
    # see module docstring disclosure 2): HEAD mints v1→v2 on both backends;
    # were restore ever to re-install the archived version number, the replayed
    # history row could mask a missing append and green this whole module.
    assert minted >= 2, (
        f"construction precondition: restoring an archive seeded at v1 must "
        f"mint beyond it on HEAD (observed capture: both backends mint 2), got "
        f"{minted!r} — scenario vacuity guard, not a product-arithmetic pin")
    return result, minted


# --- 1. FR-014 core: the MINTED version carries an honest history row ---------

def test_restored_minted_version_carries_honest_history_row(backend):
    """spec FR-014 / data-model §5: 「after success both backends carry a history/versions row for the restored minted version」 — the public version-listing surface (``service._history``, backing ``skills://skill/{scope}/{name}/history``) must show exactly one row whose ``version`` equals the minted number, and any recorded content digest on that row must be honest about the stored bytes (criterion-disclosure 3: identity + conditional self-consistency; action/reason/ts wording deliberately unpinned — no frozen artifact fixes them for restore rows). RED today on [local-backend] via the missing append (lands at T045); [sqlite-backend] GREEN-first parity net."""
    config, service, kind = backend

    result, minted = _successful_legitimate_restore(service, SCOPE, SLUG)

    # Gate 1 — statutory criterion through the public listing surface.
    rows = service._history(SCOPE, SLUG)
    assert rows is not None, (
        "the version-listing surface must answer for an installed skill")
    indexed = {int(h["version"]) for h in rows}
    minted_rows = [h for h in rows if int(h["version"]) == minted]
    state = _surface_state(service, SCOPE, SLUG, minted)
    assert len(minted_rows) == 1 and minted in indexed, (
        "FR-014 violation — a successful restore left NO history row for the "
        f"MINTED version: expected exactly one row with version=="
        f"{minted}, got rows={state['history_row_versions']}; surface state="
        f"{state}. Attribution: this is local's today-missing append at HEAD "
        "(restore_skill replays archived history but never appends the freshly "
        "minted version — re-anchored coordinates in the module docstring); "
        "the unimplemented behavior lands at T045 per tasks.md ('gains the "
        "missing `append_history` call for the restored minted version'). "
        f"Full result: {result!r}")

    # Gate 2 — labelled cross-check on the SAME ledger through the shipped
    # base-interface read (house-normal surface; not an internal peek): the
    # resource-facing listing and backend.get_history must never disagree.
    raw_versions = {int(h["version"]) for h in service.backend.get_history(SCOPE, SLUG)}
    assert raw_versions == indexed, (
        f"public listing vs base-interface ledger divergence — a surface "
        f"drift this module treats as one honesty plane: listing={sorted(indexed)}, "
        f"backend.get_history={sorted(raw_versions)}")

    # Gate 3 — field honesty on the minted row: IF a digest is recorded, it must
    # match sha256 of that version's actually stored content (public surface),
    # never drift from the evidence the row claims to describe. Absence stays
    # conformant by design (schema-free local ledger; disclosure 3).
    row = minted_rows[0]
    digest = row.get("content_sha256")
    if isinstance(digest, str) and digest:
        content = service._version(SCOPE, SLUG, minted)
        assert content is not None, (
            "precondition of the digest-honesty check: the minted version's "
            "content must exist through the public surface")
        actual = hashlib.sha256(content.encode("utf-8")).hexdigest()
        assert digest == actual, (
            f"dishonest history row — recorded {DIGEST_FIELD_LABEL}={digest} "
            f"does not match sha256 of the stored v{minted} content ({actual}); "
            "an index verdict that drifts from its evidence is the exact "
            "honesty break FR-014 eliminates")


# --- 2. US5-s3 consistency: index agrees with versions actually present -------

def test_rollback_index_agrees_with_present_versions_no_contradiction(backend):
    """spec US5-s3 named-direction scan: for every N in the scan bound, content
    present through ``service._version`` (the version-file/row truth of each
    backend's substrate) ⇒ N must appear in the public history index — banning a
    「no `VERSION_NOT_FOUND` vs existing-file contradiction」 read purely across the
    public surfaces. Reverse direction deliberately ungated (disclosure 1). RED
    today on [local-backend] at exactly the minted version; [sqlite-backend]
    GREEN-first."""
    config, service, kind = backend

    _result, minted = _successful_legitimate_restore(service, SCOPE, SLUG)

    # Gate 1 — anti-vacuity: the "versions files actually present" side of
    # FR-014 must hold for the minted version, else the agreement claim is moot.
    assert service._version(SCOPE, SLUG, minted) is not None, (
        f"precondition collapse — after a SUCCESSFUL restore the minted "
        f"v{minted} content vanished from the public version surface; without "
        "a present version there is nothing for the index to agree with")

    # Gate 2 — the named-direction contradiction scan over 1..minted.
    rows = service._history(SCOPE, SLUG) or []
    indexed = {int(h["version"]) for h in rows}
    contradictions = [
        n for n in range(1, minted + 1)
        if service._version(SCOPE, SLUG, n) is not None and n not in indexed
    ]
    assert not contradictions, (
        "US5-s3 contradiction class detected read-surface-side — versions whose "
        f"content EXISTS are absent from the rollback/version index: {contradictions} "
        f"(indexed={sorted(indexed)}); full state="
        f"{_surface_state(service, SCOPE, SLUG, minted)}. spec US5-s3 bans a "
        "`VERSION_NOT_FOUND` vs existing-file contradiction; tasks.md 验收: "
        "'post-restore index-vs-files consistency asserted on both backends "
        "through the public read surfaces.' Attribution: local's missing minted-row "
        "append lands at T045 (Coverage Ledger FR-014 pairing 「T042, T045」)")


# --- 3. shipped-consumer teeth: rollback propose never claims a vanished version

def test_no_VERSION_NOT_FOUND_vs_existing_file_contradiction_after_restore(backend):
    """End-to-end ride on the SHIPPED consumer of both surfaces: after a clean
    successful restore, ``propose(action="rollback", target_version=minted)``
    must proceed — its history-membership then version-content lookups are the
    exact code paths that raise `VERSION_NOT_FOUND`, so a refusal here against
    present content IS the US5-s3 contradiction class escaping into product
    behavior. HEAD probe capture on [local-backend]: raises ``VERSION_NOT_FOUND``
    with message "version 2 pruned for e-skill" while versions/v2.md exists. Full-success shape
    is proven satisfiable TODAY by the sqlite leg; other error codes fail the
    gate with their own code+message surfaced verbatim for attribution."""
    config, service, kind = backend

    _result, minted = _successful_legitimate_restore(service, SCOPE, SLUG)

    try:
        rb = service.propose(action="rollback", scope=SCOPE, skill_id=SLUG,
                             target_version=minted, reason="t042 consistency probe")
    except ServiceError as e:
        state = _surface_state(service, SCOPE, SLUG, minted)
        if e.code == VERSION_NOT_FOUND:
            content_present = service._version(SCOPE, SLUG, minted) is not None
            pytest.fail(
                "US5-s3 contradiction escaped into the shipped consumer — "
                f"propose(rollback, target_version={minted}) raised {e.code}: "
                f"{e.message!r} while v{minted} content present through the "
                f"public surface: {content_present}; index rows="
                f"{state['history_row_versions']}. spec US5-s3: 「no `VERSION_NOT_FOUND` vs existing-file contradiction」"
                ". Attribution: local's missing "
                "minted-row append (module docstring re-anchor block) lands at T045")
        pytest.fail(
            f"the clean rollback proposal against the restored minted version hit "
            f"an unexpected refusal family — {e.code}: {e.message}; surface state="
            f"{state} (a well-formed just-restored skill admits no legitimate "
            "refusal here; sqlite leg passes today proving satisfiability)")

    assert isinstance(rb, dict) and rb.get("ok") is True, (
        f"the rollback proposal against present content must store cleanly once "
        f"the index is honest, got {rb!r}")
