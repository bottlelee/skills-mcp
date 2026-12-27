"""T022 — retention doc-surface grep-style audit (FR-007 / SC-003-s3, US2).

Provenance
----------
* tasks.md T022 (US2): "assert no retention mismatch survives on the enumerated
  surfaces … and complete the inventory by re-grepping
  ``\"never pruned|30 days|14 days`` across product surfaces".
  出处: spec FR-007 / SC-003-s3 (US2 acceptance #3); contracts/
  error-and-config-contracts.md §4 items 1–2; plan D-12 surface list +
  coverage-map FR-007 row ("grep-style audit test"); frozen v2.0 C coverage
  duty (enumerated surfaces re-grep).
* spec US2 acceptance #3: any surface describing audit/proposal retention MUST
  accurately state that retention is knob-controlled and defaults to unlimited —
  no "never pruned"/"pruned after N days" mismatch survives.
* Contract §4 item 1 enumerates the surfaces at HEAD: ``service.py`` comments
  claiming "never pruned" (L31–34 region, L92–98 docstring), README.md env
  table (~L123/L127) + retention prose, docs/design.md §8 tables (~L543–547),
  lazy-expiry paragraph (~L168 — align to shipped GC-marking semantics per
  FR-009), review-log B5 row (~L742); "tasks must re-grep … to complete the
  inventory". Line numbers drift as code lands; locators below anchor on
  symbols/headings instead of pinned line numbers.

Inventory completed by the mandated re-grep (at HEAD 5c2f45e, recorded here per
the enumerated-surface discipline — hits beyond the contract enumeration JOIN
the assertion set rather than being dropped):

* literal ``never pruned|30 days|14 days`` across product surfaces: ONLY the
  two service.py permanence claims (L37 comment above ``META_MAX_BYTES``,
  L100 ``_enforce_meta`` docstring) — both enumerated defect sites. The ASCII
  pattern cannot see the zh docs, so the sweep was completed with (a) CJK
  fixed-day/permanence patterns and (b) a full ``KEEP_DAYS`` knob-name sweep
  over every product surface outside src/specs:
* CJK-completed fixed-day claims: docs/design.md lazy-expiry bullet 「默認 14」,
  review-log B5 row 「默認 14」, §8 table default cell ``14``, and L493
  unqualified audit-permanence claim「審計鏈（proposal 永久保存 …）」; README env-
  table PROPOSAL_KEEP_DAYS default cell ``14`` (+ no AUDIT row, no 0=unlimited
  semantics — under-documentation noted for T024); docs/project-intro.html
  「终态提案保留 14 天」bullet + retention-card table cell + **HTML env-var table
  row (default ``14``, found by the knob-name sweep — markdown-only patterns miss
  it)** + unqualified audit-permanence claims (「提案文件永久保留 …」「审计链永久
  存在」).
* ``MCP_SKILLS_ARCHIVE_KEEP_DAYS`` rows (design §3.10/§8/F4, intro cards) are
  deliberately OUT of the stale set: that knob's default 180 is frozen by this
  feature and its prose matches shipped behavior; assertions key on
  AUDIT|PROPOSAL knob names only.
* Zero stale hits in the other docs/*.md files (draft/idea/research/
  speckit-workflow), Makefile, Dockerfile, pyproject.toml or config.py comments
  (verified by grep at authoring time). Falsification check: a sandbox rehearsal
  of faithful T024-style rewrites flips this module green (8/8) — the assertion
  set is satisfiable, not over-pinned.

Design notes
------------
* Assertion families mirror contract §4: (N) mismatch patterns absent from the
  enumerated surfaces — fixed-day default claims and "never pruned"-class
  permanence statements (US2-s3 prohibition list); (P) the aligned statements
  themselves present where the contract pins quotable semantics — the positive-
  retention deviation declaration (§4 item 2: ships with the knob docs) and a
  defaults-to-unlimited statement on each retention surface. Positive-leg
  regexes accept any faithful wording of those obligations (alternations across
  EN/zh-TW/zh-CN); they pin *semantics*, not phrasing, so T024 owns the prose.
* The audit-permanence qualified-context check runs over the docs only, NOT
  all of ``src/``: knob-conditional statements such as base.py's "(0 = keep
  forever)" and the ``gc_expired_audit`` docstring region (T025 State-B
  territory) legitimately discuss pruning windows, so a blanket phrase ban
  there would collide with accurate text. service.py gets the outright English
  ban because its two claims are themselves enumerated defects to rewrite.
* C-0 citation rule: retention knobs gate *pruning only*. Wherever this file
  or downstream docs relate the knobs to expired-marking, the RQ-1 qualifier
  holds verbatim — "the early return gates retention-based pruning only; the
  FR-009 expired-marking duty (§2/§6) applies regardless of retention knobs".
* Not parametrized over conftest ``backend``: this audits static product files,
  which are single instances with no backend-dependent behaviour (the NFR-004
  dual-backend rule governs behaviour tests; nothing here touches a store).
* Gate membership across environments: the delivery image ships only the
  Dockerfile COPY set (pyproject/README/src/templates/tests/vendor) — ``docs/``
  and the build manifests are absent inside it. Per-surface legs therefore run
  over whatever surfaces ship in the current environment, with reason-carrying
  skips where a surface file is absent (T050 skip-with-reason precedent, never
  silent-pass): README + service.py legs stay active even inside the image; the
  design.md / project-intro.html legs enforce fully on host checkouts. The
  composition gap itself is routed to the orchestrator as a follow-up note.

Status: RED-first — expected to fail until the T023 default flip + T024 doc/
comment alignment land ("RED until T024 lands"), after which it flips GREEN and
stays a permanent gate member (doc drift turns the delivery red, plan §Testing
strategy item 6).
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def _require_surface(rel: str, what: str) -> None:
    """Skip-with-reason when an audit surface file is not shipped here.

    The delivery image (Dockerfile COPY set: pyproject/README/src/templates/
    tests/vendor) does NOT include ``docs/``, Makefile or the Dockerfile itself,
    so doc-surface legs are enforceable inside the container only for README +
    src; design.md / project-intro.html legs run on host checkouts. A reason-
    carrying skip keeps the gate honest instead of silently passing (T050
    platform-skip precedent: skip-with-reason, never silent-pass). The image-
    composition gap — the delivery-image gate cannot audit ``docs/`` drift — is
    routed to the orchestrator as a follow-up observation; fixing it means
    touching the Dockerfile COPY set, which is outside T022's allowed surface.
    """
    if not (REPO / rel).exists():
        pytest.skip(
            f"{what}: {rel} not present in this environment (delivery image ships only "
            "the Dockerfile COPY set); leg active on host checkout — composition gap "
            "routed as follow-up, see module docstring")

# --- mismatch-pattern set (the US2-s3 prohibition list + re-grep obligation) --
# Bodies are flag-free; combined form carries global flags once at the front
# (Python rejects inline global flags appearing mid-alternative).
STALE_NEVER_PRUNED = r"never\s+prun"                           # "never pruned/prune/pruning" claims
STALE_EN_DAYS = r"\b(?:30|14)\s+days?\b"                       # "pruned after 30 days"-style claims
STALE_CJK_DEFAULT = r"(?:默認|默认)\s*`?(?:30|14)"               # 「默認 14」-style fixed-day default claims
STALE_CJK_DAYS = r"(?<![0-9])(?:30|14)\s*[天]"                  # 「保留 14 天」 (lookbehind: never match inside e.g. 180)

# Table rows documenting a retention knob whose Default cell still shows the
# pre-flip fixed value — both markdown pipe tables (README env table / design.md
# §8) and HTML <td> cells (project-intro.html env table). After T023 these must
# read 0/unlimited, so 14/30 in such a cell is stale. ARCHIVE rows are deliberately
# NOT matched: MCP_SKILLS_ARCHIVE_KEEP_DAYS default 180 is frozen by this feature.
_KNOB = r"(?:AUDIT|PROPOSAL)_KEEP_DAYS"
STALE_KNOB_TABLE_CELL = re.compile(r"(?im)^\|[^|\n]*" + _KNOB + r"[^|\n]*\|\s*`?(?:30|14)`?\s*\|")
STALE_HTML_KNOB_CELL = re.compile(_KNOB + r"[^\n]{0,80}>\s*(?:30|14)\s*<", re.I)

STALE_COMBINED = re.compile("(?im)" + "|".join([
    STALE_NEVER_PRUNED, STALE_EN_DAYS, STALE_CJK_DEFAULT, STALE_CJK_DAYS,
    r"^\|[^|\n]*" + _KNOB + r"[^|\n]*\|\s*`?(?:30|14)`?\s*\|",
    _KNOB + r"[^\n]{0,80}>\s*(?:30|14)\s*<",
]))

# Audit/permanence claim that must carry a knob qualifier (FR-007: retention is
# knob-controlled; an unqualified "audit chain lives forever" hides the knob).
AUDIT_PERMANENCE = re.compile(r"(?:審計|审计|audit)[^。<\n]{0,200}(?:永久|forever)")
PERMANENCE_QUALIFIER = re.compile(
    r"(?i)(?:默認|默认|default|unlimited|不限|knob|調控|调控|"
    r"偏離|偏离|deviat|principle\s+ii|constitut|宪法|憲法|explicit|明確|明确|正值)"
)

# Deviation declaration (contract §4 item 2 / lifecycle §5): setting a positive
# retention value knowingly deviates from Constitution Principle II's permanent-
# retention guarantee. Either word order allowed; window stops at sentence end.
_DEV_REF = r"(?:principle\s+ii|permanent[-\s]?retention|永久[性]?保證|永久性保证|永久保留|原則二|原则二)"
DEVIATION_DECLARATION = re.compile(
    rf"(?is)(?:deviat\w*|偏離|偏离)[^.\n。；]{{0,240}}{_DEV_REF}"
    rf"|{_DEV_REF}[^.\n。；]{{0,240}}(?:deviat\w*|偏離|偏离)"
)

# Retention surfaces must state the defaults-to-unlimited semantics.
UNLIMITED_TOKEN = re.compile(r"(?:unlimited|不限)", re.I)


def _text(rel: str) -> str:
    return (REPO / rel).read_text(encoding="utf-8")


def _lineof(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _hits(text: str, pattern: re.Pattern | str) -> list[tuple[int, str]]:
    """All matches of *pattern* in *text* as (line number, matched snippet).

    String patterns are compiled case-insensitively (every caller audits
    retention wording; the CJK alternatives are flag-neutral)."""
    pat = pattern if isinstance(pattern, re.Pattern) else re.compile(pattern, re.IGNORECASE)
    return [(_lineof(text, m.start()), m.group(0)) for m in pat.finditer(text)]


def _section_before_next_h2(text: str, heading_re: str, what: str) -> str:
    """Slice from a ``##`` heading up to (excluding) the next top-level heading."""
    m = re.search(heading_re, text)
    assert m, f"audit anchor missing: {what} ({heading_re!r}) — surface renamed or removed?"
    rest = text[m.end():]
    nxt = re.search(r"(?m)^##\s", rest)
    return text[: m.end() + (nxt.start() if nxt else len(rest))]


# --------------------------------------------------------------------------- #
# Enumerated surface 1/2 — service.py "never pruned" claims                    #
# (contract §4 item 1: comment L31–34 region + docstring L92–98 at plan time;  #
# anchored on symbols because line numbers drift)                              #
# --------------------------------------------------------------------------- #

def test_service_py_retention_claims_corrected():
    text = _text("src/mcp_skills/service.py")
    # Integrity anchors: the two enumerated claim sites must still exist as code.
    assert re.search(r"(?m)^META_MAX_BYTES\s*=", text), "anchor META_MAX_BYTES gone — audit target moved?"
    assert "def _enforce_meta" in text, "anchor _enforce_meta gone — audit target moved?"

    violations = (
        [(f"L{l}", s) for l, s in _hits(text, STALE_NEVER_PRUNED)]
        + [(_lineof(text, m.start()), m.group(0))
           for m in re.finditer(r"(?i)(?:audit|runs)[^.\n]{0,80}\b(?:30|14)\s+days?\b", text)]
    )
    assert not violations, (
        "service.py still carries a pre-alignment retention claim — FR-007 requires the "
        "enumerated comment/docstring regions to state knob-controlled, defaults-to-unlimited "
        f"semantics. Offending sites: {violations}"
    )


# --------------------------------------------------------------------------- #
# Enumerated surface 3 — README.md env table + retention prose                 #
# --------------------------------------------------------------------------- #

def test_readme_retention_surfaces_accurate():
    _require_surface("README.md", "README retention surface")
    readme = _text("README.md")
    section = _section_before_next_h2(
        readme, r"(?m)^##\s*Environment variables\s*$", "README env-var section")

    # N-leg: no retention-knob row may still document the pre-flip fixed default.
    stale_rows = [(f"README.md:{l}", s) for l, s in _hits(readme, STALE_KNOB_TABLE_CELL)]
    assert not stale_rows, (
        "README env table still pins a fixed-day retention default — after the T023 flip it "
        f"must read 0/unlimited. Stale rows: {stale_rows}"
    )

    # P-leg A (contract §4 item 2): deviation declaration ships with knob docs.
    assert DEVIATION_DECLARATION.search(section), (
        "README knob documentation lacks the required deviation declaration — positive "
        "retention knowingly deviates from Constitution Principle II's permanent-retention "
        "guarantee and is an explicit operator decision (contract §4 item 2; ships with the "
        "knob docs themselves)"
    )

    # P-leg B (FR-007 / US2-s3): retention semantics stated as defaults-unlimited,
    # on a knob row or in adjacent prose of this section. Inline-in-row follows the
    # existing archive-row precedent ("(`0` = unlimited)").
    knob_rows = [ln for ln in section.splitlines()
                 if re.search(r"MCP_SKILLS_(?:AUDIT|PROPOSAL)_KEEP_DAYS", ln)]
    row_ok = any(UNLIMITED_TOKEN.search(ln) for ln in knob_rows)
    prose_ok = re.search(r"(?i)(?:audit|proposal)[^.\n]{0,140}unlimited", section)
    assert knob_rows and (row_ok or prose_ok), (
        "README does not state that retention is knob-controlled and defaults to unlimited "
        "(FR-007 / US2 acceptance #3). Expected a 0/unlimited marker on the retention-knob "
        f"row(s) or adjacent prose. Knob rows found: {knob_rows!r}"
    )


# --------------------------------------------------------------------------- #
# Enumerated surface 4 — docs/design.md §8 config table                        #
# --------------------------------------------------------------------------- #

def test_design_section8_table_accurate():
    _require_surface("docs/design.md", "design.md §8 retention surface")
    design = _text("docs/design.md")
    section8 = _section_before_next_h2(design, r"(?m)^##\s*8\s*[\.、．]?\s*配置", "design.md §8 配置")

    stale_rows = [(f"design.md:{l}", s) for l, s in _hits(section8, STALE_KNOB_TABLE_CELL)]
    assert not stale_rows, (
        "design.md §8 config table still pins a fixed-day retention default — after the T023 "
        f"flip it must read 0/unlimited. Stale rows: {stale_rows}"
    )

    assert DEVIATION_DECLARATION.search(section8), (
        "design.md §8 knob documentation lacks the required deviation declaration — positive "
        "retention knowingly deviates from Constitution Principle II's permanent-retention "
        "guarantee and is an explicit operator decision (contract §4 item 2)"
    )

    knob_rows = [ln for ln in section8.splitlines()
                 if re.search(r"MCP_SKILLS_(?:AUDIT|PROPOSAL)_KEEP_DAYS", ln)]
    row_ok = any(UNLIMITED_TOKEN.search(ln) for ln in knob_rows)
    prose_ok = re.search(r"(?i)(?:audit|審計|审计|提案|終態|终态)[^。\n]{0,140}(?:不限|unlimited)", section8)
    assert knob_rows and (row_ok or prose_ok), (
        "design.md §8 does not state that retention is knob-controlled and defaults to "
        f"unlimited (FR-007). Knob rows found: {knob_rows!r}"
    )


# --------------------------------------------------------------------------- #
# Enumerated surface 5 — design.md lazy-expiry paragraph (~L168, review B5)    #
# Locator: the unique non-table prose line naming PROPOSAL_KEEP_DAYS before §8 #
# (robust to rewording of the 「過期與清償」 label; fails loudly if ambiguous). #
# --------------------------------------------------------------------------- #

def test_design_lazy_expiry_paragraph_aligned():
    _require_surface("docs/design.md", "design.md lazy-expiry (B5) surface")
    design = _text("docs/design.md")
    pre_s8 = design.split("\n## 8")[0] if "\n## 8" in design else design
    prose_lines = [(i, ln) for i, ln in enumerate(pre_s8.splitlines(), 1)
                   if "MCP_SKILLS_PROPOSAL_KEEP_DAYS" in ln and not ln.lstrip().startswith("|")]
    assert len(prose_lines) == 1, (
        f"expected exactly one non-table prose line naming MCP_SKILLS_PROPOSAL_KEEP_DAYS "
        f"before §8 (the lazy-expiry/B5 paragraph); found {len(prose_lines)} — surface moved?"
    )
    lineno, line = prose_lines[0]

    stale = _hits(line, STALE_CJK_DEFAULT) + _hits(line, STALE_EN_DAYS) + _hits(line, STALE_CJK_DAYS)
    assert not stale, (
        f"design.md:{lineno} lazy-expiry paragraph still states a fixed-day retention default "
        f"— must state knob-controlled semantics after the flip. Stale fragments: {stale}"
    )

    zero_unlimited_ok = bool(re.search(r"(?:unlimited|不限)", line)) or \
        re.search(r"(?:默認|默认)[^。\n]{0,24}(?:`?0`?|零)", line)
    assert zero_unlimited_ok, (
        f"design.md:{lineno} lazy-expiry paragraph does not state the defaults-to-unlimited "
        "semantics (FR-007 / US2-s3). When aligning this paragraph to shipped GC-marking "
        "semantics per FR-009, remember: \"the early return gates retention-based pruning "
        "only; the FR-009 expired-marking duty (§2/§6) applies regardless of retention knobs\"."
    )


# --------------------------------------------------------------------------- #
# Enumerated surface 6 — design.md review-log B5 row (~L742)                   #
# --------------------------------------------------------------------------- #

def test_design_review_log_b5_row_accurate():
    _require_surface("docs/design.md", "design.md review-log B5 surface")
    design = _text("docs/design.md")
    rows = [(i, ln) for i, ln in enumerate(design.splitlines(), 1) if re.match(r"^\|\s*B5\s*\|", ln)]
    assert len(rows) == 1, f"expected exactly one review-log B5 row; found {len(rows)} — table renamed?"
    lineno, line = rows[0]

    stale = _hits(line, STALE_CJK_DEFAULT) + _hits(line, STALE_EN_DAYS) + _hits(line, STALE_CJK_DAYS) \
        + [(f"table-cell", m.group(0)) for m in STALE_KNOB_TABLE_CELL.finditer(line)]
    assert not stale, (
        f"design.md:{lineno} review-log B5 row still states the pre-flip fixed-day default — "
        f"must reflect knob-controlled semantics. Stale fragments: {stale}"
    )

    aligned_ok = bool(re.search(r"(?:不限|unlimited)", line)) \
        or re.search(r"(?:默認|默认)\s*`?0`?", line) \
        or re.search(r"(?i)knob|可調|可调", line)
    assert aligned_ok, (
        f"design.md:{lineno} B5 row does not state knob-controlled/unlimited-default retention "
        "(FR-007; the row is part of every surface describing proposal retention)"
    )


# --------------------------------------------------------------------------- #
# Inventory-completed surface — docs/project-intro.html                        #
# (found by the mandated re-grep sweep; NOT in the contract enumeration, so it #
# joins the assertion set per enumerated-surface discipline)                   #
# --------------------------------------------------------------------------- #

def test_project_intro_retention_surfaces_accurate():
    _require_surface("docs/project-intro.html", "project-intro retention surface")
    intro = _text("docs/project-intro.html")

    stale = ([(f"project-intro.html:{l}", s) for l, s in _hits(intro, STALE_CJK_DAYS)]
             + [(f"project-intro.html:{l}", s) for l, s in _hits(intro, STALE_CJK_DEFAULT)]
             + [(f"project-intro.html:{l}", s) for l, s in _hits(intro, STALE_EN_DAYS)]
             + [(f"project-intro.html:{l}", s) for l, s in _hits(intro, STALE_NEVER_PRUNED)]
             + [(f"project-intro.html:{l}", s) for l, s in _hits(intro, STALE_HTML_KNOB_CELL)])
    assert not stale, (
        "docs/project-intro.html still carries pre-flip retention claims (fixed-day proposal "
        f"retention / permanence statements / knob default cells). Stale fragments: {stale}"
    )

    # P-leg (soft drift protection): somewhere in the file, a retention-knob mention
    # co-occurs with defaults-to-unlimited wording. The exact carrier is T024's prose
    # discretion (env-table cell / card row / bullet); pinning any one structure would
    # over-specify — an earlier per-locus window check was falsified in sandbox by the
    # unrelated 「已终态提案」 directory-tree comment and relaxed to this soft check.
    proximity = re.search(
        r"MCP_SKILLS_(?:AUDIT|PROPOSAL)_KEEP_DAYS[\s\S]{0,200}(?:不限|unlimited)"
        r"|(?:不限|unlimited)[\s\S]{0,200}MCP_SKILLS_(?:AUDIT|PROPOSAL)_KEEP_DAYS",
        intro, re.I)
    assert proximity, (
        "project-intro.html nowhere states the defaults-to-unlimited semantics for a "
        "retention knob within local context (FR-007; inventory-completed surface)"
    )


# --------------------------------------------------------------------------- #
# Cross-surface — unqualified audit-permanence claims (CJK+EN, docs only)      #
# An accurate post-alignment statement always co-carries a qualifier token     #
# (default/knob/explicit/deviation/constitution reference …); an unqualified   #
# 「審計鏈永久存在」-class claim hides the knob and fails FR-007.               #
# --------------------------------------------------------------------------- #

def test_no_unqualified_audit_permanence_claims_in_docs():
    docs_present = [rel for rel in ("README.md", "docs/design.md", "docs/project-intro.html")
                    if (REPO / rel).exists()]
    assert docs_present, \
        "no doc surface present in this environment — audit integrity broken"
    violations: list[str] = []
    for rel in docs_present:  # scan what ships here; absent legs are skip-guarded per-surface above
        text = _text(rel)
        for lineno, raw in enumerate(text.splitlines(), 1):
            stripped = re.sub(r"<[^>]+>", "", raw)  # HTML tags must not hide adjacency
            if AUDIT_PERMANENCE.search(stripped) and not PERMANENCE_QUALIFIER.search(stripped):
                violations.append(f"{rel}:{lineno}: {stripped.strip()[:100]!r}")
    assert not violations, (
        "unqualified audit/permanence-retention claim survives — FR-007 requires every such "
        "statement to be knob-qualified (retention defaults to unlimited; positive values are "
        f"an explicit operator decision). Offending lines: {violations}"
    )


# --------------------------------------------------------------------------- #
# Codified re-grep obligation — combined stale-pattern sweep over ALL product  #
# surfaces (contract §4 item 1: tasks must re-grep to complete the inventory). #
# This is the permanent drift gate: any reintroduction of a fixed-day or       #
# "never pruned" retention claim anywhere on these surfaces turns it red.      #
# Scope rationale: docs enumerated + inventory-completed files, service.py     #
# (enumerated defect file), build/dep manifests for completeness. Other        #
# src modules are deliberately NOT phrase-banned — GC docstrings legitimately  #
# discuss knob-conditional pruning windows (base.py "(0 = keep forever)",      #
# T025 State-B docstring territory); service.py's claims are outright bans     #
# because they are themselves enumerated defects.                              #
# --------------------------------------------------------------------------- #

def test_global_regrep_no_stale_patterns_on_product_surfaces():
    scan_files = [
        "README.md",
        "docs/design.md",
        "docs/project-intro.html",
        "src/mcp_skills/service.py",
        "Makefile",
        "Dockerfile",
        "pyproject.toml",
    ]
    violations: list[tuple[str, str]] = []
    present = [rel for rel in scan_files if (REPO / rel).exists()]
    assert present, "no product surface file present — audit integrity broken"
    # In the delivery image this is typically README.md + service.py + pyproject.toml
    # only (docs/Makefile/Dockerfile are not in the COPY set — see _require_surface);
    # the scan stays honest over whatever ships, and host checkouts get full coverage.
    for rel in present:
        text = (REPO / rel).read_text(encoding="utf-8")
        violations.extend((f"{rel}:{l}", s) for l, s in _hits(text, STALE_COMBINED))

    assert not violations, (
        "stale retention wording survives on product surfaces — the re-grep inventory gate "
        "(contract §4 item 1) requires zero hits of the fixed-day / \"never pruned\" pattern "
        f"family after T023+T024 alignment. Offending sites: {violations}"
    )