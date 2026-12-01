"""Unified-diff generation for proposals (design §4.3 / §5)."""
from __future__ import annotations

import difflib
import inspect


def unified_diff(old: str, new: str, *, context: int = 2) -> str:
    """Return a unified diff between two skill.md texts.

    ``old`` is the canonical current content, ``new`` the canonical proposed
    content (design §3.9). Frontmatter ``version`` / ``updated`` lines are
    expected to differ and are part of the diff.
    """
    old_lines = old.splitlines(keepends=True)
    new_lines = new.splitlines(keepends=True)
    sig = inspect.signature(difflib.unified_diff)
    # Python 3.14 renamed the ``context`` keyword to ``n``; support both.
    kw = {"n": context} if "n" in sig.parameters else {"context": context}
    diff = difflib.unified_diff(
        old_lines,
        new_lines,
        fromfile="a (current)",
        tofile="b (proposed)",
        lineterm="",
        **kw,
    )
    return "".join(diff)
