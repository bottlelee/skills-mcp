---
scope: global
version: 1
created: '2026-12-05T04:20:25.114759+00:00'
updated: '2026-12-05T04:20:25.114759+00:00'
name: speckit-lean-tasks
description: Create the tasks needed for implementation and store them in tasks.md.
tags:
- speckit
---



## User Input

```text
$ARGUMENTS
```

## Outline

1. Read `.specify/feature.json` to get the feature directory path.

2. **Load context**: `.specify/memory/constitution.md` and `<feature_directory>/spec.md` and `<feature_directory>/plan.md`.

3. Create dependency-ordered implementation tasks and store them in `<feature_directory>/tasks.md`.
   - Every task uses checklist format: `- [ ] [TaskID] Description with file path`
   - Organized by phase: setup, foundational, user stories in priority order, polish

## 相關技能

（無）
