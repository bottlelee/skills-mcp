---
scope: global
version: 3
created: '2026-12-30T16:46:28.148749+00:00'
updated: '2026-12-30T17:14:05.834695+00:00'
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
| `run_dispatched` | 每次 dispatch subagent 前（就地同步） | skill、task_id、round、anchor{artifacts,summary}、constitution_hash、skill_version、agent、model、blocked_by?（並行依賴閘：阻塞任務的 task_id 清單，無則省略） |
| `session_bound` | dispatch 返回 sessionID 時 | session_id、named、title |
| `state_transition` | 每次狀態機合法轉換 | from、to、trigger、evidence? |
| `metrics_backfilled` | 批量回填每條 | session_id、ended_at、duration_s、tokens{input,output,reasoning,cache_read}、notes |
| `commit_landed` | commit 核驗通過後 | sha/anchor、integrate?（並行整合：{branch, integrated:true}，串行省略） |
| `recovery_scan` | 恢復掃描時 | findings |
| `ledger_migrated` | 舊格式 feature 首次建立事件時 | source、rows |

示例（一個 run 的完整生命週期；最終態＝按 run_id 重放 fold）：

```json
{"event_id":"e0001","at":"2026-12-24T10:00:00Z","run_id":"r007","stage":"plan","type":"run_dispatched","payload":{"skill":"/speckit.plan","task_id":null,"round":1,"anchor":{"artifacts":[],"summary":"初版 plan：4 模塊、2 處技術選型待定"}}}
{"event_id":"e0002","at":"2026-12-24T10:00:04Z","run_id":"r007","stage":"plan","type":"session_bound","payload":{"session_id":"ses_abc123","named":true,"title":"r007·plan"}}
{"event_id":"e0003","at":"2026-12-24T10:00:04Z","run_id":"r007","stage":"plan","type":"state_transition","payload":{"from":"pending","to":"running","trigger":"session-bound"}}
{"event_id":"e0004","at":"2026-12-24T10:06:52Z","run_id":"r007","stage":"plan","type":"metrics_backfilled","payload":{"session_id":"ses_abc123","ended_at":"2026-12-24T10:06:52Z","duration_s":412,"tokens":{"input":81234,"output":3210,"reasoning":1500,"cache_read":40960},"notes":""}}
{"event_id":"e0005","at":"2026-12-24T10:20:00Z","run_id":"r007","stage":"plan","type":"state_transition","payload":{"from":"running","to":"verified","trigger":"gate-pass","evidence":"gate-json gate=PASS blocking=0"}}
```

**fold 定義**：status 取最後一條 `state_transition.to`；ended_at/duration_s/tokens 取最後一條 `metrics_backfilled`；session_id 取 `session_bound`。狀態機枚舉 pending | running | verified | failed | cancelled——合法轉換與終態不可變由 speckit-hyperdrive 規則 4 定義；`stage` 枚舉見下節 open-questions（同一套）。token 字段語義對齊 OTel GenAI semconv（gen_ai.usage.*）。

## open-questions.jsonl

示例：

```json
{"oq_id":"OQ-003","stage":"plan","asked_at":"2026-12-24T10:20:00Z","question":"導出是否需要支持增量模式？","origin":{"category":"requirement-gap","trigger":"spec.md 未給出數據量級假設，plan 必須選定存儲與導出策略","source_artifact":"specs/003-x/spec.md"},"options":[{"label":"全量","recommended":false},{"label":"增量","recommended":true}],"resolution":{"chosen":"增量","by":"hyperdrive-auto","rationale":""},"prompt_fix_candidate":"specify 階段 prompt 增加默認契約：數據量級未指明時按增量設計並寫入 Assumptions"}
```

- `stage` 枚舉：specify | boxer-check-specify | clarify | plan | boxer-check-plan | tasks | boxer-check-tasks | implement | boxer-accept | triage | summary
- `origin.category` 枚舉：requirement-gap | terminology-ambiguity | tech-choice | scope-boundary | missing-default | acceptance-relaxation | gate-malformed
- `prompt_fix_candidate` 必填；append-only。

## 會話命名機制

dispatch 返回 sessionID 的同一時刻（與 append session_bound 並行）rename 該會話：

`opencode api session.update --param sessionID=<session_id> -d '{"title":"…"}'`

- 標題＝`{run_id}·{stage}`；implement 階段的任務另附任務編號與簡名（例：`r041·implement/T023-restore-seed`）
- 只編碼身份、不編碼狀態：欄位與 events.jsonl 的 run_id/stage/anchor 一一對應、可雙向互查；標題 ≤50 字元（TUI 截斷顯示）
- rename 失敗：該條 session_bound 記 named=false，不阻塞 dispatch 與後續流程（同批量回填的降級模式）

## 批量 metrics 回填協議

- 時機：每個 gate 通過時（裁決後、commit 前）與每個 implement 任務批次邊界；收尾前做最後一次回填，確保全部已 dispatch 的 run 都有 metrics_backfilled 或 null+notes
- 機制：dispatch 一個 metrics subagent，載入 skill `opencode-session-metrics`（resource：`skills://skill/global/opencode-session-metrics`），按其步驟執行，argv $1＝subagent sessionID；傳入該批全部待回填 sessionID，它逐 id 各執行一次 stage-1（只按 id 查單行、不做全表掃描），回傳多行 JSON
- 寫回：orchestrator 逐條 append metrics_backfilled 事件——status 不由回填改動：終態只經狀態機轉換，metrics 不改狀態
- 降級：單 id 失敗僅該條記 null + notes 註明原因，不阻塞其他條與整批

## 舊格式兼容

舊 feature 目錄的 `runs.jsonl` / `runs.jsonl.pre-es.bak` 為只讀舊格式（每行一個 JSON，`status=ok` 等同 `verified`），orchestrator 不寫入；speckit-summary 雙讀（events.jsonl 重放優先、無則回退 runs.jsonl）。lazy 遷移的合成規則見 speckit-hyperdrive 規則 14。

## 禁止事項

- append-only：events.jsonl / open-questions.jsonl 的歷史行永不修改、回填或刪除——一切補全以 append 新事件實現。
- 本 skill 只承載格式與機制：政策變更（何時記、路由、裁決）經兩階段 propose 改 speckit-hyperdrive，不在本 skill 添加編排條款。
