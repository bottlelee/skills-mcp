---
scope: global
version: 7
created: '2026-12-23T17:57:04.957599+00:00'
updated: '2026-12-30T17:14:05.869194+00:00'
name: speckit-summary
description: Spec Kit feature 覆盤審計——聚合 feature-dir 的 events.jsonl（新台賬）或 runs.jsonl（舊 feature 台賬）/ open-questions.jsonl / triage-log.md 產出 retrospective.md（執行效率、OQ 根因聚類→prompt 改進清單、plan 設計準確度、action items；每條改進建議綁定證據），可選將可遷移教訓推送 ontology-mcp。speckit-hyperdrive 收尾後或用戶要求覆盤某 feature 時調用。
tags:
- speckit
- retro
- audit
---








## 適用場景

- `speckit-hyperdrive` 跑完一個 feature 全流程後的覆盤審計（也可中途做階段性覆盤）。
- 用戶問「覆盤這個 feature / OQ 為什麼多 / plan 準不準 / 哪個階段最燒 tokens」。

## 前置條件

- `<feature-dir>` 下物料：`events.jsonl`（新台賬，speckit-hyperdrive v16+ 產出）或 `runs.jsonl`（舊 feature 台賬，雙讀兼容）、`open-questions.jsonl`（speckit-hyperdrive 產出，字段契約見 `speckit-hyperdrive-ledger`）、`triage-log.md`、`hyperdrive-state.md` 及 spec/plan/tasks 產物。缺料時在報告中標註受影響小節，不用虛構數據補位。
- ontology-mcp 接入為可選項：不可用時跳過推送，原因寫入報告 §7。

## 步驟

1. **聚合**：解析 run 台賬——有 `events.jsonl`：按 run_id 重放 fold 重建每個 run 最終態（status 取最後一條 state_transition；ended_at/duration_s/tokens 取最後一條 metrics_backfilled；session_id 取 session_bound）；僅有 `runs.jsonl`（舊 feature）：直接解析舊格式（其 `status=ok` 等同 `verified`）。產出 per-stage 時長/tokens/輪次/重派率/並行利用情況；報告頭部註明數據來源（events 重放或 runs.jsonl 直讀）；解析 open-questions.jsonl → 按 origin.category 聚類；交叉 triage-log.md 的 strike 史與 known-issues。完成判據：每張聚合表標明數據覆蓋率（如 tokens 回填成功率）。
2. **歸因分析與自動分析**：將每個 boxer/triage finding 歸因到 spec|plan|tasks|code 四源之一，計算 plan 準確度佔比與 spec→plan 偏離率；濃縮 OQ top 根因模式——合併同類 prompt_fix_candidate，每條模式產出一個具體的 prompt 改寫文本（可直接粘進目標 skill/命令）。**自動分析**（重放 events.jsonl fold，交叉 OQ 與 triage-log）：per-stage 時長/tokens 均值與分佈、重派率、gate 失敗模式聚類（按 triage category）、預算消耗核對。**Agent 配置成本品質分析**：run_dispatched 的 agent／model 欄位 join metrics_backfilled 與裁決結果，按配置聚合——成本（tokens／duration 均值）×品質（一次 gate 通過率、重派率、findings 率），產出配置對比表與路由調整建議（供 speckit-hyperdrive 規則 17 落點）；單配置樣本 <3 個 run 時只列數據、不下結論。**每條改進建議必須引用證據**（run_id／oq_id／指紋／測試節點 id）；無證據的觀察放「記錄」不放 Action Items。
3. **生成 `<feature-dir>/retrospective.md`**，固定七節＋審計附錄：① Executive Summary（≤10 行：總時長/總 tokens/返工輪次/OQ 數/strike 數/總體結論）② 執行效率（per-stage 聚合表 + 最長板分析；implement 階段附 per-task 明細表——Txx、時長、tokens、重派次數；agent 配置對比表——配置|run 數|成本均值|品質指標）③ Open Questions 分析（category 聚類 → top 根因 → prompt 改進清單，每條含改寫文本與目標 skill/命令）④ Plan 設計準確度（四源歸因佔比、偏離率、tasks 溯源缺口數）⑤ 質量與遺留（strike 史、known-issues、驗收結論）⑥ Action Items（每條：建議 | owner（具體到 skill/命令/prompt）| 預期效果 | 可驗證判據）⑦ Ontology 推送記錄。**審計附錄**（完整 feature 執行報告）：A. 全 run 清單——按時間序每 run 一行（run_id／skill／stage／round／agent·model／終態／duration／tokens），數據全部來自 events fold，不虛構；B. Workflow 可視化——mermaid flowchart 呈現任務 DAG（depends_on/blocked_by 邊）、實際執行態（verified/failed/cancelled 著色）與失敗回退路徑（triage rework 邊標 category）。舊 feature（無 agent/model 與 depends_on 數據）對應欄位記 n/a、DAG 以 tasks.md 順序退化呈現。
4. **Ontology 推送**（接入時執行）：先 ontology_search 確認既有 about/tags label 並復用；報告 §3/§6 中可遷移教訓 → `experience_record(kind=lesson)`（一條一個 record，summary ≤500 字，detailMarkdown 放完整上下文）；重大路由裁決（如三振後用戶決定）→ kind=decision；值得復用的效率數據點 → kind=task_trace。`batchId=hyperdrive-<feature>-retro-<YYYYMMDD>`；sourceRefs 只用 feature-dir 內相對路徑。提交後 experience_status 校驗：全綠 → review_promote 過審；任何 flagged/rejected → 留隊人工處理，處置建議寫入報告 §7。
5. **收尾**：推送結果（batchId/kind 分佈/審核狀態或跳過原因）寫回 retrospective.md §7；record_skill_run(outcome, notes)。完成判據：七節＋審計附錄齊備、無虛構數據、每個 action item 都有可驗證判據、mermaid 區塊語法可渲染。

## 常見陷阱 / 例外處理

- tokens 字段缺失（opencode-session-metrics 查詢失敗、或源數據不落庫的行——如 cancelled dispatch 的 session）：效率分析以 duration/輪次/取消數為準，表格標註覆蓋率，不靜默丟行。「源限制」與「查詢失敗」性質不同要分開標記：前者是覆蓋率上限（本批實測 75/80），後者應先修查詢側再覆盤（2026-12 OpenCode session→session_v2 遷移使舊版 metrics skill 全批 not_found，即此類）。
- OQ 樣本過少（<3 條）：不做聚類斷言，逐條敘述並註明樣本量不足，避免過度歸因。
- ontology-mcp **batchId 語義**：一次 experience_record 調用只把「一條內容」綁定到一個 batchId——推送多條教訓須各自使用獨立 batchId（建議結尾加 -l1/-l2/-t1 類後綴）；同 id 重提交不同內容會以 batch_id_conflict 拒絕。被 rejected/conflict 的提交同樣持久佔用該 id（immutable history），修正後重試必須換新 id。
- ontology-mcp **標籤解析**：tags/about 傳裸標籤可能因詞彙目錄中概念 prefLabel 為空而無法解析，被 label-resolution gate 整批拒絕。提交前先 ontology_search(kinds=["vocabulary_concept"]) 確認術語；必要時直接傳完整概念 IRI（如 https://onto.example.org/vocab/practice-areas#…）。不要自造標籤，也不要假設 search 回顯的 IRI 片段等於可解析 prefLabel。

## 禁止事項

- 不改寫任何台賬或階段產物——覆盤只讀分析，唯一新產出是 retrospective.md。（用戶明示指示的獨立 bookkeeping 操作不屬本技能行為；若先於覆盤執行，在報告頭部如實披露兩者的順序與界線。）
- 不向 ontology 推送密鑰、憑據或 feature-dir 之外的敏感路徑；sourceRefs 僅限 feature-dir 相對路徑。
