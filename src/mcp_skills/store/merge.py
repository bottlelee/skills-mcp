"""Similarity evidence for dedupe / merge suggestions (design §4.4).

The server produces *structured evidence* only; the agent (the "LLM" in this
loop) judges and proposes merges to the user. No LLM API is called here.

Scoring is a weighted combination of:
  * tag overlap (Jaccard)
  * ``## `` section-header overlap (Jaccard)
  * name token similarity (difflib ratio + prefix test)
  * description keyword overlap (Jaccard on tokens)

The combined score maps to a ``relation``: ``duplicate`` / ``subcase`` /
``related``. Thresholds are module constants so tests can pin expectations
(review C2). ``subcase`` (one-directional containment) is heuristic, not a
quality guarantee.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from difflib import SequenceMatcher

from .skill import ParsedSkill, split_markdown

# --- thresholds (review C2: pinned by fixtures) ---------------------------
REL_DUP_MIN = 0.75     # combined score >= this -> duplicate
REL_SUBCASE_NAME_MIN = 0.6   # name ratio for subcase containment
REL_RELATED_MIN = 0.40       # combined score >= this -> related
MAX_CANDIDATES = 5

_HEADER_RE = re.compile(r"(?m)^##\s+(.+?)\s*$")
_TOKEN_RE = re.compile(r"[a-z0-9]+", re.IGNORECASE)


def section_headers(text: str) -> set[str]:
    return {h.strip().lower() for h in _HEADER_RE.findall(text)}


def tokens(text: str) -> set[str]:
    return set(_TOKEN_RE.findall(text or ""))


def jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 0.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def name_ratio(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def is_prefix_like(a: str, b: str) -> bool:
    """True when one name is a prefix/substring of the other (subcase hint)."""
    a, b = a.lower(), b.lower()
    return a in b or b in a


@dataclass
class MergeCandidate:
    scope: str
    name: str
    relation: str          # duplicate | subcase | related
    evidence: str
    suggestion: str


def _relation_for(score: float, contained: bool) -> tuple[str, str, str]:
    """Return (relation, evidence_template_key, suggestion)."""
    if score >= REL_DUP_MIN:
        return (
            "duplicate",
            "high tag/section/description overlap",
            "不新建；改 update 既有 skill「{name}」，把差異補进去",
        )
    if contained and score >= REL_SUBCASE_NAME_MIN:
        return (
            "subcase",
            f"name containment + {score:.2f} overlap",
            "新內容像是「{name}」的細分支；改 update 既有 skill "
            "(歸入「常見陷阱 / 例外處理」或既有章節)",
        )
    if score >= REL_RELATED_MIN:
        return (
            "related",
            f"partial overlap ({score:.2f})",
            "注意「{name}」與新 skill 的邊界；可在彼此 description 互相區分",
        )
    return ("", "", "")


def compute_merge_candidates(
    parsed: ParsedSkill,
    existing: list[dict],
) -> list[MergeCandidate]:
    """Score ``existing`` skills against a proposed skill.

    ``existing`` items are dicts with at least ``scope``, ``name``,
    ``description``, ``tags`` (and optionally ``body``). Returns ranked
    candidates with relation >= ``related``, capped at MAX_CANDIDATES.
    """
    fm = parsed.frontmatter
    body = parsed.body
    new_tags = tokens(", ".join(fm.get("tags") or []))
    new_headers = section_headers(body)
    new_desc_tokens = tokens(fm.get("description") or "")
    new_name = str(fm.get("name") or "")

    scored: list[tuple[float, MergeCandidate]] = []
    for ex in existing:
        ex_name = str(ex.get("name", ""))
        if ex_name == new_name:
            continue
        ex_tags = tokens(", ".join(str(t) for t in (ex.get("tags") or [])))
        ex_headers = section_headers(ex.get("body") or "")
        ex_desc_tokens = tokens(ex.get("description") or "")

        tag_score = jaccard(new_tags, ex_tags)
        header_score = jaccard(new_headers, ex_headers)
        desc_score = jaccard(new_desc_tokens, ex_desc_tokens)
        nratio = name_ratio(new_name, ex_name)
        contained = is_prefix_like(new_name, ex_name)

        # weighted combined score, normalised to ~[0,1]
        score = (0.30 * tag_score + 0.20 * header_score
                 + 0.20 * desc_score + 0.30 * nratio)

        rel, evidence_tmpl, suggestion_tmpl = _relation_for(score, contained)
        if not rel:
            continue

        evidence = (
            f"tags {tag_score:.2f} · headers {header_score:.2f} · "
            f"description {desc_score:.2f} · name {nratio:.2f}"
        )
        suggestion = suggestion_tmpl.format(name=ex_name)
        scored.append((score, MergeCandidate(
            scope=ex.get("scope", ""),
            name=ex_name,
            relation=rel,
            evidence=evidence,
            suggestion=suggestion,
        )))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in scored[:MAX_CANDIDATES]]
