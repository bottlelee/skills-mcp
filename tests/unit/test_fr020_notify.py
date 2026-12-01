"""T052 — unit tests for the FR-020 notification helper ``_notify_resources``.

These pin the *server-layer* behaviour: given a successful tool ``CallToolResult``
carrying ``changed_uris``, emit ``notifications/resources/updated`` for each URI
through the live request context's session. They also pin the safety rails: a
notification must never raise, and must be a no-op outside a request or when
there is nothing to notify (error / non-write results).
"""
from __future__ import annotations

import asyncio
import json

from mcp.types import CallToolResult, TextContent

from mcp_skills.server import _notify_resources


class _FakeSession:
    def __init__(self):
        self.sent = []

    async def send_resource_updated(self, uri):
        self.sent.append(str(uri))


class _RequestContext:
    def __init__(self, session):
        self._session = session

    @property
    def session(self):
        return self._session


class _LiveContext:
    """A Context with a live request context carrying a fake session."""

    def __init__(self):
        self._session = _FakeSession()
        self.request_context = _RequestContext(self._session)

    @property
    def session(self):
        return self._session


class _DetachedContext:
    """A Context with no live request context (a direct unit call)."""

    def __init__(self):
        self._raised = False

    @property
    def request_context(self):
        # Mirror FastMCP's real guard: raising outside a request.
        raise ValueError("Context is not available outside of a request")


def _result(body):
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps(body))],
        isError=False,
    )


def _run(context, result):
    return asyncio.run(_notify_resources(context, result))


def test_emits_all_changed_uris():
    ctx = _LiveContext()
    uris = ["skills://index", "skills://skill/global/svc",
            "skills://proposal/prop-1"]
    _run(ctx, _result({"changed_uris": uris}))
    assert ctx.session.sent == uris


def test_no_op_when_no_changed_uris():
    """A non-write / NO_CHANGE result carries no changed_uris -> no emit."""
    ctx = _LiveContext()
    _run(ctx, _result({"ok": True, "error": "NO_CHANGE"}))
    assert ctx.session.sent == []


def test_no_outside_request():
    """A detached context must not raise (best-effort notification)."""
    ctx = _DetachedContext()
    _run(ctx, _result({"changed_uris": ["skills://index"]}))
    # reached here without raising == success


def test_no_op_when_uri_send_raises():
    """A transport that cannot deliver must not turn the write into a failure."""

    class _FailingSession:
        async def send_resource_updated(self, uri):
            raise RuntimeError("transport down")

    ctx = _LiveContext()
    ctx.request_context = _RequestContext(_FailingSession())
    _run(ctx, _result({"changed_uris": ["skills://index"]}))


def test_handles_non_json_result():
    """Malformed / non-JSON content is treated as 'nothing to notify'."""
    ctx = _LiveContext()
    crash = CallToolResult(
        content=[TextContent(type="text", text="not json")], isError=False)
    _run(ctx, crash)
    assert ctx.session.sent == []
