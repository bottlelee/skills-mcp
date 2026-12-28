#!/usr/bin/env python3
"""check_text.py — content QA: dumps every slide's text (visible + notes) and flags
simplified-only characters that leaked into the Traditional-Chinese copy.

Usage:
    /home/haibinl/Workspaces/mcp-skills-repo/.venv/bin/python tools/check_text.py ../mcp-skills-intro.pptx
Exit code 1 if any simplified hit in VISIBLE slide text (notes are listed but not counted).

List is vetted: every glyph below has a different traditional counterpart and does NOT
appear in legitimate traditional usage (e.g. 准/台/里 deliberately EXCLUDED — they are
valid traditional glyphs such as 批准, 來去嘅台, 里程).
"""
import sys

from pptx import Presentation

SIMPLIFIED = set(
    "业种变关单证记录复验检测请签图纸墙层阶决时问说对过还进运边达违远连载输转轮轻红绿蓝"
    "线级构样码盘帐账数类标们个为谢吗员误写军农华会经点应当统无来亿双发"
)

def walk(shapes):
    for sh in shapes:
        if sh.shape_type == 6:  # group
            yield from walk(sh.shapes)
            continue
        if sh.has_text_frame:
            for p in sh.text_frame.paragraphs:
                t = "".join(r.text for r in p.runs)
                if t.strip():
                    yield t
        if getattr(sh, "has_table", False) and sh.has_table:
            for row in sh.table.rows:
                for c in row.cells:
                    if c.text.strip():
                        yield c.text

def main(path):
    prs = Presentation(path)
    hits = 0
    for i, slide in enumerate(prs.slides, 1):
        print(f"--- Slide {i} ---")
        for t in walk(slide.shapes):
            bad = sorted({ch for ch in t if ch in SIMPLIFIED})
            if bad:
                hits += len(bad)
                print(t + "   ⚠ 簡體:" + "".join(bad))
            else:
                print(t)
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame.text.strip():
            n = slide.notes_slide.notes_text_frame.text.strip()
            nb = sorted({ch for ch in n if ch in SIMPLIFIED})
            print(f"[notes]{' ⚠' + ''.join(nb) if nb else ''} {n}")
    print(f"\n=== VISIBLE simplified-char hits: {hits} ===")
    return 1 if hits else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))