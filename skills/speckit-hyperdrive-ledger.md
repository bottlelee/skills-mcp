---
scope: global
version: 6
created: '2026-12-30T16:46:28.148749+00:00'
updated: '2026-12-31T17:12:15.130657+00:00'
name: speckit-hyperdrive-ledger
description: speckit-hyperdrive 的台賬格式契約與指標記錄機制——需要 append 或重放 events.jsonl／open-questions.jsonl、rename subagent 會話（會話命名）、批量 metrics 回填、重建 run 最終態（fold 重放）、或遇到舊 runs.jsonl 時載入。事件 payload schema、枚舉與協議在此；編排政策（何時記、如何路由、如何裁決）一律以 speckit-hyperdrive 為準。
tags:
- speckit
- ledger
- hyperdrive
depends_on:
- opencode-session-metrics
---







# speckit-hyperdrive-ledger

speckit-hyperdrive 的台賬格式契約與指標記錄機制。本 skill 只回答「記錄長什麼樣、怎麼寫、怎麼讀回」；所有政策問題（何時記、什麼算完成、如何路由）由 speckit-hyperdrive 回答。

## 適用場景

- append 或重放 `<feature-dir>/events.jsonl`（run 事件）或 `open-questions.jsonl`。
- rename subagent 會話（會話命名）或做批量 metrics 回填。
- 重建 run 最終態（fold 重放），或遇到舊格式 `runs.jsonl`。

## events.jsonl（run 的唯一權威台賬）

每行一個 JSON：`{event_id（e0001 遞增）、at、run_id、stage、type、payload}`。append-only：一切「回填」都以 append 新事件實現，永不修改或刪除舊行。

七類事件與 payload 契約：

| type | 寫入時機 | payload |
|---|---|---|
| `run_dispatched` | 每次 dispatch subagent 前（就地同步） | skill、task_id、round、anchor{artifacts,summary}、constitution_hash、skill_version、agent、model（`str | null`）、blocked_by?（並行依賴閘：阻塞任務的 task_id 清單，無則省略） |
| `session_bound` | dispatch 返回 sessionID 時 | session_id、named、title |
| `state_transition` | 每次狀態機合法轉換 | from、to、trigger、evidence? |
| `metrics_backfilled` | 批量回填每條 | session_id、ended_at、duration_s、tokens{input,output,reasoning,cache_read}、notes |
| `commit_landed` | commit 核驗通過後 | sha/anchor、integrate?（並行整合：{branch, integrated:true}，串行省略） |
| `recovery_scan` | 恢復掃描時 | findings |
| `ledger_migrated` | 舊格式 feature 首次建立事件時 | source、rows |

`model` 契約形態：`str | null`——機械 dispatch 實踐全數 null（004 實測 77/77）；server enforcement 對齊屬 004 T24 F6／retrospective A5 修復 batch（對齊前經工具記錄須傳非 null model 字串）。

示例（一個 run 的完整生命週期；最終態＝按 run_id 重放 fold）：

```json
{"event_id":"e0001","at":"2026-12-24T10:00:00Z","run_id":"r007","stage":"plan","type":"run_dispatched","payload":{"skill":"/speckit.plan","task_id":null,"round":1,"anchor":{"artifacts":[],"summary":"初版 plan：4 模塊、2 處技術選型待定"}}}
{"event_id":"e0002","at":"2026-12-24T10:00:04Z","run_id":"r007","stage":"plan","type":"session_bound","payload":{"session_id":"ses_abc123","named":true,"title":"r007·plan"}}
{"event_id":"e0003","at":"2026-12-24T10:00:04Z","run_id":"r007","stage":"plan","type":"state_transition","payload":{"from":"pending","to":"running","trigger":"session-bound"}}
{"event_id":"e0004","at":"2026-12-24T10:06:52Z","run_id":"r007","stage":"plan","type":"metrics_backfilled","payload":{"session_id":"ses_abc123","ended_at":"2026-12-24T10:06:52Z","duration_s":412,"tokens":{"input":81234,"output":3210,"reasoning":1500,"cache_read":40960},"notes":""}}
{"event_id":"e0005","at":"2026-12-24T10:20:00Z","run_id":"r007","stage":"plan","type":"state_transition","payload":{"from":"running","to":"verified","trigger":"gate-pass","evidence":"gate-json gate=PASS blocking=0"}}
```

**fold 定義**：status 取最後一條 `state_transition.to`；ended_at/duration_s/tokens 取最後一條 `metrics_backfilled`；session_id 取 `session_bound`。狀態機枚舉 pending | running | verified | failed | cancelled——合法轉換與終態不可變由 speckit-hyperdrive 規則 4 定義；`stage` 枚舉見下節 open-questions（同一套）。token 字段語義對齊 OTel GenAI semconv（gen_ai.usage.*）。

**append 後驗證**：每次 append 後立即驗證目標 jsonl 逐行可解析為 JSON、event_id 全域唯一且符合 `^e\d{4}$`（run_id 如有則 `^r\d{3}$`）、且 envelope 欄位（stage／type）在本 skill 枚舉集內——events.jsonl 與 open-questions.jsonl 兩檔同查。manual append 路徑繞過 server 全部驗證——驗證必須覆蓋 envelope 全維度（可解析／唯一／格式／枚舉集），不是子集。（004 教訓：event 行曾被誤寫入 open-questions.jsonl；r087 記賬 stage=retrospective 漂移曾依 T25 修復；T28：manual 腳本計數器格式寫入 74 條五位 event_id（e00153–e00390）違 `^e\d{4}$`、致 fold fail-closed（data-model §6 class-3 corrupt）——feature 自身台賬不可讀、commit 後才發覺、依 A12/N2 正規化修復。append-only 歷史行不改寫，誤寫靠寫點驗證防範與捕捉）

## open-questions.jsonl

示例：

```json
{"oq_id":"OQ-003","stage":"plan","asked_at":"2026-12-24T10:20:00Z","question":"導出是否需要支持增量模式？","origin":{"category":"requirement-gap","trigger":"spec.md 未給出數據量級假設，plan 必須選定存儲與導出策略","source_artifact":"specs/003-x/spec.md"},"options":[{"label":"全量","recommended":false},{"label":"增量","recommended":true}],"resolution":{"chosen":"增量","by":"hyperdrive-auto","rationale":""},"prompt_fix_candidate":"specify 階段 prompt 增加默認契約：數據量級未指明時按增量設計並寫入 Assumptions"}
```

- `stage` 枚舉（14 值）：specify | boxer-check-specify | clarify | plan | boxer-check-plan | tasks | boxer-check-tasks | implement | boxer-accept | triage | summary | precheck | metrics | retro——跨階段機械 run（precheck 檢查、metrics 回填、retro／summary 覆盤）必須使用對應新值，不得借用最近階段值；server validation 枚舉與 corrupt-line 格式檢查同用此 14 值集（004 feature OQ-001/T15/T22 裁決；11 值回拷會使使用新值的台賬自我 corrupt）
- `origin.category` 枚舉：requirement-gap | terminology-ambiguity | tech-choice | scope-boundary | missing-default | acceptance-relaxation | gate-malformed
- `prompt_fix_candidate` 必填；append-only。

## 會話命名機制

dispatch 返回 sessionID 的同一時刻（與 append session_bound 並行）rename 該會話：

`opencode api session.update --param sessionID=<session_id> -d '{"title":"…"}'`

- 標題＝`{run_id}·{stage}`；implement 階段的任務另附任務編號與簡名（例：`r041·implement/T023-restore-seed`）
- 只編碼身份、不編碼狀態：欄位與 events.jsonl 的 run_id/stage/anchor 一一對應、可雙向互查；標題 ≤50 字元（TUI 截斷顯示）
- rename 失敗：該條 session_bound 記 named=false，不阻塞 dispatch 與後續流程（同批量回填的降級模式）
- rename 結果驗證：`opencode api session.get --param sessionID=<id>` 回傳包裹於 `{data:{...}}`——須讀 `.data.title`（頂層無 `title` 欄位；直接取 `.title` 恆為 None，導致 named=false 誤報——004 r001/r002 實例）；誤報行保留不改寫（append-only），僅修驗證方法

## 批量 metrics 回填協議

- 時機：每個 gate 通過時（裁決後、commit 前）與每個 implement 任務批次邊界；收尾前做最後一次回填，確保全部已 dispatch 的 run 都有 metrics_backfilled 或 null+notes
- 機制：dispatch 一個 metrics subagent，載入 skill `opencode-session-metrics`（resource：`skills://skill/global/opencode-session-metrics`），按其步驟執行，argv $1＝subagent sessionID；傳入該批全部待回填 sessionID，它逐 id 各執行一次 stage-1（只按 id 查單行、不做全表掃描），回傳多行 JSON
- 寫回：orchestrator 逐條 append metrics_backfilled 事件——status 不由回填改動：終態只經狀態機轉換，metrics 不改狀態
- 降級：單 id 失敗僅該條記 null + notes 註明原因，不阻塞其他條與整批

## workflow 記錄工具（004 已交付）

004 交付（f66e737）的三個 workflow 工具是手動 shell append 之外的首選讀寫入口——envelope 由 server 端 assigned（caller 不傳 `event_id`／`at`），冪等、狀態機與 corrupt 檢查內建：

- `workflow_record_event`——記錄七類事件（payload 契約見本 skill events.jsonl 節表格）
- `workflow_parse_gate`——解析 gate-json、fail-closed（severity enforcement 枚舉 {CRITICAL,HIGH,MEDIUM,LOW}）
- `workflow_query_metrics`——fold 重放＋metrics 查詢（唯讀；missing ledger 回 `ledger_present:false` 空結果而非錯誤）

工具不可用或被拒時回退手動 shell append——append 後驗證紀律仍適用、且須覆蓋全維度（可解析／唯一／event_id 格式／stage·type 枚舉集——T28 教訓：manual 路徑無 server 驗證兜底）。

## 恢復與 lazy 遷移

中斷恢復（新會話接手或進程重啟）後先按 fold 定義重放 `events.jsonl` 重建各 run 狀態、再判 run 形態：(a) 有後續事件、無終態（如僅 `session_bound`）→ metrics 缺失態；(b) `run_dispatched` 後再無任何事件→中斷態；(c) commit 存在但無 `commit_landed`→commit 記錄缺失。掃描結論記 `recovery_scan` 事件（payload.findings）；恢復只修正狀態，永不重執行已完成的副作用。(a)/(b) 的用戶裁決閘（續等或標 failed）見 speckit-hyperdrive 規則 14。

**lazy 遷移合成規則**：續跑舊格式 feature（有 runs.jsonl、無 events.jsonl）——由舊行合成事件：每行→`run_dispatched`＋`pending→running`＋如有數據則 `metrics_backfilled`＋終態轉換（`ok`/`verified`→`verified`、`null`/`error`→`failed`）；殘留 running 的行不給終態、留待 recovery_scan 分流；寫一條 `ledger_migrated` 總事件（payload={source,rows}）；再將 `runs.jsonl` 改名 `runs.jsonl.pre-es.bak` 保留（不刪除）。

## 舊格式兼容

舊 feature 目錄的 `runs.jsonl` / `runs.jsonl.pre-es.bak` 為只讀舊格式（每行一個 JSON，`status=ok` 等同 `verified`），orchestrator 不寫入；speckit-summary 雙讀（events.jsonl 重放優先、無則回退 runs.jsonl）。lazy 遷移的合成規則見本 skill §恢復與 lazy 遷移。

## 禁止事項

- append-only：events.jsonl / open-questions.jsonl 的歷史行永不修改、回填或刪除——一切補全以 append 新事件實現。
- 本 skill 只承載格式與機制：政策變更（何時記、路由、裁決）經兩階段 propose 改 speckit-hyperdrive，不在本 skill 添加編排條款。
