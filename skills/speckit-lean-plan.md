---
scope: global
version: 1
created: '2026-12-05T04:20:25.109997+00:00'
updated: '2026-12-05T04:20:25.109997+00:00'
name: speckit-lean-plan
description: Create a plan and store it in plan.md.
tags:
- speckit
---



## User Input

```text
$ARGUMENTS
```

## Outline

1. Read `.specify/feature.json` to get the feature directory path.

2. **Load context**: `.specify/memory/constitution.md` and `<feature_directory>/spec.md`.

3. Create an implementation plan and store it in `<feature_directory>/plan.md`.
   - Technical context: tech stack, dependencies, project structure
   - Design decisions, architecture, file structure

## 相關技能

（無）
