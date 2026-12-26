"""HTTP transport ASGI dispatch layer (design §4.5 / review E1).

A single ASGI app routes:

    GET  /health      -> JSON health check (no auth, container HEALTHCHECK)
    /sse + /messages/ -> SDK SSE transport
    /mcp              -> SDK Streamable HTTP transport
    else              -> 404

Only the Streamable HTTP sub-app has a background lifespan
(``session_manager.run()``); the SSE transport creates sessions per request and
needs none. The dispatcher therefore owns a single lifespan that enters the
session manager, and forwards no Starlette sub-app lifespan (they are driven as
plain ASGI callables for HTTP requests only).
"""
from __future__ import annotations

import hmac
import ipaddress
import json
import os
import socket
import sys

from uvicorn import Config, Server


async def _send_json(send, payload: dict, status: int = 200) -> None:
    body = json.dumps(payload).encode("utf-8")
    await send({
        "type": "http.response.start",
        "status": status,
        "headers": [
            [b"content-type", b"application/json"],
            [b"content-length", str(len(body)).encode("ascii")],
        ],
    })
    await send({"type": "http.response.body", "body": body})


async def _not_found(send) -> None:
    await _send_json(send, {"detail": "not found"}, status=404)


def _allow_no_auth() -> bool:
    """Opt-in to run HTTP with no bearer token (default: NOT allowed).

    The secure default is fail-closed: an HTTP deployment with no
    ``MCP_SKILLS_HTTP_TOKEN`` must not serve. Set ``MCP_SKILLS_ALLOW_NO_AUTH=1``
    only for local testing. ``/health`` stays unauthenticated regardless (the
    container HEALTHCHECK cannot present a Bearer header).
    """
    return os.environ.get("MCP_SKILLS_ALLOW_NO_AUTH", "").strip().lower() in {
        "1", "true", "yes", "on"}


def build_app(server) -> object:
    """Return the root ASGI app for the given FastMCP ``server``."""
    settings = server.settings
    sse_path = getattr(settings, "sse_path", "/sse")
    message_path = getattr(settings, "message_path", "/messages/")
    mcp_path = getattr(settings, "streamable_http_path", "/mcp")
    token = _config_token()

    # Fail-closed auth gate (boxer HIGH): with no token configured, refuse to
    # build a serving app instead of opening the whole tool surface to anyone
    # who can reach the port. The gate below is therefore only reached when a
    # token IS set (enforced) or the operator explicitly opted out.
    if not token and not _allow_no_auth():
        raise ValueError(
            "MCP_SKILLS_HTTP_TOKEN is required for HTTP mode "
            "(set MCP_SKILLS_ALLOW_NO_AUTH=1 to run unauthenticated, "
            "e.g. for local testing)")

    # Materialise both sub-apps (also creates the streamable session manager).
    sse_app = server.sse_app()
    streamable_app = server.streamable_http_app()
    session_manager = server.session_manager

    async def asgi(scope, receive, send):
        if scope["type"] == "lifespan":
            await _lifespan(session_manager, receive, send)
            return
        if scope["type"] != "http":
            return

        path = scope.get("path", "")
        if path == "/health":
            await _send_json(send, {"status": "ok"})
            return
        if token and not _authorized(scope, token):
            await _send_json(send, {"detail": "unauthorized"}, status=401)
            return
        if path == mcp_path or path.startswith(mcp_path + "?"):
            await streamable_app(scope, receive, send)
            return
        if path == sse_path or path.startswith(sse_path + "?") \
                or path.startswith(message_path):
            await sse_app(scope, receive, send)
            return
        await _not_found(send)

    return asgi


async def _lifespan(session_manager, receive, send):
    """Drive the streamable session manager across the ASGI lifespan handshake.

    ``session_manager.run()`` is an async-generator context manager that creates
    the task group serving every request; wrapping it in ``async with`` keeps
    that task group active for the whole app lifetime. We ``await receive()`` for
    ``lifespan.startup`` before entering, send ``lifespan.startup.complete``,
    then suspend on ``await receive()`` for ``lifespan.shutdown`` (the app serves
    requests while suspended here), and finally send
    ``lifespan.shutdown.complete``.

    Message types match uvicorn's ASGI lifespan protocol (not the shorter
    ``lifespan.start*`` names): sending the wrong type trips uvicorn's send
    assertion and tears down startup.
    """
    msg = await receive()                      # lifespan.startup
    assert msg["type"] == "lifespan.startup", msg
    async with session_manager.run():
        await send({"type": "lifespan.startup.complete"})
        msg = await receive()                  # lifespan.shutdown
        assert msg["type"] == "lifespan.shutdown", msg
    await send({"type": "lifespan.shutdown.complete"})


def _config_token() -> str | None:
    tok = os.environ.get("MCP_SKILLS_HTTP_TOKEN")
    return tok or None


def _authorized(scope: dict, token: str) -> bool:
    headers = _decode_headers(scope.get("headers"))
    auth = headers.get("authorization")
    if not auth:
        return False
    # accept "Bearer <token>" or raw token
    if auth.startswith("Bearer "):
        provided = auth[len("Bearer "):].strip()
    else:
        provided = auth.strip()
    # T-11 / T-3b: constant-time compare (avoids a timing side-channel on the
    # shared secret). Scope isolation itself is the tenant boundary — the
    # service layer's _require_scope rejects any scope other than the enabled
    # global/project scopes, so a valid token opens only those.
    return len(provided) > 0 and hmac.compare_digest(
        provided.encode("utf-8"), token.encode("utf-8"))


def _decode_headers(raw) -> dict:
    out = {}
    if not raw:
        return out
    for k, v in raw:
        if isinstance(k, bytes):
            k = k.decode()
        if isinstance(v, bytes):
            v = v.decode()
        out[k.lower()] = v
    return out


def _make_listen_socket(family, address: str, port: int) -> socket.socket:
    """Create + bind + listen one TCP socket (the tests/_e2eutil.py shape).

    Returns the pre-bound LISTENING socket; on any bind failure the half-built
    socket is closed and the ``OSError`` re-raised — callers decide whether that
    is fatal (explicit host / mandatory IPv4) or a skip-with-note (optional IPv6).
    """
    sock = socket.socket(family, socket.SOCK_STREAM)
    try:
        if _is_v6_family(family) and hasattr(socket, "IPV6_V6ONLY"):
            # One address family per socket, always. A dual-stack listener
            # (``::`` with V6ONLY=0) would also accept IPv4 traffic — research R11
            # excludes that widening for the loopback default as non-loopback, and
            # explicit values get exactly the family the operator named.
            sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        sock.bind((address, port))
        sock.listen(64)
    except OSError:
        sock.close()
        raise
    return sock


def _is_v6_family(family) -> bool:
    v6 = getattr(socket, "AF_INET6", None)  # absent on platforms without IPv6
    return v6 is not None and family == v6


def _default_loopback_sockets(port: int) -> list[socket.socket]:
    """FR-019 default: loopback-only, BOTH families (dual-stack where available).

    ``127.0.0.1`` is the mandatory listener — failing to bind it fails startup
    loudly (no silent fallback anywhere in D-07). Where the platform provides no
    usable IPv6 loopback, the ``::1`` listener is SKIPPED WITH A NAMED NOTE and
    serving continues on v4 only — that skip is a platform condition, never an
    error, and never a silent pass (the note goes to stderr/log).
    """
    sockets: list[socket.socket] = [
        _make_listen_socket(socket.AF_INET, "127.0.0.1", port)]
    if not hasattr(socket, "AF_INET6"):
        print("mcp-skills http: platform provides no AF_INET6 support — serving "
              "127.0.0.1 only (IPv6 loopback listener skipped)", file=sys.stderr)
        return sockets
    try:
        sockets.append(_make_listen_socket(socket.AF_INET6, "::1", port))
    except OSError as exc:
        print(f"mcp-skills http: skipping IPv6 loopback (::1) listener ({exc!r}) — "
              f"platform provides no usable IPv6 loopback; serving 127.0.0.1 only",
              file=sys.stderr)
    return sockets


def _explicit_host_sockets(host: str, port: int) -> list[socket.socket]:
    """A7/§3.1 row 2: strict startup validation of an explicit bind host.

    ``ipaddress``-based parse (either IP family valid) THEN bind probe on exactly
    that address — the successful construction IS the probe, so a validated value
    can never reach serving unbound. The server binds THERE exclusively: nothing
    widens back toward loopback or wildcard. An invalid/unbindable value fails
    startup with a clear error naming the knob and the offending value; no silent
    fallback, no listener left up.
    """
    try:
        addr = ipaddress.ip_address(host)
    except ValueError as exc:
        raise SystemExit(
            f"invalid MCP_SKILLS_HTTP_HOST={host!r} ({exc}): startup refused — the value "
            f"must be a single valid IPv4 or IPv6 address; unset it for the loopback-only "
            f"default (127.0.0.1 + ::1). No silent fallback.") from None
    if isinstance(addr, ipaddress.IPv6Address) and not hasattr(socket, "AF_INET6"):
        raise SystemExit(
            f"invalid MCP_SKILLS_HTTP_HOST={host!r}: this platform provides no AF_INET6 "
            f"support, so the IPv6 address cannot be bound. No silent fallback.")
    family = socket.AF_INET if isinstance(addr, ipaddress.IPv4Address) \
        else socket.AF_INET6
    try:
        sock = _make_listen_socket(family, str(addr), port)
    except OSError as exc:
        raise SystemExit(
            f"MCP_SKILLS_HTTP_HOST={host!r} could not bind ({exc}): startup refused — the "
            f"address parsed but is not usable on this platform/port. No silent fallback; "
            f"no listener left up.") from exc
    return [sock]


def build_bind_sockets(port: int, host: str | None = None) -> list[socket.socket]:
    """Build the PRE-BOUND listening sockets ``run_http`` serves (D-07 / FR-019).

    ``host is None`` ⇒ loopback-only default covering BOTH families — pre-bound
    sockets for ``127.0.0.1`` AND ``::1`` (IPv6 skipped where the platform provides
    none, see :func:`_default_loopback_sockets`). Otherwise strict A7 validation of
    the explicit value (:func:`_explicit_host_sockets`): valid either-family ⇒ bind
    there exclusively; invalid ⇒ startup fails with a clear error.

    ONE uvicorn ``Server.serve(sockets=[...])`` serves the whole list, so the
    single lifespan/session-manager stays intact (the tests/_e2eutil.py pattern;
    API verified for this codebase in research R11). Extracted out of ``run_http``
    as a testable pure-ish helper per plan D-07.
    """
    if host is None:
        return _default_loopback_sockets(port)
    return _explicit_host_sockets(host, port)


def _format_bound(sock: socket.socket, port: int) -> str:
    addr = sock.getsockname()[0]
    if _is_v6_family(sock.family):
        return f"[{addr}]:{port}"
    return f"{addr}:{port}"


def run_http(server, host: str | None = None, port: int | None = None) -> None:
    """Serve the FastMCP ``server`` over HTTP (FR-019/A7 bind semantics; D-07).

    Bind resolution order: explicit ``host`` argument > ``MCP_SKILLS_HTTP_HOST``
    env knob > loopback-only default (pre-bound ``127.0.0.1`` + ``::1`` sockets,
    IPv6 skipped where the platform provides none). Construction and validation
    live in :func:`build_bind_sockets`; invalid explicit values fail startup with
    a clear error — no silent fallback. Auth semantics are FROZEN per
    FR-019/Edge L156: ``build_app``'s bearer-token/fail-closed gate below is
    untouched, and unauthenticated ``GET /health`` remains for the container
    HEALTHCHECK. The pre-bound sockets go to ONE uvicorn Server via
    ``serve(sockets=[...])`` so the single lifespan/session-manager stays intact.
    """
    if port is None:
        port = int(os.environ.get("MCP_SKILLS_HTTP_PORT", "9527"))
    if host is None:
        host = os.environ.get("MCP_SKILLS_HTTP_HOST")  # still None ⇒ loopback default
    sockets = build_bind_sockets(port, host)
    bound = ", ".join(_format_bound(s, port) for s in sockets)
    print(f"mcp-skills http: bound {bound}", file=sys.stderr)
    try:
        app = build_app(server)  # fail-closed token gate (frozen); raises pre-serve
    except BaseException:
        for sock in sockets:
            sock.close()
        raise
    primary_host = sockets[0].getsockname()[0]  # log-facing only; uvicorn binds the sockets
    config = Config(app, host=primary_host, port=port, log_level="info",
                    lifespan="on")
    server_obj = Server(config)

    async def _serve() -> None:
        await server_obj.serve(sockets=sockets)

    import anyio
    anyio.run(_serve)
