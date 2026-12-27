---
scope: global
version: 2
created: '2026-12-23T17:57:04.957599+00:00'
updated: '2026-12-24T23:31:27.303614+00:00'
name: speckit-summary
description: Spec Kit feature 覆盤審計——聚合 feature-dir 的 runs.jsonl / open-questions.jsonl / triage-log.md 產出 retrospective.md（執行效率、OQ 根因聚類→prompt 改進清單、plan 設計準確度、action items），可選將可遷移教訓推送 ontology-mcp。speckit-hyperdrive 收尾後或用戶要求覆盤某 feature 時調用。
tags:
- speckit
- retro
- audit
---



## 適用場景

- `speckit-hyperdrive` 跑完一個 feature 全流程後的覆盤審計（也可中途做階段性覆盤）。
- 用戶問「覆盤這個 feature / OQ 為什麼多 / plan 準不準 / 哪個階段最燒 tokens」。

## 前置條件

- `<feature-dir>` 下物料：`runs.jsonl`、`open-questions.jsonl`（speckit-hyperdrive 產出，字段契約見其「台賬格式」節）、`triage-log.md`、`hyperdrive-state.md` 及 spec/plan/tasks 產物。缺料時在報告中標註受影響小節，不用虛構數據補位。
- ontology-mcp 接入為可選項：不可用時跳過推送，原因寫入報告 §7。

## 步驟

1. **聚合**：解析 runs.jsonl → per-stage 時長/tokens/輪次/重派率/並行利用情況；解析 open-questions.jsonl → 按 origin.category 聚類；交叉 triage-log.md 的 strike 史與 known-issues。完成判據：每張聚合表標明數據覆蓋率（如 tokens 回填成功率）。
2. **歸因分析**：將每個 boxer/triage finding 歸因到 spec|plan|tasks|code 四源之一，計算 plan 準確度佔比與 spec→plan 偏離率；濃縮 OQ top 根因模式——合併同類 prompt_fix_candidate，每條模式產出一個具體的 prompt 改寫文本（可直接粘進目標 skill/命令）。
3. **生成 `<feature-dir>/retrospective.md`**，固定七節：① Executive Summary（≤10 行：總時長/總 tokens/返工輪次/OQ 數/strike 數/總體結論）② 執行效率（per-stage 聚合表 + 最長板分析；implement 階段附 per-task 明細表——Txx、時長、tokens、重派次數）③ Open Questions 分析（category 聚類 → top 根因 → prompt 改進清單，每條含改寫文本與目標 skill/命令）④ Plan 設計準確度（四源歸因佔比、偏離率、tasks 溯源缺口數）⑤ 質量與遺留（strike 史、known-issues、驗收結論）⑥ Action Items（每條：建議 | owner（具體到 skill/命令/prompt）| 預期效果 | 可驗證判據）⑦ Ontology 推送記錄。
4. **Ontology 推送**（接入時執行）：先 ontology_search 確認既有 about/tags label 並復用；報告 §3/§6 中可遷移教訓 → `experience_record(kind=lesson)`（一條一個 record，summary ≤500 字，detailMarkdown 放完整上下文）；重大路由裁決（如三振後用戶決定）→ kind=decision；值得復用的效率數據點 → kind=task_trace。`batchId=hyperdrive-<feature>-retro-<YYYYMMDD>`；sourceRefs 只用 feature-dir 內相對路徑。提交後 experience_status 校驗：全綠 → review_promote 過審；任何 flagged/rejected → 留隊人工處理，處置建議寫入報告 §7。
5. **收尾**：推送結果（batchId/kind 分佈/審核狀態或跳過原因）寫回 retrospective.md §7；record_skill_run(outcome, notes)。完成判據：七節齊備、無虛構數據、每個 action item 都有可驗證判據。

## 常見陷阱 / 例外處理

- tokens 字段缺失（stage-1 回填失敗的行）：效率分析以 duration 為準，表格標註覆蓋率，不靜默丟行。
- OQ 樣本過少（<3 條）：不做聚類斷言，逐條敘述並註明樣本量不足，避免過度歸因。

## 禁止事項

- 不改寫任何台賬或階段產物——覆盤只讀分析，唯一新產出是 retrospective.md。
- 不向 ontology 推送密鑰、憑據或 feature-dir 之外的敏感路徑；sourceRefs 僅限 feature-dir 相對路徑。
