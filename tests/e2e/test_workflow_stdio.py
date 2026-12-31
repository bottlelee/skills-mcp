"""T025 — workflow tools e2e over stdio: the THIRD transport (FR-023).

FR-023 requires the three workflow tools (``workflow_record_event`` /
``workflow_parse_gate`` / ``workflow_query_metrics``) to be available over
ALL THREE transports (stdio, ``/sse``, ``/mcp``) from the one codebase.
This module owns the stdio leg: a real ``python -m mcp_skills stdio``
subprocess driven by the real MCP SDK stdio client over real pipes —
the transport is never mocked (SC-008 discipline), following the
``tests/e2e/test_stdio.py`` pattern (``StdioServerParameters`` spawn →
``stdio_client`` → ``ClientSession`` → ``initialize`` handshake).

The HTTP legs (``/mcp`` + ``/sse``) ride the ``_e2eutil.py`` real-uvicorn
harness (T024); this module reuses only the READ-ONLY ``_e2eutil`` helpers
(``store_env`` / ``as_json``) exactly as ``test_stdio.py`` does — no
existing file is touched (additive-only boundary).

Wire shape asserted (contracts/workflow-surface-contracts.md §1/§3):
every tool returns the established single-JSON envelope — success
``{ "ok": true, … }`` with the pinned key set per tool, refusal
``{ "ok": false, "error": "<CODE>", "message": "…" }`` with MCP
``isError`` set. Per tool: one success path + at least one TYPED
refusal over the wire (§3 catalog codes).

Dual-backend (tasks.md L7 — every workflow test runs against both
storage backends, FR-024 parity proven not assumed): parametrized
``local``/``sqlite`` via ``store_env(kind=…)`` — the workflow package
never imports ``store/`` (FR-024 structural guarantee), so identical
behavior under both store families is what the wire must show.

The stdio subprocess receives ``MCP_SKILLS_WORKFLOW_ROOT`` in its env
pointing at a fresh tmp directory (FR-025/A4 containment root), and the
test asserts the ledger actually lands under that root — wire→fs proof
that the env injection (and the subprocess entrypoint) are real.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from tests._e2eutil import store_env, as_json

# --- feature identity + pinned shape constants --------------------------------

FEATURE = "specs/004-e2e-stdio"

# Exact success-envelope key sets (pinned contracts — no extras, none
# missing): record = data-model §1.2 ten keys; gate = gate-verdict-contract
# §3 result (self-enveloping, verbatim passthrough — no service-added
# keys); metrics = fold's four core keys (surface §2.2) + the service's
# four envelope keys (T019 shaping).
RECORD_ENVELOPE_KEYS = {"ok", "appended", "event_id", "at", "run_id",
                        "stage", "type", "ledger", "duplicate", "warnings"}
GATE_RESULT_KEYS = {"ok", "valid", "gate", "blocking", "findings",
                    "reason", "reason_code", "raw_fragment", "warnings"}
METRICS_ENVELOPE_KEYS = {"ok", "feature", "ledger_present", "runs",
                         "unresolved", "aggregates", "degraded_backfills",
                         "warnings"}
AGGREGATE_SCOPE_KEYS = {"runs", "by_state", "failure_rate", "terminal_runs",
                        "tokens", "duration_s", "top_consumers"}
REFUSAL_KEYS = {"ok", "error", "message"}  # surface §3 refusal envelope

FENCE = "```gate-json"
GATE_REPORT_MAX_BYTES = 256 * 1024  # contract.py pin; oversized ⇒ typed refusal


# --- payload builders (data-model §1.1 valid shapes; zero invention) ----------

def _dispatch_payload(task_id="T025"):
    """Valid ``run_dispatched`` payload (data-model §1.1 row 1)."""
    return {
        "skill": "/speckit.implement",
        "task_id": task_id,
        "round": 1,
        "anchor": {"artifacts": ["specs/004-mcp-workflow-tools/plan.md"],
                   "summary": "e2e stdio wire anchor"},
        "constitution_hash": "9a1b2c3d4e5f",
        "skill_version": "v20",
        "agent": "agent-e2e",
        "model": "model-e2e",
    }


def _gate_pass_report():
    """Valid PASS validator report (one fence, terminal — gate contract §1)."""
    findings = [{"id": "F1", "severity": "MEDIUM", "confirmed": True,
                 "target": "src/x.py::f", "summary": "e2e stdio finding"}]
    doc = {"gate": "PASS", "blocking": 0, "findings": findings}
    return f"# Validator report\n\n{FENCE}\n{json.dumps(doc)}\n```\n", findings


def _params(tmp, kind):
    """Stdio server parameters for a fresh store + isolated workflow root.

    ``MCP_SKILLS_WORKFLOW_ROOT`` points the SUBPROCESS at a fresh tmp
    directory (FR-025/A4) — the root is created by the ledger layer only
    at ``run_dispatched`` time, never by construction (D-16 hermeticity).
    """
    env = {**os.environ, **store_env(tmp, kind=kind),
           "MCP_SKILLS_WORKFLOW_ROOT": str(tmp / f"workflow-root-{kind}")}
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_skills", "stdio"],
        env=env,
    )


def _ledger_lines(workflow_root):
    """Raw ledger lines under the injected workflow root (wire→fs proof)."""
    path = workflow_root / FEATURE / "events.jsonl"
    if not path.exists():
        return None
    return [json.loads(line) for line in path.read_text().splitlines() if line]


# --- the stdio loop: three tools over one real session -------------------------

async def _stdio_workflow_loop(params, workflow_root):
    # ``stdio_client`` yields (read, write) only.
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            assert init.protocolVersion, "stdio handshake failed"

            # ---- tool 1: workflow_record_event — success paths -------------
            # 1a. run_dispatched with run_id OMITTED (null on the wire —
            # legal ONLY for run_dispatched; server auto-allocates r001,
            # ledger-contract §4). Envelope: data-model §1.2 exact keys.
            dispatched = await session.call_tool("workflow_record_event", {
                "feature": FEATURE, "run_id": None, "stage": "implement",
                "type": "run_dispatched", "payload": _dispatch_payload()})
            assert not dispatched.isError, dispatched.content
            env = as_json(dispatched)
            assert set(env) == RECORD_ENVELOPE_KEYS
            assert env["ok"] is True
            assert env["appended"] is True
            assert env["event_id"] == "e0001"      # first append (∅ := 1)
            assert isinstance(env["at"], str) and env["at"]
            assert env["run_id"] == "r001"         # server-assigned
            assert env["stage"] == "implement"
            assert env["type"] == "run_dispatched"
            assert env["ledger"] == FEATURE        # data-model §1.2 L45
            assert env["duplicate"] is None        # fresh append, no hit
            assert env["warnings"] == []           # clean ledger

            # 1b. state_transition pending→running on the new run (the
            # second append — gives the metrics fold a non-default state).
            transition = await session.call_tool("workflow_record_event", {
                "feature": FEATURE, "run_id": "r001", "stage": "implement",
                "type": "state_transition",
                "payload": {"from": "pending", "to": "running",
                            "trigger": "e2e stdio adjudication"}})
            assert not transition.isError, transition.content
            env2 = as_json(transition)
            assert set(env2) == RECORD_ENVELOPE_KEYS
            assert env2["ok"] is True and env2["appended"] is True
            assert env2["event_id"] == "e0002"
            assert env2["run_id"] == "r001"
            assert env2["type"] == "state_transition"

            # wire→fs: the ledger EXISTS under the injected workflow root,
            # carries exactly the two server-assigned envelope lines (no
            # caller event_id/at channel exists — US1-AS10).
            lines = _ledger_lines(workflow_root)
            assert lines is not None, "ledger not created under workflow root"
            assert [ln["event_id"] for ln in lines] == ["e0001", "e0002"]

            # 1c. TYPED REFUSAL over the wire — stage outside the 14-value
            # set ⇒ surface §3 envelope with isError (pre-lock pure
            # validation; ZERO writes — the refusal must not touch the
            # ledger, asserted immediately below).
            refused = await session.call_tool("workflow_record_event", {
                "feature": FEATURE, "run_id": "r001", "stage": "bogus-stage",
                "type": "state_transition",
                "payload": {"from": "running", "to": "verified",
                            "trigger": "must never validate"}})
            assert refused.isError is True
            err = as_json(refused)
            assert set(err) == REFUSAL_KEYS
            assert err["ok"] is False
            assert err["error"] == "WORKFLOW_VALIDATION_ERROR"
            assert "bogus-stage" in err["message"]  # names the offending value
            # zero-write discipline on the refusal path (surface §3 L90):
            lines_after = _ledger_lines(workflow_root)
            assert lines_after == lines, "refusal wrote to the ledger"

            # ---- tool 2: workflow_parse_gate — success + typed refusal ------
            # 2a. Valid PASS verdict: self-enveloping §3 result VERBATIM
            # (no service-added keys, no data nesting); findings round-trip.
            report, findings = _gate_pass_report()
            parsed = await session.call_tool("workflow_parse_gate",
                                             {"report": report})
            assert not parsed.isError, parsed.content
            verdict = as_json(parsed)
            assert set(verdict) == GATE_RESULT_KEYS
            assert verdict["ok"] is True
            assert verdict["valid"] is True
            assert verdict["gate"] == "PASS"
            assert verdict["blocking"] == 0
            assert verdict["findings"] == findings   # verbatim (US2-AS1 shape)
            assert verdict["reason"] is None
            assert verdict["reason_code"] is None
            assert verdict["raw_fragment"] is None
            assert verdict["warnings"] == []

            # 2b. TYPED REFUSAL over the wire — oversized report (> 256 KB)
            # is a TOOL ERROR, not a verdict (T013 oversized family; the
            # bound check fires before any parsing).
            oversized = await session.call_tool(
                "workflow_parse_gate", {"report": "x" * (GATE_REPORT_MAX_BYTES + 1)})
            assert oversized.isError is True
            err = as_json(oversized)
            assert set(err) == REFUSAL_KEYS
            assert err["ok"] is False
            assert err["error"] == "WORKFLOW_VALIDATION_ERROR"
            assert "too large" in err["message"]

            # ---- tool 3: workflow_query_metrics — success + typed refusal ----
            # 3a. Fold over the two-line ledger: one run, status from the
            # last state_transition.to, unresolved-complete (SC-008 shape),
            # feature-wide + per-stage aggregates (T19: zero terminals ⇒
            # failure_rate 0.0, no division performed).
            metrics = await session.call_tool("workflow_query_metrics",
                                              {"feature": FEATURE})
            assert not metrics.isError, metrics.content
            m = as_json(metrics)
            assert set(m) == METRICS_ENVELOPE_KEYS
            assert m["ok"] is True
            assert m["feature"] == FEATURE
            assert m["ledger_present"] is True
            assert m["warnings"] == []               # success query: always []
            assert m["degraded_backfills"] == []

            assert len(m["runs"]) == 1
            run = m["runs"][0]
            assert run["run_id"] == "r001"
            assert run["stage"] == "implement"
            assert run["task_id"] == "T025"          # payload round-trip
            assert run["round"] == 1
            assert run["status"] == "running"        # last state_transition.to
            assert run["resolved"] is False          # non-terminal
            assert run["session_id"] is None         # no session_bound
            assert run["backfill"] == "missing"      # no metrics_backfilled
            assert run["tokens"] is None
            assert run["ended_at"] is None
            assert run["duration_s"] is None
            assert run["blocked_by"] == []           # absent ⇒ normalized []

            assert len(m["unresolved"]) == 1         # COMPLETE, not sampled
            unresolved = m["unresolved"][0]
            assert unresolved["run_id"] == "r001"
            assert unresolved["status"] == "running"
            assert unresolved["last_event"]["event_id"] == "e0002"
            assert unresolved["last_event"]["type"] == "state_transition"

            assert set(m["aggregates"]) == {"by_stage", "by_feature"}
            scope = m["aggregates"]["by_feature"]
            assert set(scope) == AGGREGATE_SCOPE_KEYS
            assert scope["runs"] == 1
            assert scope["by_state"] == {"running": 1}
            assert scope["failure_rate"] == 0.0
            assert scope["terminal_runs"] == 0
            assert scope["tokens"] == {"input": 0, "output": 0,
                                       "reasoning": 0, "cache_read": 0}
            assert scope["duration_s"] == 0
            assert scope["top_consumers"] == []      # no token data ⇒ absent
            assert m["aggregates"]["by_stage"]["implement"]["by_state"] == {
                "running": 1}

            # 3b. TYPED REFUSAL over the wire — top_n out of the 1..100
            # bound ⇒ WORKFLOW_VALIDATION_ERROR (surface §2.2 L84).
            bad = await session.call_tool("workflow_query_metrics",
                                          {"feature": FEATURE, "top_n": 0})
            assert bad.isError is True
            err = as_json(bad)
            assert set(err) == REFUSAL_KEYS
            assert err["ok"] is False
            assert err["error"] == "WORKFLOW_VALIDATION_ERROR"
            assert "top_n" in err["message"]         # names the offending field


@pytest.mark.parametrize("kind", ["local", "sqlite"],
                         ids=["local-backend", "sqlite-backend"])
def test_workflow_three_tools_over_stdio(tmp_path, kind):
    """FR-023 third transport: the three workflow tools exercised over a
    real stdio subprocess — success paths + typed refusals, dual-backend
    (FR-024 parity: the workflow package never touches the store)."""
    workflow_root = tmp_path / f"workflow-root-{kind}"
    asyncio.run(_stdio_workflow_loop(_params(tmp_path, kind), workflow_root))