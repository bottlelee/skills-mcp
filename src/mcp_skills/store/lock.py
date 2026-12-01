"""File locking + atomic writes for the LocalFS backend (design §7).

Two lock scopes:
  * per-skill ``.lock``  — wraps a single skill's read-validate-write
  * scope-level ``.lock`` — wraps index.md rewrite + audit.jsonl append
    (a cross-skill write a per-skill lock cannot cover)

Writes use temp-file + ``os.replace`` so readers never observe a partial file.
"""
from __future__ import annotations

import fcntl
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def file_lock(path: Path):
    """Advisory flock on ``path`` (created if missing)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(path, "a+")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        yield None
    finally:
        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        fh.close()


def atomic_write_text(path: Path, content: str) -> None:
    """Write ``content`` to ``path`` atomically via temp file + rename."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=".partial")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def atomic_append_text(path: Path, content: str) -> None:
    """Append ``content`` to ``path`` (creating it if needed)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(content)


def atomic_write_jsonl_line(path: Path, line: str) -> None:
    atomic_append_text(path, line if line.endswith("\n") else line + "\n")
