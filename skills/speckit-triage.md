---
scope: global
version: 2
created: '2026-12-23T10:31:14.492385+00:00'
updated: '2026-12-23T16:56:48.574134+00:00'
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
- 台賬：`<feature-dir>/triage-log.md`，append-only；每行 `日期 | stage | fingerprint | verdict`。

## 步驟

1. **指紋化**：為每條 finding 生成穩定指紋＝stage + Target（正規化到路徑/符號級，不含行號）+ 根因關鍵詞；查 triage-log.md 統計同指紋既往出現次數。
2. **分類與路由**：逐條判定——**必修**（指定回退階段：需求含糊→specify 經 clarify、設計偏離 spec→plan、拆解不符 plan→tasks、純代碼缺陷→implement）／**記錄不阻塞**（入已知問題清單）／**駁回**（誤報或風格嘮叨）。裁決與參照物衝突時以更早階段的產物為準。
3. **寫台賬**：本輪逐條追加裁決結果；指紋計數 +1，達到 3 → 下一步。
4. **三振出局**：任一指紋第三次出現 → 立即停止一切自動推進，將其列為遺留問題寫入 feature-dir known-issues，向用戶完整呈報該 finding 的三次復現史與建議裁決（接受風險 / 按案回修 / 终止任務），等待明確裁決。
5. **輸出裁決報告**：`{action: proceed | rework:<stage> | halt:<fingerprint>, findings:[...]}` 交回 orchestrator；全部 finding 均為「記錄不阻塞/駁回」時才允許 action=proceed。

## 常見陷阱 / 例外處理

- 指紋漂移導致計數失準：Target 正規化到路徑/符號級再入台賬，同義改寫視作同一 finding。
- halt 後用戶未回應：保留現場（台賬 + feature dir），不自動降級繼續。

## 禁止事項

- 不親手修改代碼或階段產物——只裁決、路由與記錄；修正由被 dispatch 的 subagent 執行。
- 不改寫、刪減 triage-log.md 的歷史行。
