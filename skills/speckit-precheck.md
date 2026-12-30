---
scope: global
version: 3
created: '2026-12-23T10:31:14.490627+00:00'
updated: '2026-12-30T16:54:58.128572+00:00'
name: speckit-precheck
description: Spec Kit 工作流啟動前的前置檢查——git 管理、README.md/AGENTS.md、Spec Kit 初始化（含 .specify 超 15 天未更新時引導版本升級）、constitution.md 完備；任何一項不成立則載入並執行對應修復。供 speckit-hyperdrive 或用戶單點調用。
tags:
- speckit
- precheck
depends_on:
- speckit-upgrade
---




## 適用場景

- Spec Kit feature 啟動前的第一步（作為 `speckit-hyperdrive` 的前置 sub-skill 被 dispatch）。
- 用戶要求檢查倉庫是否 Ready for Spec Kit。

## 前置條件

- 目標倉庫路徑可讀寫；四項檢查相互獨立，逐項完成後匯總。

## 步驟

1. **git 管理**：`git rev-parse --is-inside-work-tree` 非 true → 引導用戶執行 git init（必要時補初始 commit），複查通過才繼續。完成判據：命令輸出 true。
2. **文檔錨點**：根目錄存在 README.md 與 AGENTS.md；缺哪個就告知用戶將創建空文件、內容在後續流程回填（implement 收尾階段填充），經用戶確認後立即 `touch`。完成判據：兩文件均存在（可為空）。
3. **Spec Kit 初始化**：`.specify/` 存在且含 templates/、scripts/、memory/；缺失 → 引導用戶按 https://speckit.org/ 官方方式初始化後複查。另計算 `.specify` 內文件最新 mtime，距今 >15 天 → 提示用戶可做版本升級（僅引導，不阻塞）；用戶同意升級時 → 載入 `speckit-upgrade` 按其 SOP 執行（本技能自身永不跑升級命令；升級宜在 feature 間隙做，不在 hyperdrive 流程進行中）。完成判據：結構完備且升級提示已送達或記錄用戶推遲。
4. **constitution**：`.specify/memory/constitution.md` 存在且非空；缺失 → dispatch subagent 執行 `speckit-constitution` 產出後複查。完成判據：文件存在且含 Core Principles 節。

## 輸出

除逐項 ✅/⚠️/❌ 的人類可讀清單報告外，末尾附一個機械可判讀的 JSON 結果區塊（```precheck-json 圍欄，其後不得再有正文）：

```precheck-json
{"result":"pass","items":[{"id":"git","status":"pass","detail":"rev-parse --is-inside-work-tree = true","remediation":null},{"id":"docs-anchor","status":"pass","detail":"README.md、AGENTS.md 均存在","remediation":null},{"id":"specify-init","status":"warn","detail":".specify mtime 20 天，升級提示已送達","remediation":"載入 speckit-upgrade 執行升級（宜在 feature 間隙）"},{"id":"constitution","status":"pass","detail":"含 Core Principles 節","remediation":null}],"deferred":["specify-init"],"specify_age_days":20}
```

欄位契約：`result` ∈ pass | deferred | fail——`pass` ⇔ 全部 items 通過，或 ⚠️ 項經用戶明確推遲且列入 `deferred`；任何 item fail 且未解除 → `fail`。`items[].status` ∈ pass | warn | fail；`id` ∈ git | docs-anchor | specify-init | constitution。

調用方以 JSON 區塊為唯一判據，**fail-closed**：區塊缺失、解析失敗、result 與 items 矛盾 → 視同 fail；任何 fail 未解除 → 調用方不得進入 specify 階段。

## 常見陷阱 / 例外處理

- mtime 在 branch 切換後可能失真：取 `.specify` 內文件最新 mtime，不以目錄本身為準。
- 用戶拒絕初始化或 constitution：記錄推遲項、交還控制權，不反覆催促。

## 禁止事項

- 不做 git push / remote 操作及任何破壞性命令；初始化只建本地倉庫與空文件。
