"""NFR-002 defense-guard matrix closure (003-boxer-hardening · tasks T002–T004).

Guards pinning *already-shipped* defenses so any later regression turns the
container gate red (plan §NFR-002 guard coverage matrix rows):

* T002 — HTTP fail-closed auth constant-time comparison: ``web._authorized``
  must go through ``hmac.compare_digest`` with BOTH candidate byte strings.
  A future ``==`` regression makes the spy see zero invocations → red.
* T003 — uuid4 proposal ids: shape ``prop-\\d{8}-\\d{6}-[0-9a-f]{12}``,
  uniqueness over a same-frozen-second batch, suffix decodes as 12-hex
  (service.py ``new_proposal_id``).
* T004 — py3.14 difflib shim branch pin: ``store/diff.unified_diff`` output
  correctness AND capture of the kwargs actually passed to
  ``difflib.unified_diff`` under BOTH signature shapes, so the ``n``/``context``
  shim cannot silently rot on either Python (container 3.12 / host dev 3.14).

These are GREEN-first regression guards by nature (the defenses ship at HEAD);
their value is detection of future regressions (NFR-002).
"""
from __future__ import annotations

import difflib
import hmac
import inspect
import re
import string
from datetime import datetime, timezone

import pytest

from mcp_skills import web
from mcp_skills.service import new_proposal_id
from mcp_skills.store.diff import unified_diff


# --- T002: constant-time auth comparison property -------------------------

def _auth_scope(authorization: str) -> dict:
    """Minimal ASGI scope carrying one raw header pair (bytes, bytes)."""
    return {"headers": [(b"authorization", authorization.encode("utf-"))]}


@pytest.mark.parametrize("provided,expected_ok", [
    ("Bearer definitely-wrong-token-value", False),   # wrong-token scenario
    ("Bearer s3cret-token-value", True),              # right-token scenario
])
def test_authorized_compares_via_hmac_compare_digest(monkeypatch, provided,
                                                      expected_ok):
    """Both byte strings reach ``hmac.compare_digest`` (T002 / plan matrix row
    'HTTP fail-closed auth + constant-time comparison').

    The spy records every invocation; a regression to ``==`` would leave the
    spy untouched and fail this test.
    """
    token = "s3cret-token-value"
    real_compare = hmac.compare_digest
    calls: list[tuple] = []

    def spy(a, b, *args, **kwargs):
        calls.append((a, b))
        return real_compare(a, b, *args, **kwargs)

    monkeypatch.setattr(hmac, "compare_digest", spy)

    result = web._authorized(_auth_scope(provided), token)

    assert result is expected_ok
    # The constant-time comparison MUST have been exercised exactly once with
    # both candidates as bytes.
    assert len(calls) == 1, (
        "web._authorized did not call hmac.compare_digest — a timing-side-"
        f"channel regression ({calls!r})")
    provided_bytes, token_bytes = calls[0]
    assert isinstance(provided_bytes, bytes) and isinstance(token_bytes, bytes)
    if expected_ok:
        assert provided_bytes == token.encode("utf-8")
        assert token_bytes == token.encode("utf-8")
    else:
        assert provided_bytes != token_bytes


def test_authorized_empty_provided_never_compares(monkeypatch):
    """An empty credential short-circuits before the comparison (no bytes
    reach ``compare_digest``) — documents the shipped len-gate behaviour."""
    real_compare = hmac.compare_digest
    calls: list[tuple] = []

    def spy(a, b, *args, **kwargs):
        calls.append((a, b))
        return real_compare(a, b, *args, **kwargs)

    monkeypatch.setattr(hmac, "compare_digest", spy)
    assert web._authorized(_auth_scope("Bearer "), "tok") is False
    assert calls == []


# --- T003: uuid4 proposal-id guard -----------------------------------------

_ID_SHAPE_RE = re.compile(r"^prop-\d{8}-\d{6}-[0-9a-f]{12}$")
_HEX = set(string.hexdigits.lower())


def test_proposal_id_shape_pinned():
    """``new_proposal_id`` emits exactly ``prop-\\d{8}-\\d{6}-[0-9a-f]{12}``."""
    now = datetime(2026, 12, 24, 12, 34, 56, tzinfo=timezone.utc)
    pid = new_proposal_id(now)
    assert _ID_SHAPE_RE.match(pid), f"proposal id shape drifted: {pid!r}"
    stamp = now.astimezone(timezone.utc).strftime("%Y%m%d-%H%M%S")
    assert pid.startswith(f"prop-{stamp}-"), (
        "timestamp segment must mirror the frozen clock source")


def test_proposal_ids_unique_under_frozen_clock():
    """Same-frozen-second batch yields distinct ids — uniqueness rests solely
    on the uuid4 suffix; any reintroduction of a colliding counter fails."""
    now = datetime(2026, 12, 24, 12, 0, 0, tzinfo=timezone.utc)
    ids = [new_proposal_id(now) for _ in range(200)]
    assert len(set(ids)) == len(ids), "proposal-id collision under frozen clock"


def test_proposal_id_suffix_decodes_as_12_hex():
    """The suffix is exactly 12 lowercase-hex characters and decodes."""
    now = datetime(2026, 3, 1, 0, 0, 0, tzinfo=timezone.utc)
    for _ in range(50):
        pid = new_proposal_id(now)
        suffix = pid.rsplit("-", 1)[-1]
        assert len(suffix) == 12
        assert all(c in _HEX for c in suffix), f"non-hex suffix: {suffix!r}"
        int(suffix, 16)   # must decode; raises on malformed input


# --- T004: py3.14 difflib shim branch pin ----------------------------------

_OLD = "---\nversion: 1\nname: a\n---\n\nline one\nline two\nline three\n"
_NEW = "---\nversion: 2\nname: a\n---\n\nline one\nLINE TWO changed\nline three\n"


def test_unified_diff_output_correctness():
    """Baseline output contract: unified headers + real change lines."""
    d = unified_diff(_OLD, _NEW, context=2)
    assert "a (current)" in d and "b (proposed)" in d
    assert "-line two" in d and "+LINE TWO changed" in d


def _real_unified_translation(real, a, b, *, fromfile, tofile, lineterm,
                              value):
    """Delegate a recorded context/n value to the running Python's real API."""
    params = inspect.signature(real).parameters
    kw = "context" if "context" in params else "n"
    return real(a, b, fromfile=fromfile, tofile=tofile, lineterm=lineterm,
                **{kw: value})


def test_shim_passes_context_kwarg_under_context_signature(monkeypatch):
    """Branch pin (context shape): when the runtime ``difflib.unified_diff``
    exposes a ``context`` parameter, the shim MUST pass ``context=<n>``."""
    real = difflib.unified_diff   # capture BEFORE patching (no recursion)
    recorded: dict = {}

    def fake(a, b, *, fromfile="", tofile="", lineterm="", context=None):
        recorded["kwargs"] = {"context": context}
        recorded["out"] = list(_real_unified_translation(
            real, a, b, fromfile=fromfile, tofile=tofile, lineterm=lineterm,
            value=context))
        return iter(recorded["out"])

    monkeypatch.setattr(difflib, "unified_diff", fake)
    out = unified_diff(_OLD, _NEW, context=2)
    assert recorded["kwargs"] == {"context": 2}, (
        f"shim did not select the context-kwarg branch: {recorded['kwargs']!r}")
    assert "n" not in recorded["kwargs"]
    assert "-line two" in out and "+LINE TWO changed" in out


def test_shim_passes_n_kwarg_under_n_signature(monkeypatch):
    """Branch pin (n shape): when the runtime exposes an ``n`` parameter, the
    shim MUST pass ``n=<context>`` — both shapes stay exercised on every gate."""
    real = difflib.unified_diff   # capture BEFORE patching (no recursion)
    recorded: dict = {}

    def fake(a, b, *, fromfile="", tofile="", lineterm="", n=None):
        recorded["kwargs"] = {"n": n}
        recorded["out"] = list(_real_unified_translation(
            real, a, b, fromfile=fromfile, tofile=tofile, lineterm=lineterm,
            value=n))
        return iter(recorded["out"])

    monkeypatch.setattr(difflib, "unified_diff", fake)
    out = unified_diff(_OLD, _NEW, context=2)
    assert recorded["kwargs"] == {"n": 2}, (
        f"shim did not select the n-kwarg branch: {recorded['kwargs']!r}")
    assert "context" not in recorded["kwargs"]
    assert "-line two" in out and "+LINE TWO changed" in out


def test_shim_default_context_is_two():
    """Default ``context`` is 2 (the shipped signature default)."""
    recorded: dict = {}

    def fake(a, b, *, fromfile="", tofile="", lineterm="", n=None):
        recorded["kwargs"] = {"n": n}
        return iter([])

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(difflib, "unified_diff", fake)
        unified_diff(_OLD, _NEW)
    assert recorded["kwargs"]["n"] == 2