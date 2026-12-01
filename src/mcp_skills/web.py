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

import json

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


def build_app(server) -> object:
    """Return the root ASGI app for the given FastMCP ``server``."""
    settings = server.settings
    sse_path = getattr(settings, "sse_path", "/sse")
    message_path = getattr(settings, "message_path", "/messages/")
    mcp_path = getattr(settings, "streamable_http_path", "/mcp")
    token = _config_token()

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
    import os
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
    return provided == token and len(provided) > 0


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


def run_http(server, host: str = "0.0.0.0", port: int | None = None) -> None:
    import os
    if port is None:
        port = int(os.environ.get("MCP_SKILLS_HTTP_PORT", "9527"))
    app = build_app(server)
    config = Config(app, host=host, port=port, log_level="info",
                    lifespan="on")
    server_obj = Server(config)
    import anyio
    anyio.run(server_obj.serve)
