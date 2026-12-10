---
scope: global
version: 1
created: '2026-12-05T09:21:14.089205+00:00'
updated: '2026-12-05T09:21:14.089205+00:00'
name: speckit-goal
description: 'Fully automatic Spec Kit goal workflow: run specify → plan → tasks → implement with boxer adversarial review gates; when boxer reports red, loop back to the producing step with the findings. Use when the user asks to run the speckit-goal workflow, mentions GOAL, or invokes the goal workflow.'
tags:
- speckit
- workflow
- goal
- boxer
---


# speckit-goal

This skill orchestrates the full Spec Kit cycle (specify → plan → tasks → implement) as a fully automatic harness agentic workflow. Each stage is delegated to the matching speckit skill, and each design artifact is followed by a boxer adversarial review gate. In place of the base review gates, each boxer review of the corresponding artifact(s) is the gate: the workflow continues only on green. When a boxer gate reports red, the workflow loops back to the step that produced the reviewed artifact, feeding the boxer findings into that step.

## 適用場景

- The user asks to run the speckit-goal workflow (trigger keyword: GOAL; GAOL is accepted as a typo alias).
- The user wants the full SDD cycle to run automatically with adversarial review and loop-back on red.

## 前置條件

- Verify in the skills MCP that these skills exist: speckit-specify, speckit-plan, speckit-tasks, speckit-implement, boxer.
- Resolve the full paths of the spec file, plan file, and tasks file (e.g., /abs/path/spec.md, /abs/path/plan.md, /abs/path/tasks.md).
- File references must use full paths; never refer to a file by bare name.
- Each step must spawn 1 or more subagents to work; the default maximum is 5 if the number is not specified.

## 步驟

1. **specify** — Run the `speckit-specify` skill with the goal input (the user's request). Produce the feature spec (the full path of spec.md).
2. **boxer gate (spec)** — Run the `boxer` skill to review the spec file (the full path of spec.md). The gate verdict is green or red:
   - green: continue to step 3.
   - red: loop back to step 1 (specify) with the boxer findings appended to the goal input.
3. **plan** — Run the `speckit-plan` skill. Produce the implementation plan (the full path of plan.md).
4. **boxer gate (plan)** — Run the `boxer` skill to review the spec file and the plan file (the full paths of spec.md and plan.md). The gate verdict is green or red:
   - green: continue to step 5.
   - red: loop back to step 3 (plan) with the boxer findings appended to the plan input.
5. **tasks** — Run the `speckit-tasks` skill. Produce the tasks file (the full path of tasks.md).
6. **boxer gate (tasks)** — Run the `boxer` skill to review the plan file and the tasks file (the full paths of plan.md and tasks.md). The gate verdict is green or red:
   - green: continue to step 7.
   - red: loop back to step 5 (tasks) with the boxer findings appended to the tasks input.
7. **implement** — Run the `speckit-implement` skill.
8. **boxer after implement** — Run the `boxer` skill to review the implemented code and artifacts (spec, plan, tasks, and the repo diff).
   - green: the workflow is complete.
   - red: loop back to step 1 (specify) with the boxer findings appended to the goal input.

Loop rules:
- When a boxer gate says red, loop back to the step that produced the reviewed artifact, and feed the boxer findings into that step's input.
- Repeat until every boxer gate says green, or a safety cap (default 5 iterations) is reached. If the cap is reached, report a failure and stop.

## 常見陷阱 / 例外處理

- Do not treat a boxer green verdict as a human approval; the verdict comes from the boxer review.
- When looping back, incorporate the findings into the target step's input (e.g., append them to the goal input) before re-running that step.
- If a boxer gate cannot run (missing skill), stop and report the error.

## 禁止事項

- Do not skip a boxer gate.
- Do not loop back to a step other than the one that produced the reviewed artifact.
- Do not exceed the safety cap without reporting.

## 相關技能

- speckit-specify
- speckit-plan
- speckit-tasks
- speckit-implement
- boxer
