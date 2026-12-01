# AGENTS.md

Instructions for OpenCode sessions working in this repo.

## What this repo is

This is a **Spec Kit (Software-Driven Development)** project, not an application.
There is **no build, test, lint, typecheck, or CI** here. Do not hunt for
`npm test`, `pytest`, a `Makefile`, or `.github/workflows` — they don't exist.
The deliverable is a feature spec → plan → tasks → implementation produced by
the Spec Kit workflow.

## Source of truth

The workflow is defined by OpenCode command specs, **not prose docs** (there is
no README). When anything about the process is unclear, read the command files
first:

- `.opencode/commands/speckit-*.md` — the real command definitions
  (`specify`, `plan`, `tasks`, `implement`, plus `clarify`, `analyze`,
  `checklist`, `converge`, `constitution`).

## The workflow

Canonical cycle, with human review gates between phases:

```
/speckit.specify  → (approve spec)  → /speckit.plan  → (approve plan)  →
/speckit.tasks    → /speckit.implement
```

Prefer running the `/speckit.*` commands over hand-writing the spec/plan/tasks
files by hand — they resolve templates and scaffold correctly.

## Output locations

- Feature files (`spec.md`, `plan.md`, `tasks.md`, `checklist.md`) live in
  `specs/<feature-dir>/` by default; override with `SPECIFY_FEATURE_DIRECTORY`.
- Governance: `.specify/memory/constitution.md` — non-negotiable rules; amend
  with `/speckit.constitution`.
- Templates: `.specify/templates/`; scripts: `.specify/scripts/{bash,python}/`.

## Gotchas

- `init-options.json`: features are created **in place** (`here: true`), numbered
  **sequentially**, use the **python** scripts (`script: py`), and **symlinks are
  disabled**.
- Don't commit machine-local state. `.specify/.gitignore` excludes
  `feature.json`, `extensions/*/local-config.yml`,
  `integrations/packages/`, and `integrations/packages.json`.
- Amending the constitution must bump `CONSTITUTION_VERSION` per semver, and the
  file carries a temporary `SYNC IMPACT REPORT` HTML comment that must be
  **removed before committing**. It currently also has an unresolved
  `TODO(RATIFICATION_DATE)` field — fill it in when you next touch governance.
- `.specify/extensions.yml` (absent here) registers `before_*/after_*` hooks the
  commands run automatically — check for it before assuming a command is inert.
