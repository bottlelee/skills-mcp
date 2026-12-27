"""T050 — SC-008 HTTP bind-behavior e2e over REAL sockets/uvicorn (FR-019/A7/US7-s2; Edge L156).

RED-first seed suite for D-07/T052. Every clause of SC-008 is asserted against a
real ``python -m mcp_skills http`` subprocess — the operator entrypoint itself —
over real TCP sockets: transport never mocked (Constitution I; the
tests/_e2eutil.py "real server over real ports" discipline, extended here to the
bind layer).

Why a subprocess and not the in-process ``uvicorn_serve`` harness: the surface
under test IS ``run_http``'s bind construction + env-knob handling (D-07 extracts
it into a testable helper; T052 lands the strict validation). An in-process
pre-bound-socket harness would bypass exactly that surface. The full /mcp+/sse
SDK loops remain owned by tests/e2e/test_sse.py and test_streamable_http.py under
the same gate; this module adds the bind-layer truth plus the frozen
auth/health regression legs (incl. one real SDK bearer handshake).

Contract pinned here — contracts/error-and-config-contracts.md §3.1 row 2:
``MCP_SKILLS_HTTP_HOST`` unset ⇒ loopback-only default covering both ``127.0.0.1``
and ``::1`` (dual-stack where available; IPv6 listener skipped when the platform
provides none); set to a valid address = bind there (explicit operator decision);
invalid value = startup fails with a clear error — no silent fallback. Auth
semantics frozen per FR-019/Edge L156: bearer-token behavior unchanged, unauthenticated ``GET /health`` preserved for the container HEALTHCHECK.

RED-first attribution model (against this task's base HEAD): default bind is the
hard-coded ``run_http(host="0.0.0.0")`` wildcard and ``MCP_SKILLS_HTTP_HOST`` is
neither read nor validated ⇒ every SC-008 bind leg below is a DESIGNED RED whose
failure message names T052/D-07 as the landing point; the regression legs (open
/health, bearer gate incl. fail-closed startup refusal) are GREEN-first and must
stay green across D-07.

Skip-with-reason discipline (plan §Testing-strategy item 7 — "never silent-pass"):
the IPv6-loopback trials and every non-loopback negative trial are gated by real
runtime probes; where the platform does not provide the condition, the test SKIPS
WITH A REASON NAMING THE PLATFORM CONDITION. No code path passes vacuously when a
probe is unavailable: negative-trial targets are additionally sanity-probed (a
scratch listener on the target address accepts one real connection first), so a
failed trial can only ever mean "nothing bound there".

INTERPRETATION DISCLOSURE (pre-disclosed, T046-b2 precedent): the negative legs of
the explicit-override tests read §3.1 row 2's "Set to a valid address = bind there"
as EXCLUSIVE — an explicit value binds that address and nothing else (no silent
widening back toward loopback/wildcard). That is also the fail-closed-lineage
reading; if T052 legitimately scopes "binds there" differently, a residual red on
those legs is a contract-reading question for orchestrator triage — not a fixture
defect. The default-config legs and the invalid-host leg carry no such discretion:
their clauses are verbatim in SC-008/A7/§3.1 row 2.
"""
from __future__ import annotations

import asyncio
import os
import socket
import struct
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import httpx
import pytest

try:  # POSIX-only interface enumeration; absent on non-POSIX platforms.
    import fcntl
except ImportError:  # pragma: no cover
    fcntl = None  # type: ignore[assignment]

from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client

from tests._e2eutil import store_env

TOKEN = "t050-bind-e2e-token"
INVALID_HOST_VALUE = "not-an-ip"  # the verbatim quickstart §6 invalid example
TRIALS = 5                        # SC-008 "fails 100% of trials" sample size
STARTUP_OUTCOME_DEADLINE_S = 30.0  # generous serve-or-exit ceiling; healthy paths ≈ 1–2 s


# ---------------------------------------------------------------------------
# Platform probes — the skip-with-reason carriers (never a silent pass)
# ---------------------------------------------------------------------------

def _v6_loopback_unavailable_reason() -> str | None:
    """None when ``::1`` loopback is genuinely usable, else the platform-condition reason."""
    try:
        s = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
    except (AttributeError, OSError) as exc:
        return (f"platform provides no AF_INET6 sockets ({exc!r}) — SC-008's ::1 "
                f"trial requires an IPv6 loopback; skip-with-reason per plan §Testing-strategy item 7")
    try:
        s.bind(("::1", 0))
        port = s.getsockname()[1]
        s.listen(1)
        conn = socket.create_connection(("::1", port), timeout=2.0)
        conn.close()
        return None
    except OSError as exc:
        return (f"IPv6 loopback ::1 unavailable on this platform ({exc!r}) — SC-008's "
                f"::1 connectivity trial requires one; skipping with reason, never silent-pass")
    finally:
        s.close()


def _nonloopback_ipv4() -> str | None:
    """First non-loopback, non-link-local IPv4 address of this host, or None."""
    if fcntl is None:  # pragma: no cover — non-POSIX platform
        return None
    try:
        names = [name for _, name in socket.if_nameindex()]
    except (AttributeError, OSError):
        return None
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        for name in names:
            if name == "lo":
                continue
            try:
                raw = fcntl.ioctl(probe.fileno(), 0x8915,  # SIOCGIFADDR
                                  struct.pack("256s", name[:15].encode()))[20:24]
            except OSError:
                continue  # interface without an IPv4 address (e.g. errno 99)
            addr = socket.inet_ntoa(raw)
            if not addr.startswith("127.") and not addr.startswith("169.254."):
                return addr
    finally:
        probe.close()
    return None


def _address_carries_client_traffic(addr: str) -> bool:
    """Prove a client connection to ``addr`` really works when something listens there."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind((addr, 0))
        port = s.getsockname()[1]
        s.listen(1)
        conn = socket.create_connection((addr, port), timeout=2.0)
        conn.close()
        s.close()
        return True
    except OSError:
        return False


def _no_nonloopback_target_skip() -> None:
    """Shared skip-with-reason for tests needing a non-loopback trial target."""
    addr = _nonloopback_ipv4()
    if addr is None:
        pytest.skip("platform condition: no non-loopback IPv4 interface discoverable on "
                    "this host — SC-008's negative trial has no meaningful target; "
                    "skip-with-reason, never silent-pass")
    if not _address_carries_client_traffic(addr):
        pytest.skip(f"platform condition: non-loopback address {addr} cannot carry a client "
                    f"connection on this host — the negative trial would be vacuous; "
                    f"skip-with-reason, never silent-pass")


# ---------------------------------------------------------------------------
# Server lifecycle — real entrypoint subprocess, isolated tmp store per scenario
# ---------------------------------------------------------------------------

def _free_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]
    finally:
        s.close()


def _server_env(tmp_path, *, token=None, allow_no_auth=False, host=None, port):
    env = os.environ.copy()
    for knob in ("MCP_SKILLS_HTTP_HOST", "MCP_SKILLS_HTTP_TOKEN",
                 "MCP_SKILLS_ALLOW_NO_AUTH"):
        env.pop(knob, None)  # deterministic scenarios: inherit nothing ambient
    env.update(store_env(tmp_path))  # fresh isolated store (tests/_e2eutil.py pattern)
    if token is not None:
        env["MCP_SKILLS_HTTP_TOKEN"] = token
    if allow_no_auth:
        env["MCP_SKILLS_ALLOW_NO_AUTH"] = "1"
    if host is not None:
        env["MCP_SKILLS_HTTP_HOST"] = host
    env["MCP_SKILLS_HTTP_PORT"] = str(port)
    return env


class _Running:
    def __init__(self, proc: subprocess.Popen, port: int, logfile: Path):
        self.proc = proc
        self.port = port
        self.logfile = Path(logfile)

    @property
    def v4_base(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    @property
    def v6_base(self) -> str:
        return f"http://[::1]:{self.port}"


@contextmanager
def _spawn_server(tmp_path, *, log_name="server.log", **env_kwargs):
    """Start the REAL operator entrypoint (``python -m mcp_skills http``).

    Yields a :class:`_Running` handle; on exit the process is terminated (then
    killed if needed) so no server ever outlives its test.
    """
    port = _free_port()
    env = _server_env(tmp_path, port=port, **env_kwargs)
    logfile = Path(tmp_path) / log_name
    with open(logfile, "wb") as logf:
        proc = subprocess.Popen(
            [sys.executable, "-m", "mcp_skills", "http"],
            stdout=logf, stderr=subprocess.STDOUT, env=env, cwd=str(tmp_path))
        try:
            yield _Running(proc, port, logfile)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)


def _log_tail(path, n: int = 40) -> str:
    try:
        lines = Path(path).read_text(errors="replace").splitlines()
    except OSError:
        return "<no log>"
    return "\n".join(lines[-n:]) or "<empty log>"


def _wait_outcome(proc, bases, deadline=STARTUP_OUTCOME_DEADLINE_S):
    """Poll until the process exits OR one of ``bases`` answers /health with 200.

    Returns ``("serving", base)`` | ``("exited", returncode)`` | ``("timeout", None)``.
    Checking exit state first keeps fail-closed/invalid-startup scenarios fast and
    unambiguous; the multi-base list lets one probe serve both bind regimes (a HEAD
    wildcard answers on loopback, a post-T052 explicit-family bind answers on its own
    configured address).
    """
    end = time.monotonic() + deadline
    while time.monotonic() < end:
        if proc.poll() is not None:
            return ("exited", proc.returncode)
        for base in bases:
            try:
                r = httpx.get(f"{base}/health", timeout=1.0)
                if r.status_code == 200:
                    return ("serving", base)
            except httpx.HTTPError:
                pass
        time.sleep(0.1)
    return ("timeout", None)


def _connect_trials(addr: str, port: int, trials: int = TRIALS):
    """Raw TCP connection attempts to ``addr:port``; returns (successes, first_error)."""
    successes = 0
    first_err = None
    for _ in range(trials):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(2.0)
        try:
            s.connect((addr, port))
            successes += 1
        except OSError as exc:
            if first_err is None:
                first_err = f"{type(exc).__name__}: {exc}"
        finally:
            s.close()
    return successes, first_err


def _health_probe(client, base: str) -> tuple[bool, str]:
    """GET ``{base}/health``; returns ``(ok, detail)``.

    Connection-level failures (e.g. ::1 refused under HEAD's AF_INET-only wildcard)
    become a ``detail`` string instead of a raw exception, so every assertion gate
    below fails carrying ITS attribution message in both bind regimes — the designed
    red never degrades into an unattributed transport error.
    """
    try:
        r = client.get(f"{base}/health", timeout=5)
    except httpx.HTTPError as exc:
        return False, f"connection failed: {type(exc).__name__}: {exc}"
    try:
        body = r.json()
    except ValueError:
        body = None
    ok = r.status_code == 200 and body == {"status": "ok"}
    return ok, f"{r.status_code} {r.text!r}"


_INFRA_MSG = ("server lifecycle fault — the subprocess neither served nor exited within "
              "{deadline}s; this is infrastructure noise, not SC-008 bind behavior. Log tail:\n{tail}")


# ---------------------------------------------------------------------------
# SC-008 family, default configuration
# ---------------------------------------------------------------------------

def test_default_config_loopback_ipv4_health_unauthenticated(tmp_path):
    """GREEN-first regression leg — FR-019 ``/health`` freeze; SC-008 loopback clause.

    Default settings must serve unauthenticated ``GET /health`` on 127.0.0.1: the
    container HEALTHCHECK depends on it and D-07 must not touch it. Green at HEAD
    today; T052 keeps it green.
    """
    with _spawn_server(tmp_path, token=TOKEN) as srv:
        outcome = _wait_outcome(srv.proc, [srv.v4_base])
        assert outcome[0] == "serving", (
            "default-config server never became ready on loopback — startup failure is an "
            "infrastructure fault, not SC-008 bind behavior. Log tail:\n" + _log_tail(srv.logfile))
        with httpx.Client() as client:
            ok, detail = _health_probe(client, srv.v4_base)  # no Authorization header at all
            assert ok, (f"unauthenticated GET /health on loopback regressed "
                        f"(FR-019 freeze): {detail}")


def test_default_config_nonloopback_clients_fail_100pct_trials(tmp_path):
    """SC-008 main clause — DESIGNED RED at HEAD.

    Default settings ⇒ a non-loopback client's connection attempts fail 100% of
    trials while loopback keeps serving ``/health`` in the same breath. HEAD binds
    the ``run_http(host="0.0.0.0")`` wildcard, so every trial succeeds today; the
    failure message names T052/D-07 (loopback-only default bind) as landing point.
    """
    addr = _nonloopback_ipv4()
    if addr is None or not _address_carries_client_traffic(addr):
        _no_nonloopback_target_skip()  # re-derives the condition + skips with its named reason

    with _spawn_server(tmp_path, token=TOKEN) as srv:
        outcome = _wait_outcome(srv.proc, [srv.v4_base])
        assert outcome[0] == "serving", (
            "default-config server never became ready — anti-vacuity control impossible; "
            "infrastructure fault, not SC-008 behavior. Log tail:\n" + _log_tail(srv.logfile))
        with httpx.Client() as client:
            ctl_ok, ctl_detail = _health_probe(client, srv.v4_base)
            assert ctl_ok, (
                f"anti-vacuity control failed: loopback /health returned {ctl_detail} "
                f"while negative trials were about to run — the server was not live; "
                f"a trial outcome below would be meaningless")
        successes, first_err = _connect_trials(addr, srv.port)
        assert successes == 0, (
            f"SC-008 violation at default config: {successes}/{TRIALS} non-loopback connection "
            f"attempt(s) to {addr}:{srv.port} SUCCEEDED while loopback served /health in the "
            f"same run. HEAD's run_http still defaults to host='0.0.0.0' (all interfaces) — "
            f"the loopback-only default bind is T052/D-07 territory, not yet landed.")


def test_default_config_ipv6_loopback_health_where_platform_provides_v6(tmp_path):
    """SC-008 ``::1`` clause + FR-019 dual-stack default — DESIGNED RED at HEAD / skip-gated.

    Wherever the platform provides an IPv6 loopback, DEFAULT settings must also serve
    ``::1``; HEAD binds an AF_INET-only wildcard so nothing listens on v6 and this reds
    today (dual-stack pre-bound 127.0.0.1+::1 sockets land at T052/D-07). Where the
    platform provides none, SKIP-WITH-REASON names the condition — never a silent pass
    (plan §Testing-strategy item 7).
    """
    reason = _v6_loopback_unavailable_reason()
    if reason is not None:
        pytest.skip(reason)

    with _spawn_server(tmp_path, token=TOKEN) as srv:
        outcome = _wait_outcome(srv.proc, [srv.v4_base, srv.v6_base])
        assert outcome[0] == "serving", (
            "default-config server never became ready — infrastructure fault. Log tail:\n"
            + _log_tail(srv.logfile))
        with httpx.Client() as client:
            ok, detail = _health_probe(client, srv.v6_base)
            assert ok, (
                f"::1 loopback GET /health failed under DEFAULT config ({detail}) — HEAD "
                f"binds the IPv4-only wildcard 0.0.0.0 with no ::1 listener; FR-019 dual-stack "
                f"loopback default (both 127.0.0.1 AND ::1) lands at T052/D-07.")


# ---------------------------------------------------------------------------
# Frozen auth/health semantics (FR-019 / Edge L156) — GREEN-first regression legs
# ---------------------------------------------------------------------------

def test_bearer_gate_and_open_health_frozen(tmp_path):
    """GREEN-first — auth semantics frozen per FR-019/Edge L156 across D-07.

    With ``MCP_SKILLS_HTTP_TOKEN`` set: /mcp, /sse and /messages/ reject
    unauthenticated traffic with 401; GET /health stays open even with a token set
    (container HEALTHCHECK); and a real MCP SDK streamable handshake over a bearer
    header succeeds end-to-end against the subprocess server. D-07 changes the bind
    only — every leg here must stay green.
    """
    with _spawn_server(tmp_path, token=TOKEN) as srv:
        outcome = _wait_outcome(srv.proc, [srv.v4_base])
        assert outcome[0] == "serving", (
            "server never became ready — infrastructure fault. Log tail:\n" + _log_tail(srv.logfile))
        with httpx.Client() as client:
            health = client.get(f"{srv.v4_base}/health")
            assert health.status_code == 200 and health.json() == {"status": "ok"}, (
                f"/health must stay unauthenticated-open even when a token is set "
                f"(FR-019 freeze): {health.status_code}")
            assert client.get(f"{srv.v4_base}/mcp").status_code == 401, (
                "/mcp must reject unauthenticated GET with 401 (frozen fail-closed gate)")
            assert client.get(f"{srv.v4_base}/sse").status_code == 401, (
                "/sse must reject unauthenticated GET with 401 (frozen fail-closed gate)")
            msg = client.post(f"{srv.v4_base}/messages/", json={"jsonrpc": "2.0"})
            assert msg.status_code == 401, (
                "/messages/ must reject unauthenticated POST with 401 (frozen gate)")

        # Positive side: the real SDK client authenticates over a real socket.
        async def hand():
            authed = httpx.AsyncClient(headers={"Authorization": f"Bearer {TOKEN}"})
            async with streamable_http_client(
                    f"{srv.v4_base}/mcp", http_client=authed) as (read, write, _):
                async with ClientSession(read, write) as session:
                    init = await session.initialize()
                    assert init.protocolVersion, "bearer-authenticated handshake failed"

        asyncio.run(hand())


def test_missing_token_and_no_optin_refuses_startup_fail_closed(tmp_path):
    """GREEN-first — fail-closed startup gate frozen (FR-019/Edge L156; boxer-HIGH lineage).

    HTTP startup with neither ``MCP_SKILLS_HTTP_TOKEN`` nor ``MCP_SKILLS_ALLOW_NO_AUTH``
    must refuse to serve: non-zero exit, diagnostic naming the required lever, nothing
    listening. This behavior exists at HEAD (web.py fail-closed gate); D-07/T052 must
    not weaken it — the gate is part of the frozen auth semantics, not bind discretion.
    """
    with _spawn_server(tmp_path) as srv:  # no token, no opt-in — both knobs stripped by construction
        outcome = _wait_outcome(srv.proc, [srv.v4_base, srv.v6_base])
        assert outcome[0] == "exited", (
            "HTTP startup WITHOUT token and WITHOUT MCP_SKILLS_ALLOW_NO_AUTH did not refuse to "
            "serve — the fail-closed gate regressed. Log tail:\n" + _log_tail(srv.logfile))
        rc = outcome[1]
        text = _log_tail(srv.logfile, n=80)
        assert rc != 0, f"fail-closed refusal must exit non-zero (got {rc}). Log tail:\n{text}"
        assert "MCP_SKILLS_HTTP_TOKEN" in text, (
            "the fail-closed diagnostic must name the lever it requires (shipped message: "
            "'MCP_SKILLS_HTTP_TOKEN is required for HTTP mode'). Log tail:\n" + text)
        # Nothing may be listening after refusal — no silent serve-anyway path.
        assert _connect_trials("127.0.0.1", srv.port, trials=2)[0] == 0, (
            "fail-closed refusal left a listener behind on loopback")


# ---------------------------------------------------------------------------
# Explicit MCP_SKILLS_HTTP_HOST override (US7-s2) + invalid-value refusal — DESIGNED REDS
# ---------------------------------------------------------------------------

def test_explicit_host_override_ipv4_binds_there(tmp_path):
    """US7-s2 first clause, v4 family — whole-test DESIGNED RED at HEAD via the negative leg.

    Explicit ``MCP_SKILLS_HTTP_HOST=127.0.0.1`` ⇒ the server binds there and a
    non-loopback client stays unreachable ("binds there" read exclusively per §3.1 row 2
    — see module-docstring interpretation disclosure). The positive half is green even at
    HEAD (wildcard covers loopback); the negative half reds today because the knob is not
    yet wired/validated (run_http ignores it; default remains 0.0.0.0) ⇒ T052/D-07.
    """
    addr = _nonloopback_ipv4()
    if addr is None or not _address_carries_client_traffic(addr):
        _no_nonloopback_target_skip()

    with _spawn_server(tmp_path, token=TOKEN, host="127.0.0.1") as srv:
        outcome = _wait_outcome(srv.proc, [srv.v4_base])
        assert outcome[0] == "serving", (
            f"server never became ready under explicit MCP_SKILLS_HTTP_HOST=127.0.0.1 — "
            f"infrastructure fault or startup refusal regression. Log tail:\n"
            + _log_tail(srv.logfile))
        with httpx.Client() as client:
            ok, detail = _health_probe(client, srv.v4_base)
            assert ok, (
                f"explicit host=127.0.0.1 did not serve the configured address "
                f"(US7-s2 'binds there' positive half): {detail}")
        successes, first_err = _connect_trials(addr, srv.port)
        assert successes == 0, (
            f"explicit MCP_SKILLS_HTTP_HOST=127.0.0.1 did not constrain the bind: "
            f"{successes}/{TRIALS} non-loopback connection(s) to {addr}:{srv.port} succeeded "
            f"while the configured loopback address served /health. HEAD ignores/unvalidates "
            f"the knob (run_http default '0.0.0.0'); strict startup validation + exclusive "
            f"bind per contracts §3.1 row 2 land at T052/D-07.")


def test_explicit_host_override_ipv6_binds_there(tmp_path):
    """US7-s2 first clause, v6 family — DESIGNED RED at HEAD / platform-gated skip-with-reason.

    Explicit ``MCP_SKILLS_HTTP_HOST=::1`` ⇒ the server binds there and non-loopback clients
    stay unreachable; skipped with a named reason where the platform provides no IPv6
    loopback (never a silent pass). Red today on both halves: HEAD ignores the knob, and its
    AF_INET-only wildcard leaves nothing on ::1.
    """
    reason = _v6_loopback_unavailable_reason()
    if reason is not None:
        pytest.skip(reason)
    addr = _nonloopback_ipv4()
    if addr is None or not _address_carries_client_traffic(addr):
        _no_nonloopback_target_skip()

    with _spawn_server(tmp_path, token=TOKEN, host="::1") as srv:
        outcome = _wait_outcome(srv.proc, [srv.v6_base, srv.v4_base])
        assert outcome[0] == "serving", (
            f"server never became ready under explicit MCP_SKILLS_HTTP_HOST=::1 — "
            f"infrastructure fault or startup refusal regression. Log tail:\n"
            + _log_tail(srv.logfile))
        with httpx.Client() as client:
            ok, detail = _health_probe(client, srv.v6_base)
            assert ok, (
                f"explicit MCP_SKILLS_HTTP_HOST=::1 did not bind v6 loopback ({detail}) — HEAD "
                f"ignores the knob and its wildcard is AF_INET-only (nothing on ::1); US7-s2 "
                f"'binds there' for either IP family lands at T052/D-07.")
        successes, first_err = _connect_trials(addr, srv.port)
        assert successes == 0, (
            f"explicit MCP_SKILLS_HTTP_HOST=::1 did not constrain the bind: {successes}/{TRIALS} "
            f"non-loopback connection(s) to {addr}:{srv.port} succeeded. HEAD ignores/unvalidates "
            f"the knob; strict validation + exclusive per-family bind land at T052/D-07.")


def test_invalid_host_value_fails_startup_clearly(tmp_path):
    """A7/US7-s2 second clause — DESIGNED RED at HEAD.

    An invalid ``MCP_SKILLS_HTTP_HOST`` (the verbatim quickstart §6 example value) must fail
    startup with a clear error: nothing served anywhere, no silent fallback. HEAD has zero host
    validation — the knob is ignored and the server happily binds 0.0.0.0 ⇒ red today; T052/D-07
    lands ipaddress-based strict startup validation. Error wording stays unpinned beyond naming
    what is wrong ("clear" = the diagnostic names either the knob or the offending value —
    implement discretion preserved).
    """
    with _spawn_server(tmp_path, token=TOKEN, host=INVALID_HOST_VALUE) as srv:
        outcome = _wait_outcome(srv.proc, [srv.v4_base, srv.v6_base])
        assert outcome[0] != "serving", (
            f"invalid MCP_SKILLS_HTTP_HOST={INVALID_HOST_VALUE!r} was SILENTLY ACCEPTED — the "
            f"server came up on {outcome[1]} instead of failing startup. Contract §3.1 row 2 / A7: "
            f"'Invalid value = startup fails with a clear error — no silent fallback'. HEAD has no "
            f"host validation at all (knob unread; default 0.0.0.0 bind) ⇒ T052/D-07 territory.")
        assert outcome[0] == "exited", _INFRA_MSG.format(deadline=STARTUP_OUTCOME_DEADLINE_S,
                                                         tail=_log_tail(srv.logfile))
        rc = outcome[1]
        text = _log_tail(srv.logfile, n=80)
        assert rc != 0, (f"invalid host must fail startup with non-zero exit (got {rc}). "
                         f"Log tail:\n{text}")
        assert ("MCP_SKILLS_HTTP_HOST" in text) or (INVALID_HOST_VALUE in text), (
            f"startup error for an invalid host must be CLEAR — it names either the knob or the "
            f"offending value. Got rc={rc}. Log tail:\n{text}")
        # No silent fallback: nothing listens on loopback afterwards, on either family.
        assert _connect_trials("127.0.0.1", srv.port, trials=2)[0] == 0, (
            "silent fallback: something is serving on 127.0.0.1 after the invalid-host startup failure")
        if _v6_loopback_unavailable_reason() is None:
            s = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
            s.settimeout(2.0)
            try:
                s.connect(("::1", srv.port))
                v6_fallback = True
            except OSError:
                v6_fallback = False
            finally:
                s.close()
            assert not v6_fallback, (
                "silent fallback: something is serving on [::1] after the invalid-host startup failure")


def test_explicit_nonloopback_host_override_binds_as_configured(tmp_path):
    """US7-s2 verbatim scenario + FR-019 upgrade-note path — DESIGNED RED at HEAD via the negative leg.

    "Given an operator explicitly configures a non-loopback bind host, when the server starts,
    then it binds there" — the deployment re-exposure path that FR-019's upgrade note depends on.
    Positive: the configured address serves /health (green even at HEAD today via the wildcard;
    must hold post-T052). Negative under the exclusive reading (pre-disclosed in the module
    docstring): loopback no longer serves — red at HEAD because the knob is ignored and the
    wildcard covers 127.0.0.1 too ⇒ T052/D-07.
    """
    addr = _nonloopback_ipv4()
    if addr is None or not _address_carries_client_traffic(addr):
        _no_nonloopback_target_skip()

    with _spawn_server(tmp_path, token=TOKEN, host=addr) as srv:
        base_x = f"http://{addr}:{srv.port}"
        outcome = _wait_outcome(srv.proc, [base_x, srv.v4_base])
        assert outcome[0] == "serving", (
            f"server never became ready under explicit MCP_SKILLS_HTTP_HOST={addr!r} — the "
            f"configured address must bind ('binds there'). If it exited, startup validation is "
            f"rejecting a value the platform just proved bindable. Log tail:\n"
            + _log_tail(srv.logfile))
        with httpx.Client() as client:
            ok, detail = _health_probe(client, base_x)
            assert ok, (
                f"explicit non-loopback host bind did not serve the configured address {addr} — "
                f"US7-s2 'binds there' positive half: {detail}")
        successes, first_err = _connect_trials("127.0.0.1", srv.port)
        assert successes == 0, (
            f"explicit MCP_SKILLS_HTTP_HOST={addr!r} did not constrain the bind: "
            f"{successes}/{TRIALS} connection(s) to 127.0.0.1:{srv.port} succeeded while {addr} "
            f"served /health in the same run. HEAD ignores the knob (wildcard covers loopback too); "
            f"exclusive 'binds there' per contracts §3.1 row 2 lands at T052/D-07 — see module "
            f"docstring interpretation disclosure for the exclusivity reading this leg pins.")