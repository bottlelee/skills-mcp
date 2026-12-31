# Triage Log — 005-architecture-context

Append-only 裁決台賬（speckit-triage v3：5 欄 `日期 | stage | fingerprint | verdict | category`）。

Round r009（2027-01-01）：本 feature 首次 triage。輸入＝boxer-check-plan（r008）gate=FAIL
blocking=2（F1/F2 HIGH）＋F3–F5 MEDIUM＋F6 LOW，全 6 條 confirmed。全部指紋首次出現，無既往計數、
無三振風險。6 條均錨定 spec.md 比對，判 `plan-drift`，依默認映射路由 rework:plan，無偏離。
plan 階段目前 1 次 FAIL（未達規則 15「連續兩次」階段級停止條件）。

| 日期 | stage | fingerprint | verdict | category |
|---|---|---|---|---|
| 2027-01-01 | plan | plan/contracts/commit-discipline-contract.md#SC-005-audit/add-remove-audit-miss-deletes | 必修 | plan-drift |
| 2027-01-01 | plan | plan/contracts/dispatch-injection-contract.md#SC-004-audit-queries/no-landing-boundary-filter | 必修 | plan-drift |
| 2027-01-01 | plan | plan/contracts/dispatch-injection-contract.md#token-regex/unanchored-regex-hex-length | 必修 | plan-drift |
| 2027-01-01 | plan | plan/contracts/layout-consistency-contract.md#coverage-and-normalization/canonical-key-contradiction | 必修 | plan-drift |
| 2027-01-01 | plan | plan/contracts/dispatch-injection-contract.md#injection-preconditions/degenerate-content-not-fail-closed | 必修 | plan-drift |
| 2027-01-01 | plan | plan/quickstart.md#SC-006-validation/sc006-validation-missing | 必修 | plan-drift |

Round r016（2027-01-01）：boxer-check-tasks（r015）gate=FAIL blocking=1——6 條 findings
（F1 HIGH＋F2–F5 MEDIUM＋F6 LOW），全 confirmed。指紋既往核對：既有 6 條均為 plan 階段
`plan/...` 指紋，本輪 6 條 `tasks.md#...` 指紋零碰撞、計數皆 1，無三振。6 條均錨定
plan.md／已批准契約基線，判 `task-defect`，依默認映射路由 rework:tasks，無偏離。action=rework:tasks。

F1 category 裁決注：缺陷本質屬 acceptance relaxation（OQ-002 origin.category，r015 gate 已否決），
但 fallback 是 tasks.md 任務層憑空新增的放寬出口，非 orchestrator 規則 10 調整請求；
acceptance-relaxation 默認路由（rework:implement＋維持原條件）預設 implement 階段產物存在——
tasks gate 階段無實現產物可修——故錨定 task-defect（tasks.md 偏離 plan.md 授權基線：plan 未授權
以計劃替代實測）。remediation 與 OQ-002 resolution 對齊：刪 Q7 fallback，三 abort observation 為
T012 硬完成條件；無法執行則 T012 未完成、封鎖 T013/ship、路由 triage。

F5 注：plan.md L125 基線為 "mandatory 9-row matrix must pass against the shipped jq expressions"
（conformance 框架）；🔴 標為 r014 新增，與 tasks.md L215 🔴=RED-first（紅證據先於實現）定義衝突——
已批准表達式之 9 列矩陣可全綠即過，紅證據僅得形式化。

| 日期 | stage | fingerprint | verdict | category |
|---|---|---|---|---|
| 2027-01-01 | tasks | tasks.md#T012-q7-fallback/plan-substitute-for-fail-closed-observation | 必修 | task-defect |
| 2027-01-01 | tasks | tasks.md#T008-fallback/unilateral-contract-expression-edit | 必修 | task-defect |
| 2027-01-01 | tasks | tasks.md#T009-depends/missing-us2-dependencies | 必修 | task-defect |
| 2027-01-01 | tasks | tasks.md#T011-T012-batch/parallel-scratch-branch-map-race | 必修 | task-defect |
| 2027-01-01 | tasks | tasks.md#T008-red-first/formal-red-no-failing-state | 必修 | task-defect |
| 2027-01-01 | tasks | tasks.md#P-markers/missing-p-t004-t005 | 必修 | task-defect |
