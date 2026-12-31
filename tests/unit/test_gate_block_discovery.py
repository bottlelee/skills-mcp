"""T24/F4 — gate block-discovery off-by-one pin (additive file, r088 A5).

Why a NEW file: ``tests/unit/test_gate_parser.py`` is the T013 corpus —
the frozen executable spec ``gate.py`` conforms to WITHOUT editing (its
module docstring pins that discipline). The T24/F4 dimension (adjacent
gate-json blocks — no separator line between a closing fence and the next
opening fence) was never in the corpus; pinning it here keeps the corpus
byte-frozen.

Defect (r086 boxer-accept, triage-log T24/F4): ``_discover_blocks``
resumed the scan at ``j + 1`` after a closed block, then the loop-tail
``i += 1`` advanced PAST that line — so the line immediately following a
closing fence was never examined for an opening fence. Two adjacent
blocks were therefore misclassified NON_TERMINAL_BLOCK instead of
MULTIPLE_BLOCKS (routing safe — both fail closed — but the reason-code
precision FR-014 promises was broken). Fix: ``continue`` after
``i = j + 1`` — the line right after the close fence IS the next scan
line.

Normative sources: gate-verdict-contract.md §2 rule 1 (L18–L21): 0 blocks
⇒ MISSING_BLOCK; ≥2 ⇒ MULTIPLE_BLOCKS (no block parsed, neither declared
value surfaces); exactly one with substantive trailing content ⇒
NON_TERMINAL_BLOCK. Triage: triage-log.md T24/F4 (MEDIUM — reason-code
precision; single-line remediation).
"""
from __future__ import annotations

import json

from mcp_skills.workflow.gate import parse_gate

FENCE = "```gate-json"


def _verdict_block(gate="PASS", blocking=0, findings=None):
    """One well-formed fenced gate-json block (opening + body + closing)."""
    body = json.dumps({"gate": gate, "blocking": blocking,
                       "findings": findings if findings is not None else []})
    return f"{FENCE}\n{body}\n```"


def test_two_adjacent_blocks_are_multiple_blocks_t24_f4():
    """T24/F4: two gate-json blocks with NO separator line between the
    first's closing fence and the second's opening fence ⇒ BOTH blocks
    discovered ⇒ MULTIPLE_BLOCKS.

    Pre-fix: the off-by-one skipped the line after the first closing
    fence — the second block was never discovered, and the single
    discovered block's "substantive content follows" check then
    misclassified NON_TERMINAL_BLOCK. Post-fix: MULTIPLE_BLOCKS, and
    (contract §2 L20) NEITHER block's declared values surface.
    """
    text = f"{_verdict_block()}\n{_verdict_block('FAIL', 0)}\n"
    r = parse_gate(text)
    assert r["valid"] is False
    assert r["reason_code"] == "MULTIPLE_BLOCKS"
    # structural ambiguity: no declared value is echoed as trusted
    assert r["gate"] is None
    assert r["blocking"] is None


def test_three_adjacent_blocks_count_three_t24_f4():
    """T24/F4: three adjacent blocks ⇒ the discovery scan walks EVERY
    block — the count named in the reason is 3.

    Pre-fix: blocks 1 and 3 were discovered (block 2 was skipped by the
    off-by-one) — the reason said "Found 2". This count leg is the
    discriminating assertion for the three-adjacent scenario.
    """
    text = f"{_verdict_block()}\n{_verdict_block()}\n{_verdict_block()}\n"
    r = parse_gate(text)
    assert r["valid"] is False
    assert r["reason_code"] == "MULTIPLE_BLOCKS"
    assert "Found 3" in r["reason"]


def test_prose_separated_blocks_still_multiple_blocks_t24_f4():
    """T24/F4 regression leg: the corpus family-2 shape (blocks separated
    by interim prose — ``test_multiple_blocks_never_parsed_leniently``)
    is unaffected by the fix — still MULTIPLE_BLOCKS.
    """
    b = json.dumps({"gate": "PASS", "blocking": 0, "findings": []})
    text = f"{FENCE}\n{b}\n```\n\ninterim prose\n\n{FENCE}\n{b}\n```\n"
    r = parse_gate(text)
    assert r["valid"] is False
    assert r["reason_code"] == "MULTIPLE_BLOCKS"


def test_single_block_still_parses_normally_t24_f4():
    """T24/F4 regression leg: a lone terminal block still parses to a
    valid verdict — the fix changes ONLY the adjacent-block scan resume.
    """
    r = parse_gate(f"# report\n\n{_verdict_block()}\n")
    assert r["valid"] is True
    assert r["gate"] == "PASS"
    assert r["blocking"] == 0
    assert r["findings"] == []