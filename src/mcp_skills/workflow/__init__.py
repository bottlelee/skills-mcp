"""Workflow package — 004-mcp-workflow-tools (FR-022 additive surface).

Landed so far: ``contract.py`` (T005 — the pure ledger-contract core:
enums, per-type payload validation, id allocation, round discipline,
size-bound and warning-token constants). ``paths.py`` (T006), the ledger
serialization boundary (T009 — ``ledger.py``), and the ``WorkflowService``
tool layer (T010 — ``service.py``; T015/T019 extend it with the
parse-gate and metrics tools) have landed. The package-level
``WorkflowService`` export lands with T010 per plan.md L82; T011 wires it
into ``build_server()``.

Structural guarantee (contracts/workflow-surface-contracts.md §1, FR-024):
the workflow tools never read or write the skills store — behavior is
identical under ``local`` and ``sqlite`` configs by construction.
"""
from .service import WorkflowService

__all__ = ["WorkflowService"]