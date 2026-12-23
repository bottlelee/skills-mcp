---
scope: global
version: 2
created: '2026-12-23T10:31:14.488138+00:00'
updated: '2026-12-23T16:56:48.568350+00:00'
name: speckit-hyperdrive
description: Spec Kit 全工作流編排器——串聯 specify→plan→tasks→implement，每階段產物交由 speckit-boxer 對抗驗證、speckit-triage 裁決回退；所有執行 dispatch 給 subagent 並注入 constitution.md。觸發：用戶調用 speckit-hyperdrive，或輸入含魔法詞 HYPERDRIVE / HYPERDRIVE ON（進全自動模式）；HYPERDRIVE OFF 退出自動模式。
tags:
- speckit
- orchestrator
- workflow
depends_on:
- speckit-boxer
- speckit-precheck
- speckit-triage
- speckit-specify
- speckit-clarify
- speckit-plan
- speckit-tasks
- speckit-implement
- speckit-constitution
---


## 適用場景

- 用戶想從 feature 想法一路走到代碼實現，且要求 Spec Kit 全流程帶對抗質檢。
- 輸入出現 `HYPERDRIVE` 或 `HYPERDRIVE ON` → 進入本 skill 的全自動模式（所有 open questions 自動採納建議項）。

## 基線角色

純 orchestrator：只做 dispatch、驗證路由與狀態追蹤，任何階段產物都不 inline 親手產生。全部實際工作 dispatch 給 subagent 執行。

## 全局規則

1. **Constitution 注入**：每個 subagent prompt 必須附 `.specify/memory/constitution.md` 全文；讀不到即中止並交還用戶。
2. **並行上限**：默認隊列深度 1（同一時刻只跑一個 subagent）；僅當用戶明示最大並行數 N>1 時按批 dispatch。
3. **HYPERDRIVE 模式**：默認 OFF。ON → open questions 一律採納建議項、不停下等確認；OFF/未給 → 每階段 gate 停下等用戶批准。魔法詞可在流程中隨時發送，OFF 自下一個 gate 起生效。全自動不豁免「三振出局」與驗收裁決——這兩處仍必須停下來請示用戶。
4. **狀態台賬**：維護 `<feature-dir>/hyperdrive-state.md`（當前階段、模式、各階段輪次），供斷點續跑與覆盤。

## 步驟

1. **前置檢查**：載入 skill `speckit-precheck`，dispatch 一個 subagent 執行；有 ❌ 項按其引導修復後再繼續。完成判據：四項全部 ✅。
2. **Specify**：dispatch subagent 執行 /speckit.specify <用戶輸入> 產出 spec.md → 另 dispatch `speckit-boxer` 驗證（參照物＝用戶原始訴求 + constitution）。通過→下一階段；不通過→findings 送 `speckit-triage`，按其裁決回退：需求含糊用 /speckit.clarify 修正後重驗，否則重回 specify。
3. **Plan**：dispatch subagent 執行 /speckit.plan 產出 plan.md → `speckit-boxer` 驗證（參照物＝spec.md，嚴格對齊；偏離 spec 即 finding）。
4. **Tasks**：dispatch subagent 執行 /speckit.tasks 產出 tasks.md → `speckit-boxer` 驗證（參照物＝plan.md：任務可溯源、覆蓋完整、無憑空新增）。
5. **Implement**：tasks 通過 gate 後 dispatch subagent 執行 /speckit.implement，按其並行上限分批派發；全部任務完成 → `speckit-boxer` 終驗：代碼逐條對照 spec.md / plan.md / tasks.md + constitution 合規條款。
6. **收尾**：驗收不合格 → triage 裁決回退到哪一步（strike 計數繼續累计）；通過或用戶接納遺留問題後，回填 precheck 承諾的 AGENTS.md / README.md 內容，輸出產物清單 + 已知問題 + strike 史，並 record_skill_run。

## 常見陷阱 / 例外處理

- subagent 回報「完成」但產物缺漏：orchestrator 只核驗文件與勾選清單的存在性，不合格就重派；不親手補寫內容。
- 長流程上下文耗盡：以 hyperdrive-state.md + triage-log.md 為準，新 subagent 可從台賬接手。

## 禁止事項

- 不 inline 產出任何階段產物；不跳過任何階段或其 validator。
- 三振出局後未獲用戶裁決前，不自動繼續推進。
