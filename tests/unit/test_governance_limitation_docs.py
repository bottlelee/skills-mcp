"""T051 — FR-020 governance-limitation / FR-019 upgrade-note doc-surface audit (US7).

Provenance
----------
* tasks.md T051 (US7): "README.md + docs/design.md MUST explicitly state BOTH
  governance limitations instead of implementing server-side enforcement this
  batch: (a) apply-time user consent is a client-side convention the server
  cannot verify over shared-token HTTP; (b) a shared bearer token provides no
  per-client attribution — audit session/reason fields are caller-self-reported.
  Also assert the FR-019 upgrade note presence". 出处: spec FR-020/US7-s3; plan
  D-07/D-12 doc surfaces + coverage-map FR-020 row ("grep-style doc audit test
  over enumerated surfaces"); contracts/error-and-config-contracts.md §4 items
  3–4; quickstart §9 checklist bullet.
* spec US7-s3 (verbatim): "both limitations are stated explicitly: apply consent is a client-side convention the server cannot verify; shared bearer tokens provide no per-client attribution in audit records."
* contracts/error-and-config-contracts.md §4 item 3 (fragment): "(a) apply-time user consent is a client-side convention the server cannot verify over shared-token HTTP; (b) a shared bearer token provides no per-client attribution (audit session/reason fields are caller-self-reported)." — and the enumerated surfaces "README/design state both".
* contracts/error-and-config-contracts.md §4 item 4 (fragment): "previous network-exposed deployments (incl. container center-mode via port mapping / `make run`) require explicit `MCP_SKILLS_HTTP_HOST` after this change" — FR-019 upgrade note; the Makefile-comment half is T053's duty, explicitly NOT asserted here (dispatch scope).
* spec FR-020: "Operator-facing documentation (README/design docs) MUST explicitly state both governance limitations instead of implementing server-side enforcement this batch".

Design notes
------------
* What is pinned are the SEMANTIC claims, not T053's prose: each leg requires a
  claim-specific token family co-occurring (within one paragraph-scale window)
  with its qualifier family. The alternations accept any faithful wording of
  the obligations (EN + zh-TW/zh-CN); T053 owns the sentence craft.
* Anti-vacuity analysis against HEAD text — each leg is a DESIGNED RED at HEAD,
  and near-miss fragments that must NOT satisfy it: README's two-phase flow
  section ("explicit user consent → apply" + "client-side tool-approval gate")
  asserts client gating but never server non-verifiability, so limitation (a)
  requires the explicit unverifiable/convention-limitation family; design.md
  F8m「同意硬攔截（client tool approval）」and its §5.1/risks rows likewise
  describe client-side enforcement without stating that the server CANNOT
  verify it — same reason limitation (a) is red there. Bearer-token mentions
  (README env table + HTTP routing lines; design.md §4.5 auth bullets + §8 row)
  say nothing about attribution, so limitation (b)'s negation/self-report
  families are absent from every enumerated surface at HEAD. The
  MCP_SKILLS_HTTP_HOST knob literal (A8-frozen name — asserted verbatim, no
  re-derivation) appears nowhere in README.md or docs/design.md at HEAD, so the
  FR-019 upgrade-note leg cannot pass vacuously on either surface.
* Per-surface skip-with-reason for absent surfaces: the delivery image ships
  only the Dockerfile COPY set (pyproject.toml / README.md / src/ / templates/ /
  tests/ / vendor/) — ``docs/`` is NOT in it, so design.md legs skip with a
  reason naming that condition inside the container while README legs stay
  active and RED (T022/T050 precedent: never silent-pass). The composition gap
  itself (in-image gate cannot audit docs/ drift) is routed follow-up territory
  per T022's record; Dockerfile is NOT modified here.
* Not parametrized over conftest ``backend``: static product-file audits of
  single instances, no store behaviour touched — same adjudication as the
  T022/T025 doc legs (NFR-004 dual-backend rule governs behaviour tests).
* Naming-collision check per task text: this module is distinct from the
  pre-existing ``test_fr020_notifications*`` / ``test_fr020_notify.py`` files,
  which belong to an unrelated earlier feature numbering (verified present and
  untouched at authoring time).
* C-0 citation rule NOT engaged: this module discusses no lifecycle §5 retention
  semantics and invokes no GC.

Status: RED-first — designed reds until T053 lands the doc statements ("RED
until T053 lands"), thereafter a permanent gate member (doc drift turns the
delivery red). Green-from-arrival legs declared individually: surface-integrity
leg + pattern-teeth leg below.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

# The enumerated surfaces per contract §4 item 3 ("README/design state both") —
# T053's own duty text assigns the upgrade note to README.md and both limitation
# statements + upgrade note to docs/design.md operator sections; this audit
# therefore requires all three claims on BOTH enumerated surfaces.
SURFACES = {
    "README.md": "README governance surface",
    "docs/design.md": "design.md governance surface",
}


def _require_surface(rel: str, what: str) -> None:
    """Skip-with-reason when an audit surface file is not shipped here.

    The delivery image (Dockerfile COPY set: pyproject.toml / README.md / src/
    / templates/ / tests/ / vendor/) does NOT include ``docs/``, so the
    design.md legs are enforceable inside the container only after the image
    composition gap is routed-fixed; a reason-carrying skip keeps the gate
    honest instead of silently passing (T022/T050 precedent)."""
    if not (REPO / rel).exists():
        pytest.skip(
            f"{what}: {rel} not present in this environment (delivery image ships only "
            "the Dockerfile COPY set — docs/ absent in-container); leg active on host "
            "checkout — composition gap routed as follow-up per T022 precedent, see "
            "module docstring")


def _text(rel: str) -> str:
    return (REPO / rel).read_text(encoding="utf-8")


# --------------------------------------------------------------------------- #
# Semantic token families. Each limitation is pinned as a CO-OCCURRENCE of its  #
# subject family with its qualifier family inside one paragraph-scale window —  #
# loose enough for T053's reasonable wording, strict enough that removing the   #
# claim removes the match (HEAD non-vacuity analysis in the module docstring).  #
# --------------------------------------------------------------------------- #

_CO_OCCUR_GAP = 300  # characters; ~2–3 sentences — one claim's natural span


def _cooccurs(text: str, pat_a: re.Pattern, pat_b: re.Pattern,
              gap: int = _CO_OCCUR_GAP) -> bool:
    """True iff some match of *pat_a* has a match of *pat_b* within ±*gap* chars."""
    b_spans = [(m.start(), m.end()) for m in pat_b.finditer(text)]
    for m in pat_a.finditer(text):
        lo, hi = max(0, m.start() - gap), min(len(text), m.end() + gap)
        if any(lo <= s and e <= hi for s, e in b_spans):
            return True
    return False


# Limitation (a): apply-time consent is a client-side convention the server cannot verify.
_CONSENT = re.compile(
    r"(?i)(?:apply[-\s]?time|two[-\s]phase)[^.\n]{0,80}(?:user\s+)?consent"
    r"|explicit user consent|(?:user|human)[-\s](?:approval|consent)"
    r"|用戶同意|用户同意|使用者(?:的)?同意|明確同意|明确同意")
_SERVER_UNVERIFIABLE = re.compile(
    r"(?i)(?:can ?not|cannot|can't|unable to|no way (?:to|for))[^.\n]{0,80}verif\w+"
    r"|un[-\s]?verifiable[^.\n]{0,60}(?:by the server|server[- ]side)"
    r"|(?:server|server[- ]side)[^.\n]{0,60}(?:cannot|can't|unable to)[^.\n]{0,40}(?:verif|confirm|check)\w*"
    r"|client-side convention|client side convention"
    r"|(?:无法|無法)(?:被|由)?[^。\n]{0,24}(?:验证|驗證|核实|核實)"
    r"|server(?:端)?[^。\n]{0,16}(?:无法验证|無法驗證|不能验证|无法确认|無法確認)")

# Limitation (b) half 1: shared bearer token provides no per-client attribution.
_SHARED_TOKEN = re.compile(
    r"(?i)shared[^.\n]{0,80}token|bearer(?:[-\s]auth)?[^.\n]{0,60}(?:token|credential)"
    r"|single (?:shared )?token|同一(?:個|个)?(?:bearer\s+)?(?:token|令牌)|共用[^。\n]{0,12}(?:token|令牌)")
_NO_ATTRIBUTION = re.compile(
    r"(?i)no per[-\s]client attribution|does not (?:provide )?(?:per[-\s]client|client[-\s]level) attribution"
    r"|cannot be attributed to (?:a |an |the )?(?:individual |specific )?client"
    r"|server cannot (?:tell|identify|distinguish)[^.\n]{0,40}client"
    r"|(?:无法|無法)(?:提供)?[^。\n]{0,16}(?:逐(?:用戶|用户) |按客户端 |区分客户端 )?(?:歸因|归因)"
    r"|per[-\s]client (?:attribution|identification)[^.\n]{0,48}(?:absent|none|not provided)")

# Limitation (b) half 2: audit session/reason fields are caller-self-reported.
_AUDIT_FIELDS = re.compile(r"(?i)\bsession\b|\breason\b|session/reason")
_SELF_REPORTED = re.compile(
    r"(?i)self[-\s]?report\w*|caller[-\s](?:supplied|provided|reported|furnished)"
    r"|自報|自行(?:回報|填报|填寫)|由呼叫端[^。\n]{0,16}提供|调用方[^。\n]{0,16}(?:填写|提供)")

# FR-019 upgrade note: knob literal is A8-frozen — asserted verbatim, no re-derivation.
_HTTP_HOST_KNOB = re.compile(r"MCP_SKILLS_HTTP_HOST")
_UPGRADE_CONTEXT = re.compile(
    r"(?i)upgrad\w*|升級|升级"
    r"|(?:previous|existing|prior)[^.\n]{0,60}(?:deployment|install|server)"
    r"|既有(?:部署|安裝|安装)|先前(?:部署|版本)"
    r"|network[-\s]?(?:exposed|facing)|(?:previously|former\w*)[^.\n]{0,40}(?:exposed|reachable)"
    r"|對外(?:暴露|連線)|对外(?:暴露|连接)|port[- ]mapped")


def _has_limitation_a(text: str) -> bool:
    """Apply-time consent stated as client-side/unverifiable by the server."""
    return _cooccurs(text, _CONSENT, _SERVER_UNVERIFIABLE)


def _has_limitation_b(text: str) -> bool:
    """Shared-token no-attribution OR audit session/reason caller-self-reported."""
    half1 = _cooccurs(text, _SHARED_TOKEN, _NO_ATTRIBUTION)
    half2 = _cooccurs(text, _AUDIT_FIELDS, _SELF_REPORTED, gap=160)
    return half1 or half2


def _has_fr019_upgrade_note(text: str) -> bool:
    """MCP_SKILLS_HTTP_HOST named in an upgrade / previous-exposure context."""
    return _cooccurs(text, _HTTP_HOST_KNOB, _UPGRADE_CONTEXT)


_CLAIMS = {
    "a": (_has_limitation_a,
          "FR-020 governance limitation (a): apply-time user consent must be stated as a "
          "client-side convention the server cannot verify over shared-token HTTP"),
    "b": (_has_limitation_b,
          "FR-020 governance limitation (b): a shared bearer token provides no per-client "
          "attribution — audit session/reason fields are caller-self-reported"),
    "fr019": (_has_fr019_upgrade_note,
              "FR-019 upgrade note: previous network-exposed deployments require explicit "
              "`MCP_SKILLS_HTTP_HOST` after this change (default-bind flips to loopback)"),
}


def _assert_claim(rel: str, what: str, claim_key: str) -> None:
    _require_surface(rel, what)
    check, description = _CLAIMS[claim_key]
    found = check(_text(rel))
    assert found, (
        f"{rel} lacks the {description} — "
        "contracts/error-and-config-contracts.md §4 items 3–4 (enumerated surfaces); spec "
        "FR-020/US7-s3 / FR-019. The statement does not exist at HEAD by design: T053 lands "
        f"it on {rel}. If still red after T053, the shipped wording drifted out of the "
        "semantic alternatives pinned here — adjust the DOC (satisfy the claim), never this "
        "assertion.")


# --------------------------------------------------------------------------- #
# Integrity leg — GREEN-first, permanent: catches a broken audit environment.  #
# --------------------------------------------------------------------------- #

def test_enumerated_doc_surfaces_present_in_this_environment():
    present = [rel for rel in SURFACES if (REPO / rel).exists()]
    assert present, (
        "neither enumerated governance surface (README.md, docs/design.md) is present — "
        "audit integrity broken; refuse to pass vacuously")


# --------------------------------------------------------------------------- #
# Enumerated surface 1 — README.md                                             #
# --------------------------------------------------------------------------- #

def test_readme_states_governance_limitation_a_consent_unverifiable_server_side():
    _assert_claim("README.md", SURFACES["README.md"], "a")


def test_readme_states_governance_limitation_b_shared_token_no_attribution():
    _assert_claim("README.md", SURFACES["README.md"], "b")


def test_readme_states_fr019_upgrade_note_explicit_http_host():
    _assert_claim("README.md", SURFACES["README.md"], "fr019")


# --------------------------------------------------------------------------- #
# Enumerated surface 2 — docs/design.md (skip-with-reason inside the image)    #
# --------------------------------------------------------------------------- #

def test_design_doc_states_governance_limitation_a_consent_unverifiable_server_side():
    _assert_claim("docs/design.md", SURFACES["docs/design.md"], "a")


def test_design_doc_states_governance_limitation_b_shared_token_no_attribution():
    _assert_claim("docs/design.md", SURFACES["docs/design.md"], "b")


def test_design_doc_states_fr019_upgrade_note_explicit_http_host():
    _assert_claim("docs/design.md", SURFACES["docs/design.md"], "fr019")


# --------------------------------------------------------------------------- #
# Teeth leg — GREEN-first, permanent: proves the pinned patterns are neither   #
# vacuous (HEAD-adjacent near-miss fragments must NOT match) nor over-pinned   #
# (faithful paraphrases of the T053 obligations MUST match).                   #
# --------------------------------------------------------------------------- #

def test_claim_patterns_have_teeth_against_negative_and_positive_samples():
    # Negatives: HEAD's actual near-miss fragments — client-gating and Bearer-token prose
    # that states NO governance limitation must not satisfy any leg (the designed-red core).
    negative_a = (
        "Every mutation goes through **propose → show the full diff → explicit user consent "
        "→ apply**. The server never edits skills/ directly, and `apply_skill_change` is "
        "the client-side tool-approval gate.\n"
        "### 5.1 同意強制：client tool approval（決策 1）\n"
        "| F8m | 同意硬攔截（client tool approval） | `apply_skill_change` 在 client 端配置為必須用戶批准 |")
    negative_b = (
        "| `MCP_SKILLS_HTTP_TOKEN` | unset | optional Bearer token |\n"
        "POST /sse,/messages/ → SDK SSE transport (Bearer if MCP_SKILLS_HTTP_TOKEN set)\n"
        "- 可選認證：`MCP_SKILLS_HTTP_TOKEN` 設置後，`/sse` 與 `/mcp`（含 `/messages/`）要求 "
        "`Authorization: Bearer <token>`；**`GET /health` 免認證**")
    negative_fr019 = (
        "| `MCP_SKILLS_HTTP_PORT` | `9527` | HTTP listen port |\n"
        "# HTTP — center deployment; serves /sse + /mcp + /health on 0.0.0.0:9527")

    for claim_key, negative in (("a", negative_a), ("b", negative_b),
                                ("fr019", negative_fr019)):
        check = _CLAIMS[claim_key][0]
        assert not check(negative), (
            f"pattern family '{claim_key}' is VACUOUS: a HEAD-adjacent near-miss fragment "
            "that states no governance limitation matched it — the leg could pass without "
            "T053 landing")

    # Positives: faithful paraphrases in both surfaces' languages must match each leg.
    positive_a = [
        "Apply-time user consent is a client-side convention; over shared-token HTTP the "
        "server cannot verify that any human actually reviewed the diff before apply was called.",
        "The two-phase flow's explicit user consent step is enforced by the client only — "
        "the server has no way to verify it happened, because every HTTP caller shares one token.",
        "用戶同意属客户端约定（client-side convention）；在共用 token 的 HTTP 部署下，server 端无法验证 apply 前是否确有用户确认。",
    ]
    positive_b = [
        "A single shared bearer token provides no per-client attribution: the server cannot "
        "tell which client issued a call, so audit session/reason fields are caller-self-reported.",
        "HTTP auth uses one optional Bearer token; it does not provide per-client attribution — "
        "recorded session and reason values are supplied by the caller itself.",
        "中心部署共用同一個 Bearer token，無法提供逐用戶歸因；審計記錄的 session 與 reason 欄位由呼叫端自行填寫。",
    ]
    positive_fr019 = [
        "Upgrade note: previous network-exposed deployments (including container center-mode "
        "via port mapping / `make run`) now require explicit MCP_SKILLS_HTTP_HOST, because the "
        "default bind flips to loopback.",
        "既有部署若曾對外暴露（port-mapped 容器），升級後必須顯式設置 MCP_SKILLS_HTTP_HOST 才会继续监听该地址。",
    ]
    for sample in positive_a:
        assert _CLAIMS["a"][0](sample), f"over-pinned limitation (a): faithful paraphrase did not match: {sample!r}"
    for sample in positive_b:
        assert _CLAIMS["b"][0](sample), f"over-pinned limitation (b): faithful paraphrase did not match: {sample!r}"
    for sample in positive_fr019:
        assert _CLAIMS["fr019"][0](sample), f"over-pinned FR-019 note: faithful paraphrase did not match: {sample!r}"