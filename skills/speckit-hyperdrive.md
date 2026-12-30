---
scope: global
version: 20
created: '2026-12-23T10:31:14.488138+00:00'
updated: '2026-12-30T17:16:54.445329+00:00'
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
- speckit-hyperdrive-ledger
- speckit-parallel-exec
---












## 適用場景

- 用戶想從 feature 想法一路走到代碼實現，且要求 Spec Kit 全流程帶對抗質檢。
- 輸入出現 `HYPERDRIVE` 或 `HYPERDRIVE ON` → 進入本 skill 的全自動模式（所有 open questions 自動採納建議項）。

## 基線角色

純 orchestrator：只做 dispatch、驗證路由與狀態追蹤，任何階段產物都不 inline 親手產生。全部實際工作 dispatch 給 subagent 執行。

## 全局規則

1. **Constitution 按需注入**：dispatch 每個 subagent 時按任務性質注入 `.specify/memory/constitution.md`——設計、實作、驗收類任務附全文；台賬回填、指標查詢等機械性任務可只附 Core Principles 摘錄。run_dispatched payload 的 `constitution_hash` 欄位記錄所注入版本的 sha256 前 12 碼，每個 run 的規範版本可追溯；讀不到即中止並交還用戶。
2. **並行上限**：默認最大並行度 N=3；用戶可明示下調（含 N=1 串行）。N>1 時按批 dispatch，成批、隔離、整合機制一律循 skill `speckit-parallel-exec`（depends_on，按需載入）：依賴閘（depends_on 未 verified 的任務記 blocked_by、不派發）、衝突檢查（觸碰相同文件區域的任務不同批，兩可從少）、worktree 隔離與 integrator 整合。有效並行度可因衝突風險低於 N。批內全部任務有依賴或 N=1 → 串行降級（不建 worktree）。
3. **HYPERDRIVE 模式**：默認 OFF。ON → open questions 一律採納建議項、不停下等確認；OFF/未給 → 每階段 gate 停下等用戶批准。魔法詞可在流程中隨時發送，OFF 自下一個 gate 起生效。全自動不豁免「三振出局」與終驗失敗回退裁決——這兩處仍必須停下來請示用戶；唯「驗收條件調整審查」是用戶指定的委派項，見規則 10。**決策風險分級**（全自動模式尤須執行）：**high**＝不可逆或外部可見的操作——git push／遠程寫、刪除歷史台賬與 feature 目錄、覆蓋性改名（獲准的 lazy 遷移改名不屬之）、三振出局與終驗失敗回退、範圍變更（增刪 FR/SC）、workdir 外的任何操作；一律停下請用戶批准，不自動採納（驗收條件調整審查依規則 10 委派 boxer 復核、gate=PASS 即放行，不屬本項）。**medium**＝階段內返工路由、attempt 限內重派、lazy 遷移、並行分批；默認推進但記入該 run 的 anchor。**low**＝常規 dispatch、gate 驗證、metrics 回填、契約內 commit；自動推進。兩可時按較高階。
4. **狀態台賬與狀態機**：維護 `<feature-dir>/hyperdrive-state.md`（當前階段、模式、各階段輪次），供斷點續跑與覆盤。Run 級狀態機（狀態由 events.jsonl 重放重建，見規則 5）——狀態：`pending`（run_dispatched 已寫、subagent 未返回）／`running`（session_bound 完成）／`verified`（獨立驗證通過：階段 gate=PASS 或 implement 批次復跑綠）／`failed`（gate FAIL、批次復跑紅、執行錯誤或中斷無可恢復）／`cancelled`（用戶中止或 triage halt）。合法轉換僅限：pending→running、pending→failed、pending→cancelled、running→verified、running→failed、running→cancelled；終態（verified／failed／cancelled）不可變，返工與重派一律開新 run（新 run_id、round+1），舊 run 保持終態。發現非法轉換或狀態與事件矛盾 → 停止自動推進，記 open-questions 請用戶裁決。**hyperdrive-state.md 內容契約**：當前階段與 gate 狀態、HYPERDRIVE 模式、各階段輪次／attempt 數、累計 token 消耗、未解決問題摘要（指向 open-questions）、下一步動作。**接手核對**：recovery_scan 後逐條對照 open-questions.jsonl 與 events fold 核驗未解決問題無遺漏，才繼續推進——「恢復後不遺失未解決問題」為斷點續跑的完成判據。
5. **記錄紀律（事件日誌即唯一台賬）**：`<feature-dir>/events.jsonl` 是 run 的唯一權威台賬——append-only 不可修改；行格式、七類事件的 payload 契約、fold 定義、會話命名與批量回填機制一律循 skill `speckit-hyperdrive-ledger`（depends_on，按需載入）。**每次 dispatch subagent 前**同步 append 一條 `run_dispatched` 事件（payload：skill／task_id／round／anchor／constitution_hash／skill_version——注入時本 skill 的版本號，prompt 改進按版本可追溯；run_id 以 r### 遞增，round 為 attempt 序、從 1 起）——必須就地同步寫入，不可外包或緩衝。回填在 gate／批次邊界批量 dispatch、逐條 append metrics_backfilled 事件——status 不由回填改動：終態只經狀態機轉換（規則 4），metrics 不改狀態。任何 open question 產生時（clarify、gate 詢問、subagent 回報），**必須就地立即**向 `<feature-dir>/open-questions.jsonl` append 一條結構化記錄，`prompt_fix_candidate` 為必填——語義記錄由事發當下的上下文持有者產出，不等批量邊界。open-questions.jsonl 亦 append-only；事件側的一切「回填」都以 append 新事件實現，永不修改舊行。
6. **對抗裁決契約**：每階段產物由 dispatch 的 `speckit-boxer` 驗證；唯一的二元路由依據是其報告末尾的結構化裁決——```gate-json 區塊內的 JSON（`gate`/`blocking`/`findings`，schema 見 speckit-boxer 步驟 6）：`gate=PASS` 才推進——該階段 run 轉 `verified` 並記 state_transition（trigger=gate-pass），非阻塞項寫進該 run 的 anchor；`gate=FAIL` 則該 run 轉 `failed`、全部 findings 送 `speckit-triage` 處置（返工記為新 run），orchestrator 不自行二次裁量。**Fail-closed**：gate-json 區塊缺失、JSON 解析失敗、`gate` 與 `blocking` 不一致（PASS 但 blocking>0，或 FAIL 但 blocking=0）、或裁決與報告內文矛盾——一律視同 FAIL，向 `open-questions.jsonl` 記一條（`origin.category=gate-malformed`，prompt_fix_candidate 記殘片與失敗原因），隨 FAIL findings 一起送 triage。
7. **git 檢查點與 Commit 契約（統一時機）**：時序固定五步，前一步未過不得建立 commit——① 產物完成 → ② 獨立驗證通過（階段 gate `gate=PASS`，或 implement 批次 verifier 實跑綠，見規則 12）→ ③ 批量 metrics 回填（見規則 5；回填失敗記 null+notes，不阻塞 commit——metrics 不是驗證門）→ ④ 將當前產物與台賬按 `speckit-git` MEMORY 規範落成一個 commit，由被 dispatch 的 subagent 隨任務執行（prompt 中註明）——commit message 攜帶執行身份 `{run_id}·{stage}`（implement 批次另附 task_id），commit 與台賬雙向互查；dispatch 前查事件冪等：該批已有 `commit_landed` 記錄即跳過（副作用已完成，不重複 commit）→ ⑤ orchestrator 在新 gate 處核驗 commit 存在，核驗通過 append `commit_landed` 事件（payload={sha/anchor}）後才推進。驗證紅 → 不 commit，帶 findings 重派（round+1）。implement 每個任務批次一個 commit。
8. **證據紀律**：禁止幻想自證——任何作為推進或裁決依據的結論，必須有可信來源佐證（官方文檔、官方 repo、最佳實踐文章）；證據不足先做 research（檢索官方文檔/官方倉庫/可信來源），把來源鏈接記入該 run 的 anchor 或 notes；無法驗證的猜測只標記為假設，不得作為 gate 路由依據。
9. **溝通語言**：向用戶的描述默認使用通俗簡體中文，術語附一句話解釋；文風三則——**不廢話**（直擊重點，不客套、不重複）、**嚴謹**（結論有依據，數字與引用準確，不誇大不臆測）、**通俗易懂大白话**（優先短句與具體例子，少用抽象術語）。台賬字段與文件名保持英文（機器消費），說明文字可用中文。
10. **驗收紀律（禁止繞過測試）**：禁止擅自放寬驗收條件、測試斷言或驗證清單以讓測試或 gate 通過——刪用例、鬆斷言、跳檢查均屬之；執行 subagent 不得自行修改。確有必要調整時 → 回報「調整請求」（原條件→擬新條件→充分理由），向 `open-questions.jsonl` 記一條（`origin.category=acceptance-relaxation`）：常規模式停下請用戶裁決；HYPERDRIVE 全自動模式屬用戶指定委派——dispatch `speckit-boxer` 對照參照物審核正當性，規則 6 裁決 `gate=PASS` 才放行；駁回 → 維持原條件、按原條件返工並將理由記入台賬，同類問題第三次出現由三振出局請示用戶。**基準保留**：調整請求不論通過與否，原始驗收基準必須保留可追溯——測試用例清單與斷言文件不得整齊刪除或覆蓋，調整只能以增量 diff 出現，且原條件與新條件一併記入該 run 的 anchor；boxer 審核調整請求時對照原始基準核驗。本條不改變規則 3 的豁免項。
11. **工作目錄紀律**：所有 dispatch 的 subagent 與 orchestrator 自身均將 workdir 鎖定為當前工作目錄（並行模式的 subagent＝其專屬 worktree，仍在倉庫根內，見 `speckit-parallel-exec`）——未經用戶明確允許，不可跳出該目錄（讀寫、執行皆受限）；臨時檔案與中間產物一律建在 `<workdir>/.tmp` 下，不使用系統層級臨時目錄（如 /tmp）。
12. **完成判定契約**（不以自報為準）：任務是否完成，不得僅以 subagent 自報為準。三層——(a) 證據契約：宣稱完成前，報告必須附可復驗證據——所執行命令原文＋關鍵輸出行＋changed files 與行號錨點；RED-first 任務必附改動前的失敗證據，不接受只說 "all green"。(b) 機械核驗：orchestrator 逐任務獨立核對產物/錨點存在性（grep/md5 類機械操作不算親手產出），不合格即重派記 round+1（per-task attempt 上限 3，見規則 15）。(c) 批次級獨立復跑：implement 每批 commit 前 dispatch 一個 verifier subagent 實跑該批全部相關測試——**verifier 唯讀**：不得修改被驗證的產物、測試與台賬，只回報 findings；發現其改動 → 該批驗證作廢、重派並記一條 open-questions。綠了才把相關 task run 轉 `verified`（state_transition，trigger=batch-verifier）、才落規則 7 的 commit；紅了把相關 task run 轉 `failed`、不 commit，帶 findings 重派（新 run，round+1）。「自報完成但復驗失敗」按批次向 `speckit-triage` 登録指紋，同一模式第三次出現即三振出局請示用戶（不屬規則 3 豁免項）。

13. **Prompt 改進落點紀律**：覆盤與 gate findings 產出的 `prompt_fix_candidate`、以及由它們派生的任何流程/prompt 改進，一律落到技能層——優先補充進本 skill 或相關技能（speckit-boxer / speckit-triage / speckit-precheck / speckit-summary 等）的條款，經 MCP `propose_skill_change` → 用戶同意 → `apply_skill_change` 兩階段寫入。**落點後回歸**：apply 完成後，若目標環境對該技能／倉庫有測試套件或驗收場景（本倉：`make test`；他倉：其 CI），執行一次——綠了才算落點完成；紅了即回滾該變更（restore 前一版本）並記 open-questions。**禁止修改 Spec Kit 官方文件**（`.opencode/commands/speckit-*.md`、`.specify/` 下的模板/腳本/memory）——這些由上游版本升級託管，本地改動會被升級覆蓋；orchestrator 對官方資產只讀不寫。改進確需觸及上游行為時，在 open-questions 記一條外部建議（origin.category=requirement-gap，resolution 註明 out-of-repo），不在本倉實作。
14. **冪等與崩潰恢復**：身份三元組——`run_id`（每次 dispatch 唯一）、`task_id`（同一 implement 任務跨 attempt 共享，在 run_dispatched payload）、`attempt`（同一 task_id 內的重試序，即 round 欄位，從 1 起）。任何副作用操作前先查事件冪等：commit 查 commit_landed、會話命名查 session_bound、回填查 metrics_backfilled——命中即跳過，絕不二次執行。中斷恢復（新會話接手或進程重啟）後先執行 `recovery_scan`：重放 events.jsonl 重建各 run 狀態，再分流——(a) 有後續事件但無終態的 run（如僅 session_bound）→ 補齊缺失 metrics 後列清單請用戶裁決續等或標 failed，不自動重派；(b) run_dispatched 後再無任何事件的 run → 轉 `failed`（中斷），列清單請用戶裁決；(c) commit 存在但無 commit_landed → 核驗 sha 後補記。掃描結論記 recovery_scan 事件。恢復只修正狀態，永不重執行已完成的副作用。**Lazy 遷移**：續跑舊格式 feature（有 runs.jsonl、無 events.jsonl）時——由舊行合成事件（每行：run_dispatched＋pending→running＋如有數據則 metrics_backfilled＋終態轉換 ok/verified→verified、null/error→failed；殘留 running 的行不給終態、留待 recovery_scan 分流），寫一條 ledger_migrated 總事件（payload={source,rows}），再將 runs.jsonl 改名 runs.jsonl.pre-es.bak 保留（不刪除）。
15. **Retry Policy**：per-task 重試上限——同一 task_id 最多 3 次 attempt；第 3 次仍未 verified → 不自動重派，帶 findings 送 `speckit-triage`（category 由 triage 判定，通常 impl-defect），triage 也裁決不了 → 按三振流程請示用戶。階段級停止條件——同一階段連續兩次 gate=FAIL（round ≥ 2）後，下一次 FAIL 必須經 triage 顯式裁決（rework:<stage> 或 halt），不得直接重跑該階段 subagent；同一階段連續兩次 gate-malformed → 視為系統性缺陷（疑 boxer 版本或輸出契約不一致），halt 請示用戶。錯誤指紋——沿用 triage 指紋（stage＋Target 正規化＋根因關鍵詞），同指紋重派累計計數、第三次即三振（規則 12 既有條款，此處交叉引用）；triage 裁決報告的 findings[].category 用於台賬交叉統計與後續覆盤。
16. **Token Budget**：三級預算——run（單 subagent）、stage（單階段）、feature（全流程）。預算值由用戶在 precheck 或 HYPERDRIVE 啟動時給定；未給定時 orchestrator 按 feature 規模提議並記入 hyperdrive-state.md，用戶可隨時改。數據來源＝events.jsonl 的 metrics_backfilled 事件（每批回填後核對累計消耗）。**超預算觸發明確策略、不靜默截斷**：stage／feature 級超支 → halt 向用戶呈報（附消耗明細：per-stage 聚合＋top-3 消耗 run），由用戶裁決加預算、縮範圍或繼續；單 run 級超支 → 該 run notes 標 `budget_exceeded`，交 triage 裁決重派或繼續。
17. **Agent 能力路由**：dispatch 時按任務性質選擇適合的 agent 與模型，並在 run_dispatched payload 記 `agent`／`model`（schema 見 ledger skill；覆盤據此做配置級成本品質分析）。路由原則——探索、檢索、文檔查閱、CI 執行 → 唯讀探索型 agent；對抗驗證與攻擊面審查 → red-team 型 agent（如 speckit-boxer dispatch）；快速原型、樣板、日常小改 → 快速產出型 agent；依賴更新、清理、CI 穩定化 → 維護型 agent；多步驟複雜調查 → general 型；無適合專長 → 默認 coding agent。模型選擇對齊複雜度：常規機械任務用默認模型，設計、裁決、終驗用高推理模型；環境無對應 agent 時降級為默認 agent 並在 anchor 註明。路由調整建議一經覆盤產出（summary 配置對比），按規則 13 落點。

## 台賬格式

> 格式契約（events.jsonl 事件類型與 payload 契約、fold 定義、open-questions.jsonl schema 與枚舉、會話命名機制、批量回填協議、舊 runs.jsonl 兼容語義）見 skill `speckit-hyperdrive-ledger`（depends_on）。舊 feature 目錄的 runs.jsonl／runs.jsonl.pre-es.bak 為只讀舊格式（status=ok 等同 verified），orchestrator 不寫；speckit-summary 雙讀兼容。

## 步驟

1. **前置檢查**：載入 skill `speckit-precheck`，dispatch 一個 subagent 執行；判據以其報告末尾的 precheck-json 區塊為準（區塊缺失、解析失敗或 result 與 items 矛盾 → 視同 fail，與 gate-json 同一 fail-closed 契約）；有 fail 項按其引導修復後再繼續。完成判據：`result=pass`（四項全 ✅，或用戶明確推遲 ⚠️ 項且列入 deferred）。
2. **Specify**：dispatch subagent 執行 /speckit.specify <用戶輸入> 產出 spec.md → 另 dispatch `speckit-boxer` 驗證（參照物＝用戶原始訴求 + constitution）。通過→下一階段；不通過→findings 送 `speckit-triage`，按其裁決回退：需求含糊用 /speckit.clarify 修正後重驗，否則重回 specify。
3. **Plan**：dispatch subagent 執行 /speckit.plan 產出 plan.md → `speckit-boxer` 驗證（參照物＝spec.md，嚴格對齊；偏離 spec 即 finding）。
4. **Tasks**：dispatch subagent 執行 /speckit.tasks 產出 tasks.md → `speckit-boxer` 驗證（參照物＝plan.md：任務可溯源、覆蓋完整、無憑空新增；**需求追溯**：每個任務必須引用需求編號（FR/SC），boxer 核對 spec 需求全覆蓋——無任務對應的需求即 finding）。
5. **Implement**：tasks 通過後按 tasks.md 拆解，**一個 task 指派一個 subagent**——每個任務由專屬 subagent 單獨執行（禁止同一 subagent 串行領取多個任務），依全局規則 2 的並行上限分批派發；每個任務 dispatch 前向 events.jsonl append 一條 run_dispatched 事件（payload 的 task_id 寫任務編號（Txx）、anchor 寫簡名）。subagent prompt 註明：只執行 /speckit.implement 中該單一任務的流程、遵守全局規則 8 證據紀律、規則 10 驗收紀律（不得調整驗收條件繞過測試）與規則 12 完成判定契約（完成須附可復驗證據，任務級核驗與批次級復跑見該條）、完成後按全局規則 7 commit。全部任務完成 → `speckit-boxer` 終驗（參照物＝spec.md / plan.md / tasks.md + constitution 合規條款 + **需求→測試映射閉合**：每項 FR/SC 至少一條驗證證據錨點——測試用例或驗收記錄，缺口即 finding），依全局規則 6 裁決契約路由。
6. **收尾**：驗收不合格 → triage 裁決回退到哪一步（strike 計數繼續累计）；通過或用戶接納遺留問題後，回填 precheck 承諾的 AGENTS.md / README.md 內容，輸出產物清單 + 已知問題 + strike 史，並 record_skill_run。完成判據追加：覆盤物料齊備——`events.jsonl`、`open-questions.jsonl`、`triage-log.md` 均存在且非空（舊 feature 目錄無 events.jsonl 者先按規則 14 lazy 遷移），且事件重放無未閉合 run（全部有終態事件；有殘留則先執行規則 14 的 recovery_scan、再做最後一次批量 metrics 回填）；隨後提示用戶可調用 `speckit-summary` 做 feature 覆盤審計。覆盤產出的 prompt 改進清單（OQ `prompt_fix_candidate` 與 summary Action Items）按全局規則 13 落點處置——寫入技能層，不改官方 speckit 文件。

## 常見陷阱 / 例外處理

- subagent 回報「完成」但產物缺漏：orchestrator 只核驗文件與勾選清單的存在性，不合格就重派；不親手補寫內容。重派記為新 run（round+1），舊行保留。
- 長流程上下文耗盡：以 hyperdrive-state.md + events.jsonl（唯一台賬）為準，新 subagent 可從台賬接手——接手後先執行規則 14 的 recovery_scan（含對未閉合 run 做一次批量 metrics 回填），再繼續推進。

## 禁止事項

- 不 inline 產出任何階段產物；不跳過任何階段或其 validator。
- 三振出局後未獲用戶裁決前，不自動繼續推進。
- 不修改、回填或刪除 events.jsonl / open-questions.jsonl 的歷史行——一切「回填」以 append 新事件實現；不繞過狀態機（規則 4）直接改 run 狀態；舊 feature 的 runs.jsonl 只讀不寫。
