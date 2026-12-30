---
scope: global
version: 15
created: '2026-12-23T10:31:14.488138+00:00'
updated: '2026-12-30T14:29:18.003026+00:00'
name: speckit-hyperdrive
description: Spec Kit 全工作流編排器——串聯 specify→plan→tasks→implement，每階段產物交由 speckit-boxer 對抗驗證、speckit-triage 裁決回退；所有執行 dispatch 給 subagent 並按需注入 constitution.md，全程記錄 runs/open-questions 台賬供覆盤。觸發：用戶調用 speckit-hyperdrive，或輸入含魔法詞 HYPERDRIVE / HYPERDRIVE ON（進全自動模式）；HYPERDRIVE OFF 退出自動模式。
tags:
- speckit
- orchestrator
- workflow
depends_on:
- speckit-boxer
- speckit-precheck
- speckit-triage
- speckit-git
- opencode-session-metrics
---







## 適用場景

- 用戶想從 feature 想法一路走到代碼實現，且要求 Spec Kit 全流程帶對抗質檢。
- 輸入出現 `HYPERDRIVE` 或 `HYPERDRIVE ON` → 進入本 skill 的全自動模式（所有 open questions 自動採納建議項）。

## 基線角色

純 orchestrator：只做 dispatch、驗證路由與狀態追蹤，任何階段產物都不 inline 親手產生。全部實際工作 dispatch 給 subagent 執行。

## 全局規則

1. **Constitution 按需注入**：dispatch 每個 subagent 時按任務性質注入 `.specify/memory/constitution.md`——設計、實作、驗收類任務附全文；台賬回填、指標查詢等機械性任務可只附 Core Principles 摘錄。讀不到即中止並交還用戶。
2. **並行上限**：默認隊列深度 1（同一時刻只跑一個 subagent）；僅當用戶明示最大並行數 N>1 時按批 dispatch。
3. **HYPERDRIVE 模式**：默認 OFF。ON → open questions 一律採納建議項、不停下等確認；OFF/未給 → 每階段 gate 停下等用戶批准。魔法詞可在流程中隨時發送，OFF 自下一個 gate 起生效。全自動不豁免「三振出局」與終驗失敗回退裁決——這兩處仍必須停下來請示用戶；唯「驗收條件調整審查」是用戶指定的委派項，見規則 10。
4. **狀態台賬**：維護 `<feature-dir>/hyperdrive-state.md`（當前階段、模式、各階段輪次），供斷點續跑與覆盤。
5. **記錄紀律**：每次 dispatch subagent 前，向 `<feature-dir>/runs.jsonl` append 一行骨架（run_id/stage/skill/started_at/anchor/round，status=running，session_id 於 dispatch 返回後補記）——骨架行必須就地同步寫入，不可外包或緩衝。
   **會話命名**：dispatch 返回 sessionID 的同一時刻（與台賬補記並行），rename 該 subagent 的會話標題為 `{run_id}·{stage}`；implement 階段的任務另附任務編號與簡名（例：`r041·implement/T023-restore-seed`）。Rename 機制：`opencode api session.update --param sessionID=<session_id> -d '{"title":"…"}'`。命名約定——只編碼身份、不編碼狀態：欄位與 runs.jsonl 的 run_id/stage/anchor 一一對應、可雙向互查；標題控制在 50 字元內（TUI 依 50 截斷顯示）。rename 失敗時該行記 null + notes 註明原因，不阻塞 dispatch 與後續流程（同批量回填的降級模式）。機械數據回填改**批量模式**：每個 gate 通過時（裁決後、規則 7 commit 前執行）與每個 implement 任務批次邊界，批量 dispatch 一個 metrics subagent 按附件腳本查詢該批全部待回填 running 行的 sessionID，統一回填 ended_at/status/tokens；中間過程只 append 新行、不逐 run 回填。單 id 失敗僅該行記 null + notes 註明原因，不阻塞其他行與整批。收尾前做最後一次批量回填，確保 runs.jsonl 無 `status=running` 殘留。任何 open question 產生時（clarify、gate 詢問、subagent 回報），**必須就地立即**向 `<feature-dir>/open-questions.jsonl` append 一條結構化記錄，`prompt_fix_candidate` 為必填——語義記錄由事發當下的上下文持有者產出，不等批量邊界。兩個台賬均 append-only；回填僅限補全自己剛寫入的 running 行。
6. **對抗裁決契約**：每階段產物由 dispatch 的 `speckit-boxer` 驗證；唯一的二元路由依據是其報告末尾的結構化裁決——```gate-json 區塊內的 JSON（`gate`/`blocking`/`findings`，schema 見 speckit-boxer 步驟 6）：`gate=PASS` 才推進，非阻塞項寫進該 run 的 anchor；`gate=FAIL` 則全部 findings 送 `speckit-triage` 處置，orchestrator 不自行二次裁量。**Fail-closed**：gate-json 區塊缺失、JSON 解析失敗、`gate` 與 `blocking` 不一致（PASS 但 blocking>0，或 FAIL 但 blocking=0）、或裁決與報告內文矛盾——一律視同 FAIL，向 `open-questions.jsonl` 記一條（`origin.category=gate-malformed`，prompt_fix_candidate 記殘片與失敗原因），隨 FAIL findings 一起送 triage。
7. **git 檢查點與 Commit 契約（統一時機）**：時序固定五步，前一步未過不得建立 commit——① 產物完成 → ② 獨立驗證通過（階段 gate `gate=PASS`，或 implement 批次 verifier 實跑綠，見規則 12）→ ③ 批量 metrics 回填（見規則 5；回填失敗記 null+notes，不阻塞 commit——metrics 不是驗證門）→ ④ 將當前產物與台賬按 `speckit-git` MEMORY 規範落成一個 commit，由被 dispatch 的 subagent 隨任務執行（prompt 中註明）→ ⑤ orchestrator 在新 gate 處核驗 commit 存在後才推進。驗證紅 → 不 commit，帶 findings 重派（round+1）。implement 每個任務批次一個 commit。
8. **證據紀律**：禁止幻想自證——任何作為推進或裁決依據的結論，必須有可信來源佐證（官方文檔、官方 repo、最佳實踐文章）；证据不足先做 research（檢索官方文档/官方仓库/可信来源），把來源鏈接記入該 run 的 anchor 或 notes；無法驗證的猜測只標記為假設，不得作為 gate 路由依據。
9. **溝通語言**：向用戶的描述默認使用通俗簡體中文，術語附一句話解釋；文風三則——**不廢話**（直擊重點，不客套、不重複）、**嚴謹**（結論有依據，數字與引用準確，不誇大不臆測）、**通俗易懂大白话**（優先短句與具體例子，少用抽象術語）。台賬字段與文件名保持英文（機器消費），說明文字可用中文。
10. **驗收紀律（禁止繞過測試）**：禁止擅自放寬驗收條件、測試斷言或驗證清單以讓測試或 gate 通過——刪用例、鬆斷言、跳檢查均屬之；執行 subagent 不得自行修改。確有必要調整時 → 回報「調整請求」（原條件→擬新條件→充分理由），向 `open-questions.jsonl` 記一條（`origin.category=acceptance-relaxation`）：常規模式停下請用戶裁決；HYPERDRIVE 全自動模式屬用戶指定委派——dispatch `speckit-boxer` 對照參照物審核正當性，規則 6 裁決 `gate=PASS` 才放行；駁回 → 維持原條件、按原條件返工並將理由記入台賬，同類問題第三次出現由三振出局請示用戶。**基準保留**：調整請求不論通過與否，原始驗收基準必須保留可追溯——測試用例清單與斷言文件不得整齊刪除或覆蓋，調整只能以增量 diff 出現，且原條件與新條件一併記入該 run 的 anchor；boxer 審核調整請求時對照原始基準核驗。本條不改變規則 3 的豁免項。
11. **工作目錄紀律**：所有 dispatch 的 subagent 與 orchestrator 自身均將 workdir 鎖定為當前工作目錄——未經用戶明確允許，不可跳出該目錄（讀寫、執行皆受限）；臨時檔案與中間產物一律建在 `<workdir>/.tmp` 下，不使用系統層級臨時目錄（如 /tmp）。
12. **完成判定契約**（不以自報為準）：任務是否完成，不得僅以 subagent 自報為準。三層——(a) 證據契約：宣稱完成前，報告必須附可復驗證據——所執行命令原文＋關鍵輸出行＋changed files 與行號錨點；RED-first 任務必附改動前的失敗證據，不接受只說 "all green"。(b) 機械核驗：orchestrator 逐任務獨立核對產物/錨點存在性（grep/md5 類機械操作不算親手產出），不合格即重派記 round+1。(c) 批次級獨立復跑：implement 每批 commit 前 dispatch 一個 verifier subagent 實跑該批全部相關測試——**verifier 唯讀**：不得修改被驗證的產物、測試與台賬，只回報 findings；發現其改動 → 該批驗證作廢、重派並記一條 open-questions。綠了才寫 runs.jsonl `status=ok`、才落規則 7 的 commit；紅了不 commit，帶 findings 重派。「自報完成但復驗失敗」按批次向 `speckit-triage` 登録指紋，同一模式第三次出現即三振出局請示用戶（不屬規則 3 豁免項）。

13. **Prompt 改進落點紀律**：覆盤與 gate findings 產出的 `prompt_fix_candidate`、以及由它們派生的任何流程/prompt 改進，一律落到技能層——優先補充進本 skill 或相關技能（speckit-boxer / speckit-triage / speckit-precheck / speckit-summary 等）的條款，經 MCP `propose_skill_change` → 用戶同意 → `apply_skill_change` 兩階段寫入。**禁止修改 Spec Kit 官方文件**（`.opencode/commands/speckit-*.md`、`.specify/` 下的模板/腳本/memory）——這些由上游版本升級託管，本地改動會被升級覆蓋；orchestrator 對官方資產只讀不寫。改進確需觸及上游行為時，在 open-questions 記一條外部建議（origin.category=requirement-gap，resolution 註明 out-of-repo），不在本倉實作。

## 台賬格式（每行一個 JSON）

runs.jsonl 示例（回填後）：
```json
{"run_id":"r007","stage":"plan","skill":"/speckit.plan","session_id":"ses_abc123","started_at":"2026-12-24T10:00:00Z","ended_at":"2026-12-24T10:06:52Z","duration_s":412,"status":"ok","round":1,"anchor":{"artifacts":["specs/003-x/plan.md"],"summary":"初版 plan：4 模塊、2 處技術選型待定"},"tokens":{"input":81234,"output":3210,"reasoning":1500,"cache_read":40960},"notes":""}
```

open-questions.jsonl 示例：
```json
{"oq_id":"OQ-003","stage":"plan","asked_at":"2026-12-24T10:20:00Z","question":"導出是否需要支持增量模式？","origin":{"category":"requirement-gap","trigger":"spec.md 未給出數據量級假設，plan 必須選定存儲與導出策略","source_artifact":"specs/003-x/spec.md"},"options":[{"label":"全量","recommended":false},{"label":"增量","recommended":true}],"resolution":{"chosen":"增量","by":"hyperdrive-auto","rationale":""},"prompt_fix_candidate":"specify 階段 prompt 增加默認契約：數據量級未指明時按增量設計並寫入 Assumptions"}
```

- `stage` 枚舉：specify | boxer-check-specify | clarify | plan | boxer-check-plan | tasks | boxer-check-tasks | implement | boxer-accept | triage | summary
- `origin.category` 枚舉：requirement-gap | terminology-ambiguity | tech-choice | scope-boundary | missing-default | acceptance-relaxation | gate-malformed
- token 字段語義對齊 OTel GenAI semconv（gen_ai.usage.*）；回填失敗記 null 並在 notes 註明原因，不阻塞流程。

## 步驟

1. **前置檢查**：載入 skill `speckit-precheck`，dispatch 一個 subagent 執行；有 ❌ 項按其引導修復後再繼續。完成判據：四項全部 ✅。
2. **Specify**：dispatch subagent 執行 /speckit.specify <用戶輸入> 產出 spec.md → 另 dispatch `speckit-boxer` 驗證（參照物＝用戶原始訴求 + constitution）。通過→下一階段；不通過→findings 送 `speckit-triage`，按其裁決回退：需求含糊用 /speckit.clarify 修正後重驗，否則重回 specify。
3. **Plan**：dispatch subagent 執行 /speckit.plan 產出 plan.md → `speckit-boxer` 驗證（參照物＝spec.md，嚴格對齊；偏離 spec 即 finding）。
4. **Tasks**：dispatch subagent 執行 /speckit.tasks 產出 tasks.md → `speckit-boxer` 驗證（參照物＝plan.md：任務可溯源、覆蓋完整、無憑空新增）。
5. **Implement**：tasks 通過後按 tasks.md 拆解，**一個 task 指派一個 subagent**——每個任務由專屬 subagent 單獨執行（禁止同一 subagent 串行領取多個任務），依全局規則 2 的並行上限分批派發；每個任務 dispatch 前在 runs.jsonl 獨立記一行 run，anchor 寫入任務編號（Txx）與名稱。subagent prompt 註明：只執行 /speckit.implement 中該單一任務的流程、遵守全局規則 8 證據紀律、規則 10 驗收紀律（不得調整驗收條件繞過測試）與規則 12 完成判定契約（完成須附可復驗證據，任務級核驗與批次級復跑見該條）、完成後按全局規則 7 commit。全部任務完成 → `speckit-boxer` 終驗（參照物＝spec.md / plan.md / tasks.md + constitution 合規條款），依全局規則 6 裁決契約路由。
6. **收尾**：驗收不合格 → triage 裁決回退到哪一步（strike 計數繼續累计）；通過或用戶接納遺留問題後，回填 precheck 承諾的 AGENTS.md / README.md 內容，輸出產物清單 + 已知問題 + strike 史，並 record_skill_run。完成判據追加：覆盤物料齊備——`runs.jsonl`、`open-questions.jsonl`、`triage-log.md` 均存在且非空，且 runs.jsonl 無 `status=running` 殘留（有則先做最後一次批量回填）；隨後提示用戶可調用 `speckit-summary` 做 feature 覆盤審計。覆盤產出的 prompt 改進清單（OQ `prompt_fix_candidate` 與 summary Action Items）按全局規則 13 落點處置——寫入技能層，不改官方 speckit 文件。

## 常見陷阱 / 例外處理

- subagent 回報「完成」但產物缺漏：orchestrator 只核驗文件與勾選清單的存在性，不合格就重派；不親手補寫內容。重派記為新 run（round+1），舊行保留。
- 長流程上下文耗盡：以 hyperdrive-state.md + 兩個台賬為準，新 subagent 可從台賬接手——session_id 已在行上，接手後先對殘留 running 行做一次批量回填再繼續推進。

## 禁止事項

- 不 inline 產出任何階段產物；不跳過任何階段或其 validator。
- 三振出局後未獲用戶裁決前，不自動繼續推進。
- 不事后改寫 runs.jsonl / open-questions.jsonl 的歷史行（回填僅限補全自己剛寫入的 running 行）。

## 附件腳本

### stage-1 會話指標回填（tokens / 起止時間）

> 腳本不內嵌——載入 skill `opencode-session-metrics`（resource：`skills://skill/global/opencode-session-metrics`），按其步驟執行，argv $1＝subagent sessionID。**批量回填**（全局規則 5）：在 gate/批次邊界 dispatch 一個 metrics subagent，傳入該批全部待回填 sessionID；它逐 id 各執行一次 stage-1（只按 id 查單行、不做全表掃描），回傳多行 JSON，由 orchestrator 寫回 runs.jsonl 對應行。單 id輸出 error 時按全局規則 5 記該行 null 並在 notes 註明原因，不阻塞其他行。
