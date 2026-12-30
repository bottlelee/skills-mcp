---
scope: global
version: 3
created: '2026-12-23T10:31:14.492385+00:00'
updated: '2026-12-30T15:48:35.025672+00:00'
name: speckit-triage
description: 裁決 speckit-boxer 驗證結果——逐條 finding 分類、決定回退到哪個階段修正（specify/plan/tasks/implement），維護 finding 指紋台賬；同一指紋第三次出現即「三振出局」，列為遺留問題並中止自動推進、請示用戶裁決。speckit-hyperdrive 各階段 speckit-boxer 驗證不通過時調用。
tags:
- speckit
- triage
- speckit-boxer
depends_on:
- speckit-boxer
---



## 適用場景

- `speckit-hyperdrive` 任一階段 speckit-boxer 驗證產出 findings，需要裁決「修哪裡、回到哪一步」。
- implement 終驗不合格後決定回退步驟。

## 前置條件

- 輸入：speckit-boxer finding 清單（SEVERITY / Target / Blast Radius）＋當前階段參照物鏈（spec.md → plan.md → tasks.md → 代碼）。
- 台賬：`<feature-dir>/triage-log.md`，append-only；每行 `日期 | stage | fingerprint | verdict`（v3 起追加第 5 欄 category：`日期 | stage | fingerprint | verdict | category`；舊 4 欄行仍須可讀，解析按欄位數容錯）。

## 步驟

1. **指紋化**：為每條 finding 生成穩定指紋＝stage + Target（正規化到路徑/符號級，不含行號）+ 根因關鍵詞；查 triage-log.md 統計同指紋既往出現次數。指紋只負責身份計數、不含 category——同一 finding 的 category 判定跨輪次變化時仍計為同一條。
2. **分類與路由（標準化映射）**：先為每條 finding 判定 Failure Category，再按 Rollback Mapping 表路由——

   | category | 判定依據（參照物） | 默認回退 |
   |---|---|---|
   | `spec-gap` | 需求含糊、缺失或互相衝突（參照＝用戶原始訴求＋spec.md） | rework:specify（含糊者經 /speckit.clarify） |
   | `plan-drift` | plan 偏離 spec、技術選型未落地（參照＝spec.md） | rework:plan |
   | `task-defect` | 任務不可溯源、覆蓋缺口、憑空新增（參照＝plan.md） | rework:tasks |
   | `impl-defect` | 代碼或測試缺陷（參照＝plan/tasks＋constitution） | rework:implement |
   | `acceptance-relaxation` | 繞過驗收條件（hyperdrive 規則 10 的調整請求審核） | rework:implement＋維持原條件 |
   | `process-defect` | orchestrator/台賬/gate 機制缺陷（含 origin.category=gate-malformed 的 OQ） | 不回退階段——修復台賬/gate 機制後同階段重驗 |
   | `environment` | precheck 或基礎設施故障（參照＝precheck 報告） | rework:precheck |

   三分處置保留：**必修**（按表回退）／**記錄不阻塞**（入已知問題清單）／**駁回**（誤報或風格嘮叨）。偏離表中默認映射時須在裁決記錄偏離理由（防止任意路由）；裁決與參照物衝突時以更早階段的產物為準。
3. **寫台賬**：本輪逐條追加裁決結果（v3 行末追加 category 第 5 欄）；指紋計數 +1，達到 3 → 下一步。
4. **三振出局**：任一指紋第三次出現 → 立即停止一切自動推進，將其列為遺留問題寫入 feature-dir known-issues，向用戶完整呈報該 finding 的三次復現史與建議裁決（接受風險 / 按案回修 / 终止任務），等待明確裁決。
5. **輸出裁決報告**：`{action: proceed | rework:<stage> | halt:<fingerprint>, findings:[{id, category, fingerprint, verdict, deviation_reason?}]}` 交回 orchestrator；全部 finding 均為「記錄不阻塞/駁回」時才允許 action=proceed；每條 finding 必帶 category（orchestrator 據其做重試政策與台賬交叉統計）。

## 常見陷阱 / 例外處理

- 指紋漂移導致計數失準：Target 正規化到路徑/符號級再入台賬，同義改寫視作同一 finding。
- category 誤判導致路由錯階段：先錨定參照物（該階段的比對基準）再定 category；兩可時傾向更早階段（spec-gap > plan-drift > task-defect > impl-defect），並在裁決記錄偏離理由。
- halt 後用戶未回應：保留現場（台賬 + feature dir），不自動降級繼續。

## 禁止事項

- 不親手修改代碼或階段產物——只裁決、路由與記錄；修正由被 dispatch 的 subagent 執行。
- 不改寫、刪減 triage-log.md 的歷史行。
