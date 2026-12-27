"""T047 — US6 raw-frontmatter scanning seeds (FR-018 / US6-s3).

Authoritative task text (tasks.md T047): "frontmatter block that fails YAML parsing but whose RAW BLOCK TEXT contains a secret pattern ⇒ warning emitted from the raw text; existing required-frontmatter validation behavior UNCHANGED and order-independent — a proposal failing name-required validation stays rejected regardless of scan outcome (Edge \"Unparseable frontmatter + secrets\" L155: scanning neither weakens nor replaces it)." T047 acceptance, verbatim: "warning fires on raw-block-only secrets; rejection-order guarantees hold in both orders (validator-fail+secret vs secret+valid-required-fields)."

Binding contract fragments — contracts/dependency-validation.md §8 Raw-frontmatter bullet (verbatim): "when a frontmatter block fails YAML parsing, the **raw block text** is included in the scan surface (current `_scan_text` reconstructs from the parsed dict only — skill.py L199–212 — which loses unparseable blocks); wiring point = propose-time scan call sites where raw content is in hand. Existing required-frontmatter validation behavior remains unchanged and order-independent: a proposal failing name-required validation stays rejected regardless of scan outcome (FR-018/US6-s3/Edge L155)."

Spec anchors: FR-018 (verbatim): "Frontmatter blocks that fail YAML parsing MUST still be fed to secret scanning as raw text; existing required-frontmatter validation behavior remains unchanged (defense-in-depth, not a validator replacement)." US6-s3 (verbatim fragment): "the raw block text is included in the scan surface; existing required-frontmatter validation behavior is unchanged (scanning neither weakens nor replaces it)." Edge L155 (verbatim): "raw-block scanning must not mask the existing required-frontmatter rejection — a proposal failing name-required validation stays rejected regardless of scan outcome; order-independent guarantees both hold." Plan D-11 wiring clause (verbatim fragment): "scan surface additionally includes the **raw frontmatter block text** when YAML parsing degrades"; its guarantee sentence (verbatim): "required-frontmatter validation untouched and order-independent (Edge L155); warning semantics unchanged (non-blocking, user confirms at apply)." Coverage-map US6-s3 anchor row: "US6-s3 unparseable-frontmatter raw scan warning + validator unchanged/order-independent." Constitution carrier (Security & Validation Constraints, verbatim): "content hitting key/password/PEM patterns produces a warning shown with the diff; the user must confirm before apply." — the scan is evidence for consent, never a rejection source of its own (Constitution IV/V).

SCOPE DIVISION vs T046/T048 (duplicate-drift guard):
* T046's a3 fixture parks a NEW-family (JWT) secret on a YAML-**safe** frontmatter ``description`` — a PARSEABLE surface scanned through ``_scan_text``'s parsed-dict reconstruction, so its red attributes to family absence → T048. This module is the orthogonal complement: YAML-**failing** raw-block surfaces where the parsed-dict path is structurally unreachable (``split_markdown`` degrades a failed block to ``fm = {}``, skill.py L95–103), so every red here attributes to missing RAW-BLOCK wiring → T049, never to families. Machine enforcement of the boundary: the integrity leg below proves each fixture's frontmatter actually fails to parse (T046's own integrity test — "unparseable YAML is T047 territory" — guarantees no T046 document can drift into this module either).
* Every secret shape seeded here uses a PRE-EXISTING ``SECRET_RE`` pattern (password/api_key families already shipped at HEAD; the integrity leg verifies the hit through public ``scan_secrets``), so a red gate in this module can only mean "the raw block never reached the scanner" — exactly T049's text: "`_scan_text` (L199–212) additionally includes the RAW block text when YAML parsing degrades; wire at propose-time scan call sites where raw content is in hand. Required-frontmatter validation untouched." (tasks.md T049). If a fixture ever stopped matching pre-existing patterns it would misattribute to wiring and the integrity leg (green today) turns red first — attribution stays honest in both directions.

INTERPRETATION DISCLOSURE — where "warning emitted from the raw text" is observable: for content whose frontmatter fails YAML parsing, required-field validation necessarily fails too (the degraded ``fm = {}`` leaves ``name``/``description`` missing on both validators and ``tags`` missing additionally on create), and the propose path raises ``VALIDATION_ERROR`` before any proposal record or result dict exists — so at the service layer a raw-block warning has no shipped carrier alongside that rejection today, and NO artifact pins one into existence ("Required-frontmatter validation untouched" cuts both ways: T049 must not have to surface warnings through the refusal either). FR-018's binding obligation is the FEEDING itself — blocks "MUST still be fed to secret scanning as raw text" — and §8 pins the wiring point at "propose-time scan call sites where raw content is in hand", i.e. ``validate_create``/``validate_update``, whose ``ValidationResult.warnings`` lists are the shipped warning carrier (same surface T046 rides). This module therefore pins acceptance ① at the ValidationResult layer (create + update legs) and pins the rejection-stability half of Edge L155 at BOTH layers: validator errors unchanged at store level, and propose-level refusal ``VALIDATION_ERROR`` (code name binding per error catalog §1.2 frozen list; tasks.md format rule, verbatim: "Refusal-path tests assert the machine-matchable error code from contracts/error-and-config-contracts.md §1 **verbatim** — names are binding") unchanged at service level. Together the two halves ARE the order-independence guarantee: scan outcome varies (silent today, raw-text warning after T049) while rejection stays — "regardless of scan outcome" made literal.

ORDER-(b) FEASIBILITY ANALYSIS ("secret+valid-required-fields", acceptance ② second order): a degraded block AND valid required fields are NOT constructible — ``yaml.safe_load`` is all-or-nothing per block, so any YAMLError degrades the WHOLE frontmatter to ``{}`` and name/description/tags errors necessarily fire; T049's "Required-frontmatter validation untouched" forbids an implementation from salvaging partial fields out of a failing block (that would weaken the validator — precisely Edge L155's prohibition). The order-(b) guarantee is therefore pinned in its constructible, artifact-faithful form: valid required fields + a secret on the scan surface ⇒ the proposal is NOT rejected because of scanning — it proceeds with the warning shown (non-blocking semantics; the validator passes on its own merits and the scan never adds a refusal). This leg rides a pre-existing pattern so it stays green through T048/T049 unchanged. The impossibility fact itself is guarded: every degraded-block fixture in this module still fails name-required validation at store level (``test_degraded_block_still_fails_required_validation``, green today and after) — no future implementation may turn raw-block feeding into field salvage or scan-driven acceptance.

WARNING-MATCHING CRITERION (house convention, mirrored): any warning whose text mentions "secret" (tests/unit/test_us2_validation.py criterion; the shipped ``potential secret detected: …`` prefix vocabulary is deliberately NOT pinned here — warning wording beyond the family contracts is not behavior). Helper duplicated self-contained per this module's fixture policy (no cross-imports from T046's module; all fixtures below are independent constants with their own synthetic values — no import coupling between the two US6 modules, mirroring the tests.helpers-only convention both follow).

SYNTHETIC-ONLY DECLARATION (security-sensitive fixtures): every credential-like value below is hand-crafted dummy material clearly marked ``T047``/``Synthetic``/``Demo``; none was ever issued by any real service. The broken-YAML shapes (unterminated flow sequence, tab-indented line, unterminated quote) are fixture content exercising the documented degradation path — not attacks on a YAML parser under test.

RED-first attribution guide (tasks.md TDD note, verbatim: "tasks marked **RED-first** must be authored and observed failing against pre-hardening code before the matching implementation task lands"; Phase 8 header pins this phase's test tasks RED-first; T049 出处 names "RED-first via T047"):
* ``test_raw_block_secret_warns_at_create_validation`` ×3 and ``test_raw_block_secret_warns_at_update_validation`` ×3 are the DESIGNED REDS — at HEAD each fails solely because the unparseable block text never reaches ``scan_secrets`` (integrity leg proves the pattern exists and is block-only), so every red attributes to T049's wiring, not to a fixture defect or a missing family.
* Everything else is GREEN-first by design and stays a permanent gate: fixture-integrity legs; both validator-unchanged nets (store + service layers, dual-backend); the update-propose mirror of spec US6's Independent Test sentence ("propose an update whose frontmatter fails YAML parsing but whose raw block contains a secret pattern"); and the order-(b) non-rejection net. These are the literal test-ization of "scanning neither weakens nor replaces it" — T048/T049 must not tear any of them.

Layering resolution (mirrors T046's disclosed precedent): pure store-layer legs (integrity, validator warnings/errors) call the scan/validation surface directly and are backend-independent by construction — single-instance per the unit-suite convention; lifecycle legs (propose refusals, order-b proceed) ride the dual-backend ``backend`` fixture per the global rule "every behavior test is parametrized over `tests/conftest.py::backend` (local + sqlite); observable divergence = defect". The file path itself is pinned by the task text (tests/integration/).
"""
from __future__ import annotations

import pytest

from mcp_skills.service import ServiceError
from mcp_skills.store.skill import scan_secrets, split_markdown, validate_create, validate_update

from tests.helpers import build_skill_content, valid_skill_body


# --- Raw-block fixtures (self-contained; division vs T046's parseable a3 above) --
# Each document: an UNPARSEABLE frontmatter block (three distinct YAML failure
# shapes) whose raw text carries one PRE-EXISTING SECRET_RE pattern, over an
# otherwise-clean valid body. The secret exists ONLY inside the block bytes —
# proven by the integrity leg (body scan-free; probe absent from parsed.body).

RAW_BLOCK_FIXTURES = [
    {
        "id": "a1-unclosed-flow-sequence",
        # Unterminated flow sequence: yaml.safe_load raises ("expected ',' or ']'").
        "content": (
            "---\n"
            "name: raw-scan-a1\n"
            "description: [ops, leaked-paste\n"             # never closed => YAMLError
            "api_key=T047SyntheticBrokenBlockValue\n"       # pre-existing api_key family
            "---\n\n" + valid_skill_body()),
        "probe": "T047SyntheticBrokenBlockValue",
    },
    {
        "id": "a2-tab-indented-line",
        # Tab indentation: PyYAML refuses tab tokens ("found character '\\t'").
        "content": (
            "---\n"
            "name: raw-scan-a2\n"
            "description: leaked paste below\n"
            "\tpassword = T047TabIndentDemoSecretValue\n"   # pre-existing password family
            "---\n\n" + valid_skill_body()),
        "probe": "T047TabIndentDemoSecretValue",
    },
    {
        "id": "a3-unterminated-quote",
        # Unterminated double-quoted scalar => YAMLError at end of block.
        "content": (
            '---\n'
            'name: raw-scan-a3\n'
            'description: "leaked paste below\n'              # quote never closed
            'password = T047UnterminatedQuoteDemoValue\n'     # pre-existing password family
            "---\n\n" + valid_skill_body()),
        "probe": "T047UnterminatedQuoteDemoValue",
    },
]

# Canonical fixture for the service-level legs (first of the three; all three are
# still exercised at store level where the scan surface is observable).
CANONICAL_BROKEN = RAW_BLOCK_FIXTURES[0]

# Order-(b) document: VALID parseable required fields + a pre-existing-pattern
# secret on the body scan surface. Green today, must stay green through T048/T049
# — scanning warns but never rejects a valid proposal (non-blocking semantics).
ORDER_B_SLUG = "t047-order-b-valid-fields"
ORDER_B_CONTENT = build_skill_content(
    ORDER_B_SLUG, "T047 order-(b) document — valid fields, leaked body line", ["ops"],
    body=valid_skill_body() + "\napi_key = T047SyntheticOrderBValue\n")
ORDER_B_PROBE = "T047SyntheticOrderBValue"


def _secret_warnings(warnings):
    """Warnings carrying the secret-scan signal.

    House matching criterion from tests/unit/test_us2_validation.py: any warning
    whose text mentions "secret". The shipped message prefix vocabulary is
    deliberately NOT pinned here (mirrors T046's helper of the same name; that
    module keeps sole ownership of new-family fixtures — no import coupling).
    """
    return [w for w in warnings if "secret" in w.lower()]


def _raw_block(content: str) -> str:
    """Literal frontmatter-block bytes between the fences (fixture introspection).

    Mirrors split_markdown's fence slicing so this helper inspects THIS module's
    fixture data; it asserts nothing about src/ behaviour and pins no internals.
    """
    assert content.startswith("---\n")
    rest = content[len("---\n"):]
    end = rest.find("\n---")
    assert end != -1, "fixture must carry a closing fence"
    return rest[:end]


# --- Fixture integrity legs (GREEN today; attribution machinery) --------------

@pytest.mark.parametrize("fx", RAW_BLOCK_FIXTURES, ids=[f["id"] for f in RAW_BLOCK_FIXTURES])
def test_broken_block_fixtures_are_raw_only_and_preexisting_shape(fx):
    """Prove the two properties every red gate below depends on (GREEN-first).

    (1) DEGRADED: ``split_markdown`` degrades each block to ``fm = {}`` — this is
        T047's territory by construction (T046's integrity test states the same
        boundary from its side: "unparseable YAML is T047 territory").
    (2) RAW-ONLY + PRE-EXISTING SHAPE: the probe pattern hits through PUBLIC
        ``scan_secrets`` on the raw block bytes, while the parsed body carries no
        secret hit and not even the probe substring — so at HEAD nothing on the
        reachable scan surface (reconstruction over ``fm = {}`` plus body) can see
        it. A red warning gate therefore means ONLY "the raw block never reached
        the scanner" ⇒ attribution to T049's wiring is airtight, and the shapes
        here are immune to T048-family misattribution by construction.
    """
    parsed = split_markdown(fx["content"])

    assert parsed.frontmatter == {}, (
        f"{fx['id']}: fixture must exercise the degraded path (fm={{}} after "
        f"split_markdown) — a parseable block would drift into T046 territory")
    block_hits = scan_secrets(_raw_block(fx["content"]))
    assert block_hits, (
        f"{fx['id']}: fixture secret must match a PRE-EXISTING SECRET_RE pattern "
        f"(verified via public scan_secrets) — otherwise red gates would misattribute to T048 families")
    assert fx["probe"] in _raw_block(fx["content"]), "probe substring lives in the raw block"
    assert fx["probe"] not in parsed.body, (
        f"{fx['id']}: probe must be BLOCK-ONLY — a copy in the body would make "
        f"the HEAD red gate ambiguous between wiring-absent and surface-splitting defects")
    assert scan_secrets(parsed.body) == [], (
        f"{fx['id']}: parsed body must stay secret-free so the raw block is the ONLY candidate carrier")


# --- Order-(a) store layer: rejection unchanged + warning fires (both legs) ----

@pytest.mark.parametrize("validator", ["create", "update"], ids=["create-validator", "update-validator"])
@pytest.mark.parametrize("fx", RAW_BLOCK_FIXTURES, ids=[f["id"] for f in RAW_BLOCK_FIXTURES])
def test_degraded_block_still_fails_required_validation(validator, fx):
    """GREEN-first net — "existing required-frontmatter validation behavior UNCHANGED"
    (task text) / Edge L155's name-required clause made literal.

    Whatever the scan does with raw block text (silent today; warning after T049),
    a degraded block still fails name-required validation at BOTH validators —
    scanning "must not mask the existing required-frontmatter rejection". The
    substring pinned is the Edge-L155-named claim itself ("'name' is required"),
    not the full message format; ok/errors stability is the observable.

    This leg ALSO discharges order-(b)'s impossibility guard: no implementation
    may salvage valid fields out of a failing block (that would weaken the
    validator — Edge L155's "neither weakens" prohibition read on the feed side).
    """
    parsed = split_markdown(fx["content"])
    res = (validate_create(slug="raw-scan-x", scope="global", parsed=parsed)
           if validator == "create"
           else validate_update(slug="raw-scan-x", parsed=parsed))

    assert res.ok is False, (
        f"{fx['id']}/{validator}: degraded frontmatter must keep failing validation — "
        f"raw-block feeding must never turn into scan-driven or salvage-driven acceptance")
    assert any("'name' is required" in e for e in res.errors), (
        f"{fx['id']}/{validator}: Edge L155 pins that name-required rejection survives "
        f"regardless of scan outcome — errors={res.errors}")


@pytest.mark.parametrize("fx", RAW_BLOCK_FIXTURES, ids=[f["id"] for f in RAW_BLOCK_FIXTURES])
def test_raw_block_secret_warns_at_create_validation(fx):
    """DESIGNED RED → T049. Acceptance ① at the create scan call site: "warning fires on
    raw-block-only secrets" (verbatim acceptance) — the raw block text must be part of
    what ``validate_create`` feeds to the scanner even when YAML parsing degrades
    (FR-018: blocks "MUST still be fed to secret scanning as raw text"; §8 wiring point).

    RED at HEAD for exactly one reason, proven by the integrity leg above: the pattern
    exists (pre-existing family), is block-only, and ``_scan_text`` reconstructs from
    the parsed dict — which is empty here — so the bytes never reach ``scan_secrets``.
    Lands when T049 includes the raw block text on degradation ("additionally includes
    the RAW block text when YAML parsing degrades"). Rejection stability under this
    warning is pinned separately by ``test_degraded_block_still_fails_required_validation``
    (both legs together = Edge L155 "stays rejected regardless of scan outcome").
    """
    res = validate_create(slug="raw-scan-x", scope="global",
                          parsed=split_markdown(fx["content"]))

    assert _secret_warnings(res.warnings), (
        f"{fx['id']}: raw-block-only secret invisible at HEAD — unparseable block degrades to "
        f"fm={{}} and _scan_text reconstructs from the parsed dict only ('which loses unparseable "
        f"blocks', contract §8); lands at T049 (raw-frontmatter scan wiring), NOT T048 — the shape "
        f"is a pre-existing SECRET_RE pattern per the integrity leg")


@pytest.mark.parametrize("fx", RAW_BLOCK_FIXTURES, ids=[f["id"] for f in RAW_BLOCK_FIXTURES])
def test_raw_block_secret_warns_at_update_validation(fx):
    """DESIGNED RED → T049. The update validator shares the identical scan surface
    (``validate_update`` calls ``scan_secrets(_scan_text(parsed))`` — skill.py L329
    region), and spec US6's Independent Test names this scenario explicitly: "propose an update whose frontmatter fails YAML parsing but whose raw block contains a secret pattern → warning emitted". Pinned here at the scan call site where it is observable
    (see module docstring interpretation disclosure); the propose-level half of that same
    scenario — the refusal staying ``VALIDATION_ERROR`` — is pinned by
    ``test_degraded_block_update_propose_stays_rejected``. Same attribution as the create
    leg: raw-block wiring absent at HEAD → T049; shape pre-existing → never T048."""
    res = validate_update(slug="raw-scan-x", parsed=split_markdown(fx["content"]))

    assert _secret_warnings(res.warnings), (
        f"{fx['id']}: update-path raw-block secret invisible at HEAD — same degraded "
        f"reconstruction blind spot; lands at T049")


# --- Order-(a) service layer: propose refusals stay rejected, dual-backend -----

@pytest.mark.parametrize("fx", RAW_BLOCK_FIXTURES, ids=[f["id"] for f in RAW_BLOCK_FIXTURES])
def test_degraded_block_propose_stays_rejected_create(fx, backend):
    """GREEN-first net — Edge L155 at the lifecycle layer, create side: "a proposal failing
    name-required validation stays rejected regardless of scan outcome". The refusal code is
    ``VALIDATION_ERROR`` verbatim (error catalog §1.2 frozen existing-code list; tasks.md format
    rule binds refusal-path codes by name), its message still names the required-field failure,
    and NOTHING is stored on rejection (zero-write discipline — T007 precedent).

    "Regardless of scan outcome" made literal across time: HEAD's scan outcome for this
    content is silence; after T049 it additionally carries a raw-block warning — and this
    leg must pass identically in both worlds. If a future wiring turned the secret finding
    into acceptance (or masked/rewrote the rejection), this net turns red by name.
    """
    service = backend[1]  # (config, service, kind) — conftest.backend dual-backend rule

    with pytest.raises(ServiceError) as excinfo:
        service.propose(action="create", scope="global", skill_id="raw-scan-x",
                        content=fx["content"], reason=f"T047 order-(a) {fx['id']} (synthetic)")

    assert excinfo.value.code == "VALIDATION_ERROR", excinfo.value.code
    assert "'name' is required" in str(excinfo.value), (
        f"{fx['id']}: refusal must still cite the name-required validation failure — "
        f"scanning neither weakens nor replaces it (Edge L155)")
    assert service.backend.list_proposals("global") == [], (
        f"{fx['id']}: a rejected proposal stores nothing (fail-before-store discipline)")


def test_degraded_block_update_propose_stays_rejected(backend):
    """GREEN-first net — the update mirror of spec US6's Independent Test scenario and of
    Edge L155 at lifecycle level: an UPDATE whose content carries an unparseable frontmatter
    block with a raw-block-only secret is refused with ``VALIDATION_ERROR`` naming the
    name-required failure, on both backends, and the refusal stores no additional record.

    The seed skill is proposed+applied through shipped APIs first (real store state); only
    the follow-up update content is degraded. Post-refusal proposal count must equal the
    pre-refusal count — the create-proposal record from seeding stays untouched."""
    service = backend[1]  # (config, service, kind)

    seed_res = service.propose(action="create", scope="global", skill_id="t047-update-seed",
                               content=build_skill_content(
                                   "t047-update-seed", "T047 update-leg seed", ["ops"]),
                               reason="T047 seed for degraded-update refusal leg")
    assert seed_res["ok"] is True, seed_res
    applied = service.apply(seed_res["proposal_id"], session="t047-seed")
    assert applied.get("ok") is True, applied

    before = len(service.backend.list_proposals("global"))
    with pytest.raises(ServiceError) as excinfo:
        service.propose(action="update", scope="global", skill_id="t047-update-seed",
                        content=CANONICAL_BROKEN["content"],
                        reason="T047 order-(a) update mirror (synthetic)")

    assert excinfo.value.code == "VALIDATION_ERROR", excinfo.value.code
    assert "'name' is required" in str(excinfo.value), (
        "degraded update content must still fail name-required validation — raw-block "
        "scanning neither weakens nor replaces it (Edge L155)")
    assert len(service.backend.list_proposals("global")) == before, (
        "the refused update stores no proposal record")


# --- Order-(b): secret + valid required fields ⇒ scan never rejects -------------

def test_valid_required_fields_with_secret_is_not_rejected(backend):
    """GREEN-first net — acceptance ② second order ("secret+valid-required-fields"), the
    non-rejection direction of "order-independent guarantees both hold": a proposal whose
    required frontmatter is fully valid and which merely CARRIES a secret on the scan surface
    proceeds normally — warning shown with the diff, flagged unvalidated for consent, and
    never refused because of the scan. The validator passes on its own merits; scanning
    "neither weakens nor replaces it" read from the scan side means the scanner adds no
    refusal of its own (Constitution IV: evidence for consent, not a gate).

    Rides a PRE-EXISTING pattern in the body so this leg is green today AND must stay green
    through T048/T049 — additive families and raw-block wiring change neither non-blocking
    semantics nor this order's outcome. (Non-duplication note: test_us2_validation pins known-shape
    DETECTION at scanner level; T046's apply-net pins confirmed-apply end-to-end for NEW-family
    fixtures; this leg uniquely pins the ORDER-B guarantee — absence of rejection — inside the
    raw-frontmatter feature's acceptance surface.)"""
    service = backend[1]  # (config, service, kind)

    res = service.propose(action="create", scope="global", skill_id=ORDER_B_SLUG,
                          content=ORDER_B_CONTENT, reason="T047 order-(b) net (synthetic)")

    assert res["ok"] is True, (
        "secret+valid-required-fields must NOT be rejected — scanning never replaces the "
        "validator or adds its own refusals (Edge L155 / US6-s3 non-blocking semantics)")
    validation = res["validation"]
    assert validation["has_secrets"] is True and validation["validated"] is False, (
        "the secret finding still surfaces as evidence for consent (boxer-#4 carrier)")
    assert _secret_warnings(res["warnings"]), res["warnings"]
    assert isinstance(res["diff"], str) and ORDER_B_PROBE in res["diff"], (
        "warning shown WITH the diff — user sees exactly what they would be consenting to")