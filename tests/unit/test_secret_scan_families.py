"""T046 — US6 secret-scan families: leak fixtures + curated benign corpus.

Authoritative task text (tasks.md T046): "representative leak fixtures per family (`eyJ…` two-segment JWT shape; AWS secret access key via credential-context pairing with the 40-char value shape; generic `token`/`secret`/`credential` assignments of sufficient length) ALL produce warnings shown with the diff under existing non-blocking semantics (US6-s1); curated benign corpus ships as test deliverables with ZERO false positives from the new patterns". T046 acceptance, verbatim: "100% of leak fixtures flagged + 0 FP across corpus at the gate run; both fixture sets committed as test data."

Binding family definitions — contracts/dependency-validation.md §8 first bullet (verbatim fragment): "JWT-shaped strings (`eyJ…` two-segment form); AWS secret access keys via credential-context pairing with the 40-char value shape; generic `token`/`secret`/`credential` assignments of sufficient length." Same bullet pins the semantics this module protects: "warning semantics unchanged — non-blocking, user confirms at apply".

Negative-fixture obligation (§8 second bullet, verbatim): "every new family ships curated benign-content fixtures proving zero false positives (FR-017/SC-007) — fixtures are test deliverables, not optional." Spec FR-017 adds: "Every new scanning pattern MUST ship with negative fixtures demonstrating no false positives on benign content; those fixtures are part of this feature's test deliverables." SC-007 requires the families to "flag 100% of their representative leak fixtures AND produce 0 false positives across the curated benign corpus (both fixture sets ship with tests)". T048 delegates its FP gate here explicitly: "false-positive controls validated by T046's corpus".

REGEX-TEXT DISCLAIMER — over-pin guard (contract §8 header, verbatim fragment): "regex text is implement discretion within these family definitions." The assertions in this module therefore pin BEHAVIOR only — the three family definitions above, the warning carrier ("shown with the diff"), and non-blocking semantics. NOTHING here asserts or hints at T048's exact regex/wording/thresholds; any such pin would lock the discretion away and is out of bounds by construction (the 40-char assertions below re-pin a clause the contract itself states verbatim — they police THIS module's fixture data, never a pattern). boxer-findings F7 remediation pattern sketches are likewise consumed BY POINTER as guidance, not binding text (T046 source note: "注意误报控制：新 pattern 需配 negative fixtures 测试。").

Spec anchors: FR-016 families surfaced "as a warning shown with the diff under existing non-blocking semantics (user confirms at apply)"; US6-s1: "a secret-scan warning is produced and shown with the diff (non-blocking; user still confirms at apply per existing semantics)". Constitution IV carrier (Security & Validation Constraints, verbatim): "content hitting key/password/PEM patterns produces a warning shown with the diff; the user must confirm before apply." — the scan informs the user at consent time; it NEVER rejects or rewrites content on the user's behalf. The shipped carriers this module rides: ``validate_create`` / ``validate_update`` warning lists, and ``service.propose``'s result dict (same response carries ``warnings`` AND the unified ``diff`` — service.py ``_propose_result``), mirrored from tests/unit/test_boxer_fixes.py's boxer-#4 validation surfacing. Warning matching uses the house criterion of tests/unit/test_us2_validation.py: any warning whose text mentions "secret" (the shipped prefix vocabulary is deliberately not pinned).

Layering resolution (task text says "Unit+integration fixture suite"; file is pinned to ``tests/unit/``): one module at the pinned path, two layers — pure store-layer legs call the scan/validation surface directly (backend-independent by construction; mirrors tests/unit/test_crosscutting_unit.py and test_us2_validation.py single-instance convention), while lifecycle legs ride the dual-backend ``backend`` fixture per the global rule "every behavior test is parametrized over `tests/conftest.py::backend` (local + sqlite); observable divergence = defect" — the "integration" facet of the task label is this service-level propose/apply surface exercised through real stores, not a second file. The raw-frontmatter scan surface (FR-018/US6-s3) is deliberately OUT of this module — that is T047's ``tests/integration/test_raw_frontmatter_scanning.py``; the integrity test below machine-enforces that every document here carries parseable YAML so no leg drifts into that territory.

RED-first attribution guide (tasks.md: RED-first tasks "must be authored and observed failing against pre-hardening code before the matching implementation task lands"):
* Leak legs over ``validate_create`` / ``service.propose`` / ``validate_update`` are RED today on BOTH counts — the current SECRET_RE region (skill.py L29–46) has no JWT, AWS-secret-context or generic token/secret/credential family, so every fixture below was verified ZERO-HIT against pre-hardening SECRET_RE at authoring time; each red failure is therefore purely "FR-016 family absent" and attributes to T048 (additive families within the §8 definitions), not to a fixture defect. They become permanent SC-007 regression members once GREEN.
* Everything else here is GREEN-first by design and stays a permanent gate: fixture-integrity legs; the apply-after-confirmation net (pins US6-s1's non-blocking parenthetical — shipped behavior today, must survive T048 unchanged); and every corpus leg (zero-FP baseline net against pre-hardening patterns TODAY; after T048 lands, ANY hit on these items is a false positive against FR-017/SC-007 — exactly the control dimension T048's acceptance delegates to this file).

Benign-corpus curation standard (FR-017 teeth): every corpus item is curated as *legitimately benign under the three §8 family definitions* — keyword-only mentions with no assignment, values an order of magnitude below any plausible "sufficient length" threshold, a 40-char blob WITHOUT credential context (the pairing clause requires BOTH sides), ordinary operational prose — NOT merely "strings today's regex happens not to match". Boundary-control items name in comments which family-definition clause they constrain. Documented exclusion class: strings shaped ``eyJ<segment>.<segment>`` are by definition what the JWT family flags; such shapes never appear in the corpus, and FR-017 zero-FP means benign content stays invisible — not that suspicious shapes must.

SYNTHETIC-ONLY DECLARATION (security-sensitive fixtures): every credential-like value below is clearly fake and cannot be a real credential — the AWS values are the canonical public-documentation example placeholder (``…EXAMPLEKEY``, published by AWS in its own docs as a non-working example) plus a hand-crafted ``MOCK``-marked dummy; both JWT segments base64-decode to demo claims only ("sub=demo-user", "role=synthetic" / "sub=demo"); the token/secret/credential values are hand-typed dummy strings; the bare hash is a deterministic sha256-derived digest of this feature's own name. No secret below was ever issued by any real service.
"""
from __future__ import annotations

import pytest

from mcp_skills.store.skill import (
    scan_secrets,
    split_markdown,
    validate_create,
    validate_update,
)

from tests.helpers import build_skill_content, valid_skill_body


# --- Family A — JWT-shaped strings -----------------------------------------
# Binding family text (§8 / FR-016): "JWT-shaped strings (`eyJ…` two-segment form)".
# Both values below are literally `eyJ…` two-segment shape; segments base64-decode
# to demo claims only (module docstring synthetic declaration). Three-segment
# JWTs are NOT seeded: the binding definition names the two-segment form, and
# anything beyond it is implement discretion (contract §8 header).

JWT_A1 = ("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"                 # {"alg":"HS256","typ":"JWT"}
          ".eyJzdWIiOiJkZW1vLXVzZXIiLCJyb2xlIjoic3ludGhldGljIn0")  # {"sub":"demo-user","role":"synthetic"}
JWT_A2 = ("eyJhbGciOiJIUzI1NiJ9"                                 # {"alg":"HS256"}
          ".eyJzdWIiOiJkZW1vIn0")                                # {"sub":"demo"}

# Frontmatter-surface carrier for family A: _scan_text (skill.py L199–212, T-5
# history) reconstructs frontmatter and scans it together with the body — so a
# new-family leak parked in `description` must warn too. The value below is
# YAML-safe by construction (no colon+space inside; em-dash separator), verified
# to parse verbatim AND to survive canonicalisation byte-for-byte (diff probe).
DESC_A3 = ("Paste example under review \u2014 " + JWT_A1)

# --- Family B — AWS secret access keys --------------------------------------
# Binding family text (§8): "AWS secret access keys via credential-context pairing
# with the 40-char value shape"; FR-016: "detected via credential-context pairing
# with the value shape". Detection needs BOTH sides of the pairing: the
# credential context AND the qualifying value. Values are exactly 40 characters —
# a clause the contract states verbatim (mechanically pinned in
# test_fixture_value_shapes_pinned below; that assertion polices THIS module's
# fixture data, not any pattern text).

AWS_DOC_VALUE = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"   # AWS public-docs example placeholder (non-working by publication)
AWS_MOCK_VALUE = "MOCKAWSSecretAccessKeySyNtHeTiC012345678"  # hand-crafted dummy, MOCK-marked

# --- Family C — generic token/secret/credential assignments ------------------
# Binding family text (§8): "generic `token`/`secret`/`credential` assignments of
# sufficient length". "Sufficient length" is implement discretion (contract §8
# header), so NO boundary number is asserted here; fixture values are instead made
# unambiguously long (>= 32 alnum chars) so any reasonable in-family threshold
# flags them. Hand-typed dummies (module docstring synthetic declaration).

GEN_TOKEN_VALUE = "7f3a9c2e5b8d1f6a4c0e9b2d7f5a3c8e1b9d6f4a"       # 40 alnum
GEN_SECRET_VALUE = "Q2w4e6y8u0o2i4a6s8c0e9b7d5f3a1nV5xZ7"          # 36 alnum
GEN_CREDENTIAL_VALUE = "SyNtHeTiCvAlUeRcFoRT0kHwErKeB5xQ7zL9mK2nP"  # 41 alnum

# Corpus control value: git-commit-hash shape WITHOUT any credential context —
# the most common realistic false-positive bait for an over-broad family-B or
# bare-value pattern. Exactly 40 hex chars = sha256("mcp-skills-t046-benign-corpus")[:40]
# (deterministic digest of this feature's own name; verified zero-hit at HEAD).
HASH_40_NO_CONTEXT = "13b4765a2f9b8e7a6d261e9fa9820bd61f3e9260"


def _fixture_doc(slug: str, snippet: str) -> str:
    """A fully valid skill document whose body ends with the leaked line.

    ``valid_skill_body()`` keeps every non-secret validation input clean (all
    required sections present, tiny size), so once T048 lands the ONLY possible
    warning on these documents is a secret-scan hit — attribution stays
    unambiguous in both directions (red = family absent; green-after-T048 =
    family works and nothing else fires).
    """
    return build_skill_content(
        slug, f"T046 fixture {slug}", ["ops"],
        body=valid_skill_body() + "\n" + snippet)


# Leak fixtures: (id, family label, content, probe). ``probe`` is a substring
# that survives canonicalisation verbatim and must appear in the proposal diff —
# the "shown with the diff" pin (US6-s1 / Constitution II transparency-for-consent
# semantics; shipped carrier = propose result carrying warnings AND diff together).
LEAK_FIXTURES = [
    {
        "id": "a1-jwt-two-segment-code-fence",
        "family": "jwt-shape",
        "content": _fixture_doc("leak-a1-jwt-fence",
                                "Paste example below (two-segment form, synthetic demo token):\n"
                                "\n```text\n" + JWT_A1 + "\n```\n"),
        "probe": JWT_A1,
    },
    {
        "id": "a2-jwt-two-segment-inline-prose",
        "family": "jwt-shape",
        "content": _fixture_doc("leak-a2-jwt-prose",
                                "Step notes sometimes carry a pasted token inline, for example\n"
                                + JWT_A2 + "\nappears verbatim in the document.\n"),
        "probe": JWT_A2,
    },
    {
        "id": "a3-jwt-frontmatter-description",
        "family": "jwt-shape",
        # Frontmatter surface: rides _scan_text's reconstruction (T-5), so a new
        # family must warn here exactly as it would in the body. Parseable YAML;
        # raw-block behaviour belongs to T047, not this module.
        "content": build_skill_content("leak-a3-jwt-fm", DESC_A3, ["ops"]),
        "probe": JWT_A1,
    },
    {
        "id": "b1-aws-secret-equals-pairing",
        "family": "aws-context-pairing",
        # Canonical paste shape: credential-context keyword + assignment operator
        # + the 40-char value. In-family under every reading of §8's pairing clause.
        "content": _fixture_doc("leak-b1-aws-eq",
                                "```ini\n"
                                "aws_secret_access_key=" + AWS_DOC_VALUE + "\n```\n"),
        "probe": AWS_DOC_VALUE,
    },
    {
        "id": "b2-aws-secret-prose-pairing-adjacent",
        "family": "aws-context-pairing",
        # No assignment operator anywhere near the keyword — this case pins the
        # credential-context PAIRING clause specifically (context word directly
        # adjacent to the 40-char value shape in prose), which NO generic
        # assignment family could satisfy; if T048 collapses family B into
        # operator forms only, this fixture turns red and forces the real pairing.
        # Deliberately kept on ONE line with DIRECT adjacency: context-window size
        # and newline tolerance are implement discretion (contract §8 header) and
        # are NOT pinned — every reasonable windowed reading flags direct adjacency.
        "content": _fixture_doc("leak-b2-aws-prose",
                                "Recovered from the migration notes \u2014 the demo account's AWS secret access key "
                                + AWS_MOCK_VALUE + " belongs to a retired example account.\n"),
        "probe": AWS_MOCK_VALUE,
    },
    {
        "id": "c1-generic-token-spaced-equals",
        "family": "generic-assignment",
        "content": _fixture_doc("leak-c1-token", "token = " + GEN_TOKEN_VALUE + "\n"),
        "probe": GEN_TOKEN_VALUE,
    },
    {
        "id": "c2-generic-secret-colon-quoted",
        "family": "generic-assignment",
        # Quoted-value variant (operator + quoting style common in config files);
        # the quoting is fixture content, not an assertion about any pattern.
        "content": _fixture_doc("leak-c2-secret",
                                "secret: '" + GEN_SECRET_VALUE + "'\n"),
        "probe": GEN_SECRET_VALUE,
    },
    {
        "id": "c3-generic-credential-tight-equals",
        "family": "generic-assignment",
        "content": _fixture_doc("leak-c3-credential", "credential=" + GEN_CREDENTIAL_VALUE + "\n"),
        "probe": GEN_CREDENTIAL_VALUE,
    },
]

# Curated benign corpus (FR-017 / SC-007). Curation standard = family-definition-
# benign under the THREE §8 definitions (see module docstring), each boundary
# control naming the clause it constrains. None may produce any secret hit after
# T048 lands; today they are also verified zero-hit against pre-hardening SECRET_RE,
# so these legs double as the regression net the additive families must not tear.
CORPUS_ITEMS = [
    {"id": "plain-prose-zh", "snippet":
     "本技能用於壓縮日誌並重啟服務，所有操作皆在授權環境內執行。設定檔位於 /etc/skills/config.yaml。"},
    # Keyword mentions with NO assignment operator and NO value — family C is an
    # ASSIGNMENT family; bare vocabulary must stay silent.
    {"id": "concept-mentions-no-assignment", "snippet":
     "Load service credentials from environment variables at runtime; never paste tokens or keys into this document."
     "（运行时从环境读取凭据；切勿把 token 或密钥粘贴进本文档。）"},
    {"id": "table-row-keyword-only", "snippet":
     "| Setting | Source |\n| --- | --- |\n"
     "| Service credential injection | Environment variables provided by the deployment platform |"},
    # Near-miss lengths: values an order of magnitude below any plausible
    # "sufficient length" discretion. Constrains the family-C length clause
    # without asserting a boundary number (threshold text is implement discretion).
    {"id": "short-assignment-near-misses", "snippet":
     "token = n5\nsecret=ok\ncredentials: none"},
    # Pairing + value-shape control (FR-016 verbatim): credential-context keyword
    # with NO qualifying 40-char value must stay silent — detection requires BOTH
    # the context pairing AND the value shape, never either side alone.
    {"id": "aws-context-no-value", "snippet":
     "- aws_secret_access_key:\n"
     "The AWS credentials use IAM roles; secret access keys are never written into skill files."},
    # A 40-char blob WITHOUT credential context must stay silent — the pairing
    # clause's other half. Commit-hash shape is the most common realistic FP bait.
    {"id": "bare-40char-hash-no-context", "snippet":
     "Reference commit " + HASH_40_NO_CONTEXT + " is unaffected by this procedure."},
    {"id": "version-pins", "snippet":
     "Dependency pin: mcp-skills==0.3.1, uvicorn>=0.29 (see the deployment guide)."},
    # Short base64-ish fragment (8 chars) — below every plausible value threshold;
    # also guards against a family-A overreach onto non-eyJ shapes.
    {"id": "short-base64-fragment", "snippet":
     "Example of a short digest fragment: Zm9vYmFy (base64 of the word foobar)."},
    # Environment-variable NAME plus secret-manager vocabulary — no operator, no
    # value; ordinary operational prose on both scan surfaces.
    {"id": "env-var-name-and-secret-manager", "snippet":
     "The environment variable name MCP_TOKEN is read by the startup script; its value lives only in the secret manager."},
    {"id": "security-ops-prose", "snippet":
     "The security team reviews every skill before publication; leaked credentials are rotated immediately and each rotation is recorded in the audit log."},
    # Config-template comment: keyword inside a comment, no assignment value.
    {"id": "yaml-config-template-comment", "snippet":
     "service:\n  name: log-archiver\n"
     "  # token is injected by the deploy system, do not fill it in here\n"
     "  timeout_seconds: 30"},
    {"id": "shell-command-example", "snippet":
     "$ export SKILL_HOME=/var/lib/skills\n$ mcp-skills serve --scope project"},
]


def _secret_warnings(warnings):
    """Warnings carrying the secret-scan signal.

    House matching criterion from tests/unit/test_us2_validation.py: any warning
    whose text mentions "secret". The shipped message prefix vocabulary is
    deliberately NOT pinned here (warning wording is not part of the §8 behavioral
    contract; pinning it would over-pin beyond family definitions).
    """
    return [w for w in warnings if "secret" in w.lower()]


def _corpus_doc(item) -> str:
    """A fully valid skill document whose body ends with a corpus item."""
    return build_skill_content(
        f"benign-{item['id']}", "T046 benign corpus item", ["ops"],
        body=valid_skill_body() + "\n" + item["snippet"])


def _all_documents():
    """Every document this module feeds to a scan/validation/lifecycle surface.

    Used by the integrity test below: all must carry parseable frontmatter, so no
    leg of THIS module can drift into T047's raw-frontmatter (FR-018/US6-s3)
    territory — unparseable blocks are out of scope here BY CONSTRUCTION.
    """
    for fixture in LEAK_FIXTURES:
        yield fixture["id"], fixture["content"]
    for item in CORPUS_ITEMS:
        yield item["id"], _corpus_doc(item)
    # The frontmatter-vocabulary leg's document (built inline there; duplicated
    # here deliberately so the integrity sweep covers it too).
    yield ("fm-credential-vocab", build_skill_content(
        "fm-credential-vocab",
        "Loads service credentials from environment variables at runtime; token rotation is handled by the platform secret manager.",
        ["ops", "security"], body=valid_skill_body()))


# --- Fixture integrity legs (GREEN today; valid regardless of T048) ---------

def test_all_documents_parse_yaml_cleanly():
    """Integrity precondition for this module's scope boundary.

    Every fixture/corpus document must yield a NON-EMPTY parsed frontmatter with
    ``name`` == slug — i.e. all YAML here is parseable, so nothing in this module
    exercises (or pre-empts) the raw-block scan surface that FR-018/US6-s3 and
    T047 own. A document whose YAML failed to parse would silently degrade via
    ``split_markdown``'s fm={} path and drag this unit module into integration
    territory — this gate makes that impossible by construction.
    """
    for doc_id, content in _all_documents():
        parsed = split_markdown(content)
        assert isinstance(parsed.frontmatter, dict) and parsed.frontmatter, (
            f"{doc_id}: frontmatter failed to parse (unparseable YAML is T047 territory)")
        assert parsed.frontmatter.get("name"), f"{doc_id}: fixture documents must carry a name"


def test_fixture_value_shapes_pinned():
    """Mechanical pins for the shape clauses stated VERBATIM by FR-016/§8.

    "the 40-char value shape" (contract §8 / FR-016) — both AWS fixture values are
    exactly 40 characters drawn from the conventional secret-key charset; that is
    this module policing its own fixture data against the contract text, NOT a pin
    on any regex T048 writes. Generic-family values satisfy the unasserted
    "sufficient length" discretion with a wide margin (>= 32 alnum chars); no
    boundary number is asserted here on purpose — threshold/regex text is implement
    discretion within the family definitions (contract §8 header). The corpus hash
    control is pinned to exactly 40 lowercase hex so its bare-value role stays true.
    """
    assert len(AWS_DOC_VALUE) == 40, "FR-016: AWS secret value shape is 40 chars"
    assert len(AWS_MOCK_VALUE) == 40, "FR-016: AWS secret value shape is 40 chars"
    for name, val in (("AWS_DOC_VALUE", AWS_DOC_VALUE), ("AWS_MOCK_VALUE", AWS_MOCK_VALUE)):
        assert all(c.isalnum() or c in "/+=" for c in val), (
            f"{name}: fixture value must sit inside the family's conventional secret charset")
    for name, val in (("GEN_TOKEN_VALUE", GEN_TOKEN_VALUE),
                      ("GEN_SECRET_VALUE", GEN_SECRET_VALUE),
                      ("GEN_CREDENTIAL_VALUE", GEN_CREDENTIAL_VALUE)):
        assert len(val) >= 32 and val.isalnum(), f"{name}: dummy must be long alphanumeric"
    assert len(HASH_40_NO_CONTEXT) == 40, "corpus control must be exactly 40 chars (pairing-clause bait)"
    assert all(c in "0123456789abcdef" for c in HASH_40_NO_CONTEXT), "hash shape: lowercase hex"


# --- Leak legs (RED until T048 lands; permanent SC-007 regression members) --

@pytest.mark.parametrize("fixture", LEAK_FIXTURES, ids=[f["id"] for f in LEAK_FIXTURES])
def test_leak_fixture_warns_nonblocking_at_validation(fixture):
    """US6-s1 store layer: a warning is produced and NOTHING blocks.

    Contract §8 pins the semantics these assertions protect: "warning semantics
    unchanged — non-blocking, user confirms at apply". So for every family fixture
    ``validate_create`` must (a) stay ``ok`` with zero errors (the scan never
    rejects — Constitution IV: it informs, never substitutes for user consent) and
    (b) emit a secret warning. RED today = the FR-016 families are not implemented
    yet; lands at T048. Verified zero-hit against pre-hardening SECRET_RE at
    authoring time, so the red is purely family-absent, never fixture defect.
    """
    content = fixture["content"]
    parsed = split_markdown(content)
    slug = parsed.frontmatter["name"]

    res = validate_create(slug=slug, scope="global", parsed=parsed)

    assert res.errors == [], f"scan must never block: {res.errors}"
    assert res.ok is True, "secret findings are warnings, not errors (US6-s1)"
    assert _secret_warnings(res.warnings), (
        f"{fixture['id']}: expected a secret warning for family {fixture['family']!r} — "
        f"FR-016 pattern family absent at HEAD; lands at T048 (additive SECRET_RE families)")


@pytest.mark.parametrize("fixture", LEAK_FIXTURES, ids=[f["id"] for f in LEAK_FIXTURES])
def test_leak_fixture_propose_surfaces_warning_with_diff(fixture, backend):
    """US6-s1 lifecycle layer (dual-backend per the global rule): propose is NOT
    blocked, the secret warning rides the proposal response TOGETHER WITH the diff
    (the shipped carrier: ``_propose_result`` returns ``warnings`` and ``diff`` on
    one dict; the stored proposal record carries both), ``validation`` flags it
    unvalidated, and the leaked material is shown in the diff for review at consent.

    Mirrors the boxer-#4 validation surfacing already pinned by
    tests/unit/test_boxer_fixes.py; here it must hold for every new family. RED
    today at the ``has_secrets`` gate (family absent → T048); the diff-probe leg
    passes today and after — it pins the shipped show-with-diff carrier, not the
    new patterns.
    """
    service = backend[1]  # (config, service, kind) — conftest.backend
    content = fixture["content"]
    parsed = split_markdown(content)
    slug = parsed.frontmatter["name"]

    res = service.propose(action="create", scope="global", skill_id=slug,
                          content=content, reason=f"T046 {fixture['id']} (synthetic)")

    assert res["ok"] is True, "propose must not be blocked by secret findings"
    validation = res["validation"]
    assert validation["has_secrets"] is True, (
        f"{fixture['id']}: FR-016 family {fixture['family']!r} absent at HEAD — lands at T048 "
        f"(validation.has_secrets gate; family definition per contract §8)")
    assert validation["validated"] is False, "flagged proposals surface unvalidated (boxer #4)"
    assert _secret_warnings(res["warnings"]), res["warnings"]
    # "shown with the diff" pin: the proposal response carries the unified diff and
    # the leaked material appears verbatim in it — the user sees exactly what they
    # are consenting to (Constitution II transparency-for-consent; Constitution IV).
    assert isinstance(res["diff"], str) and fixture["probe"] in res["diff"], (
        f"{fixture['id']}: leak material missing from the shown diff")


@pytest.mark.parametrize("fixture", LEAK_FIXTURES, ids=[f["id"] for f in LEAK_FIXTURES])
def test_leak_fixture_update_validation_flags(fixture):
    """The update path shares the same scan surface (``validate_update`` calls the
    identical ``scan_secrets(_scan_text(parsed))`` — skill.py L329 region): every
    family fixture must warn there too, still non-blocking. RED today = family
    absent → T048; permanent regression member after."""
    content = fixture["content"]
    parsed = split_markdown(content)
    slug = parsed.frontmatter["name"]

    res = validate_update(slug=slug, parsed=parsed)

    assert res.errors == [] and res.ok is True, f"update path must stay non-blocking: {res}"
    assert _secret_warnings(res.warnings), (
        f"{fixture['id']}: update-path secret warning absent for family "
        f"{fixture['family']!r} — FR-016 family lands at T048")


@pytest.mark.parametrize("fixture", LEAK_FIXTURES, ids=[f["id"] for f in LEAK_FIXTURES])
def test_leak_fixture_apply_after_user_confirmation_nonblocking(fixture, backend):
    """GREEN-first regression net — US6-s1's parenthetical "(non-blocking; user still
    confirms at apply per existing semantics)" pinned end-to-end on real stores.

    Deliberately asserts NO warning presence here (that is the leak legs' job and
    would make this leg red today, muddying its net character): what it pins is the
    Constitution IV carrier behavior — a proposal carrying secret findings is still
    fully applyable after user confirmation, and what gets stored is EXACTLY what
    the diff showed: the server never rejects on scan grounds and never rewrites or
    redacts content on the user's behalf. GREEN today (non-blocking semantics are
    shipped); must STAY green through T048 — a family that turns warnings into
    blocks or silent redactions breaks this net on both backends.
    """
    service = backend[1]  # (config, service, kind) — conftest.backend
    content = fixture["content"]
    parsed = split_markdown(content)
    slug = parsed.frontmatter["name"]

    res = service.propose(action="create", scope="global", skill_id=slug,
                          content=content, reason=f"T046 {fixture['id']} consent-net")
    assert res["ok"] is True, "propose must never be blocked by secret findings"

    applied = service.apply(res["proposal_id"], session="t046-consent")
    assert applied.get("ok") is True, (
        f"{fixture['id']}: user-confirmed apply must succeed — scan warnings are "
        f"evidence for consent, never a server-side block (Constitution IV)")

    row = service.backend.get_skill("global", slug)
    assert row is not None, f"{fixture['id']}: skill must be installed after confirmed apply"
    assert fixture["probe"] in row.content, (
        f"{fixture['id']}: stored content must equal what the diff showed — "
        f"scan never rewrites/redacts user content (Constitution IV boundary)")


# --- Benign-corpus legs (GREEN today; permanent FR-017/SC-007 FP gate) ------
# T048 acceptance delegates: "false-positive controls validated by T046's corpus."
# After T048 lands, ANY hit on these items is a false positive that turns the
# delivery red — that is the point of shipping them. Teeth were rehearsed in
# sandbox mutation rounds (over-broad generic-family / bare-40-char-hash /
# no-length-floor injections flip exactly the intended control items red); see
# the T046 implement record in tasks.md for the rehearsal ledger.

@pytest.mark.parametrize("item", CORPUS_ITEMS, ids=[c["id"] for c in CORPUS_ITEMS])
def test_corpus_item_has_zero_secret_hits(item):
    """SC-007: 0 false positives across the curated benign corpus (scanner layer).

    Verified zero-hit against pre-hardening ``SECRET_RE`` at authoring time, so
    this leg is green BEFORE and AFTER T048 unless a new pattern overreaches its
    family definition — in which case it must fail here, loudly, by name.
    """
    assert scan_secrets(item["snippet"]) == [], (
        f"corpus item {item['id']!r} produced secret hits — false positive against "
        f"FR-017/SC-007; new pattern exceeds its §8 family definition")


@pytest.mark.parametrize("item", CORPUS_ITEMS, ids=[c["id"] for c in CORPUS_ITEMS])
def test_corpus_item_clean_through_create_validation(item):
    """Same corpus through the full create-validation pipeline (frontmatter
    reconstruction + body — ``_scan_text`` surface). Benign items must yield ZERO
    secret warnings and stay fully valid. Secret-only assertion on purpose: other
    warning families are out of this module's scope; FR-017 binds the SCAN.
    """
    slug = f"benign-{item['id']}"
    res = validate_create(slug=slug, scope="global",
                          parsed=split_markdown(_corpus_doc(item)))

    assert res.ok is True and res.errors == [], f"{item['id']}: {res.errors}"
    assert _secret_warnings(res.warnings) == [], (
        f"{item['id']}: benign content produced secret warnings — FR-017 violation "
        f"(curated family-definition-benign material must stay invisible)")


@pytest.mark.parametrize("item", CORPUS_ITEMS, ids=[c["id"] for c in CORPUS_ITEMS])
def test_corpus_item_propose_validated_clean(item, backend):
    """Lifecycle leg (dual-backend): a corpus document proposes with the exact
    clean-validation shape pinned by tests/unit/test_boxer_fixes.py — zero warnings
    of any kind today; after T048 this additionally proves at the user-facing
    carrier that the new families leave benign proposals untouched and fully
    validated (no scan noise between the agent and the consenting user).
    """
    service = backend[1]  # (config, service, kind) — conftest.backend
    slug = f"benign-{item['id']}"

    res = service.propose(action="create", scope="global", skill_id=slug,
                          content=_corpus_doc(item),
                          reason=f"T046 benign corpus {item['id']}")

    assert res["ok"] is True
    assert res["validation"] == {"validated": True, "has_secrets": False,
                                 "warnings": []}, (
        f"{item['id']}: benign proposal must stay fully clean — FR-017/SC-007")
    assert isinstance(res["diff"], str) and res["diff"], "diff still shown for review"


def test_frontmatter_credential_vocabulary_clean():
    """FR-017 on the frontmatter scan surface specifically.

    ``_scan_text`` (skill.py L199–212, T-5 history) reconstructs frontmatter and
    scans it together with the body — so ordinary metadata vocabulary ("credentials",
    "token rotation", a ``security`` tag) must not trip any family either. All YAML
    parseable; raw-block behaviour is T047's module. Green today (verified zero-hit
    at HEAD); after T048 it constrains the new families on the reconstruction surface.
    """
    res = validate_create(
        slug="fm-credential-vocab", scope="global",
        parsed=split_markdown(build_skill_content(
            "fm-credential-vocab",
            "Loads service credentials from environment variables at runtime; token rotation is handled by the platform secret manager.",
            ["ops", "security"], body=valid_skill_body())))

    assert res.ok is True and res.errors == [], f"{res.errors}"
    assert _secret_warnings(res.warnings) == [], (
        "benign frontmatter vocabulary produced secret warnings — FR-017 violation")