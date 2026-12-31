"""Workflow package — 004-mcp-workflow-tools (FR-022 additive surface).

Landed so far: ``contract.py`` (T005 — the pure ledger-contract core:
enums, per-type payload validation, id allocation, round discipline,
size-bound and warning-token constants). ``paths.py`` (T006), the ledger
serialization boundary (T009), and the ``WorkflowService`` layer
(T010/T011) follow; this package's ``WorkflowService`` export is a T010
concern and is deliberately absent here.

Structural guarantee (contracts/workflow-surface-contracts.md §1, FR-024):
the workflow tools never read or write the skills store — behavior is
identical under ``local`` and ``sqlite`` configs by construction.
"""