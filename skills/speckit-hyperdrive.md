---
scope: global
version: 26
created: '2026-12-23T10:31:14.488138+00:00'
updated: '2027-01-01T16:48:51.689975+00:00'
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

1. **Constitution 按需注入**：dispatch 每個 subagent 時按任務性質注入 `.specify/memory/constitution.md`——設計、實作、驗收類任務附全文；台賬回填、指標查詢等機械性任務可只附 Core Principles 摘錄。run_dispatched payload 的 `constitution_hash` 欄位記錄所注入版本的 sha256 前 12 碼，每個 run 的規範版本可追溯；讀不到即中止並交還用戶。**架構圖注入（延伸；FR-010）**：同一次 dispatch 亦注入倉根 `ARCHITECTURE.md` **全文**——每一次 dispatch、每一種任務類型（設計／實作／驗收／機械性皆然），無分級；文件本身受 SC-006 大小上限約束（倉內釘選），故「100% dispatch 覆蓋」可由單一規則自檢、無含糊。**內容前置條件（可讀 ≠ 可注入）**：注入前對**單一 bytes snapshot** 驗證——快照＝一次性讀入的 `ARCHITECTURE.md` 位元組，驗證、雜湊、注入皆以**同一份快照**為準，其後任何步驟不得重讀（TOCTOU 守衛；其後磁盤變化與本次 dispatch 無關，由下一次 dispatch 的新鮮讀取承接）：(a) 非空（長度 > 0）；(b) 四個必選節依固定順序在場——`## Overview`／`## Components`／`## Reusable infrastructure`／`## Boundary rules`（節標題匹配須**行首錨定**：以 `^## <標題>` multiline regex 為之——裸 substring 匹配為已知陷阱，map 內文之反引號 inline 引用會誤命中，真標題在行首）；(c) Components table 可解析——合法 Markdown 表格（header 列＋分隔列＋至少一資料列）；此為格式底線，覆蓋集合等價屬 gate 期 Check B（map↔tree 一致性檢查）之職責，非注入前置條件。前置條件為 **presence floor**——不強制「恰好四節」：多餘 `##` 節仍通過注入；exactly-four 上限屬 SC-006 caps（quickstart Q9／map contract）之職責，非注入前置條件——兩者規格不同、方向安全（Q9 為更嚴超集）（N3 澄清）。任一前置失敗 ⇒ 與「讀不到」走**同一 fail-closed 分支**：中止 dispatch、控制權交還用戶、失敗訊息**點名失敗的前置條件**（例：`map content precondition failed: missing section "## Boundary rules"`）；不計算雜湊、不注入、不派發——不存在降級靜默 dispatch（檔案存在且可讀但內容為空或垃圾，不得產生「雜湊正確、內容錯誤」的靜默降級）。**Hash**：`sha256(<快照位元組>)` 前 12 碼 lowercase hex——與 `constitution_hash` 推導一致。**Token**：`archmap=<12-hex>` append 至 `run_dispatched` payload 的 `anchor.summary` 自由文本——writer placement：token 為 summary **最後一元素**（summary 非空時以恰好一個空格隔開，token 之後不得有任何內容），每個 summary **恰好一個** token（重試時就地替換既有 token，絕不 double-append——all-tokens 稽核變體使 writer 缺陷可見）；正規形式＝`archmap=`＋12 碼 lowercase hex（大寫屬 malformed）；偵測 aid（僅供稽核讀者）＝字面 regex `\barchmap=[0-9a-f]{12}\b`——frozen baseline 仍以 contract §2 為單一來源，此 regex 不取代契約（T009 分工）；封閉 schema 不動——無新 top-level payload 鍵、`anchor` 保持 `{artifacts, summary}` 原形（無新子鍵）、`contract.py` 不編輯：token 為 writer 遵行的約定，server 端依設計不驗證。**稽核機制（SC-004，落地邊界釘選）**：對 `events.jsonl`（唯一台賬）——population＝`run_dispatched` 事件中 `skill_version` 解析為 `speckit-hyperdrive@N` 且 **N ≥ N_land** 者（N_land＝落地本規則之 `apply_skill_change` 回應回傳的版本後綴；`@` 後綴作**數值**比較，永不以字串字典序比對——兼容位數增長）；覆蓋率（帶 token 者 ≡ 總數）與新鮮度（每 token ≡ 當前 `sha256sum ARCHITECTURE.md` 前 12 碼；map 於 dispatch 間合法變動時，對照當時雜湊重審）兩計數**共用同一 boundary filter**；分母為 0 ⇒ 報告「population empty」、**不作覆蓋率宣稱**（非 pass）；**永不回填**——落地前行無 token 屬預期，boundary filter 為唯一合法排除機制（append-only；改寫歷史行即偽造 provenance）。殘差（接受、非缺陷；N2）：`skill_version` 無法解析為 `speckit-hyperdrive@<digits>` 的事件依 population 定義落在邊界之外、不進任何計數、永不浮現為覆蓋違反——此為自報落地邊界的內稟殘差；可另跑哨兵查詢（population 外、`at` 晚於落地時間戳的 `run_dispatched` 事件）作 ad hoc 邊界完整性探測——命中僅路由 triage，不作自動覆蓋違反。
2. **並行上限**：默認最大並行度 N=3；用戶可明示下調（含 N=1 串行）。N>1 時按批 dispatch，成批、隔離、整合機制一律循 skill `speckit-parallel-exec`（depends_on，按需載入）：依賴閘（depends_on 未 verified 的任務記 blocked_by、不派發）、衝突檢查（觸碰相同文件區域的任務不同批，兩可從少）、worktree 隔離與 integrator 整合。有效並行度可因衝突風險低於 N。批內全部任務有依賴或 N=1 → 串行降級（不建 worktree）。
3. **HYPERDRIVE 模式**：默認 OFF。ON → open questions 一律採納建議項、不停下等確認；OFF/未給 → 每階段 gate 停下等用戶批准。魔法詞可在流程中隨時發送，OFF 自下一個 gate 起生效。全自動不豁免「三振出局」與終驗失敗回退裁決——這兩處仍必須停下來請示用戶；唯「驗收條件調整審查」是用戶指定的委派項，見規則 10。**決策風險分級**（全自動模式尤須執行）：**high**＝不可逆或外部可見的操作——git push／遠程寫、刪除歷史台賬與 feature 目錄、覆蓋性改名（獲准的 lazy 遷移改名不屬之）、三振出局與終驗失敗回退、範圍變更（增刪 FR/SC）、workdir 外的任何操作；一律停下請用戶批准，不自動採納（驗收條件調整審查依規則 10 委派 boxer 復核、gate=PASS 即放行，不屬本項）。**medium**＝階段內返工路由、attempt 限內重派、lazy 遷移、並行分批；默認推進但記入該 run 的 anchor。**low**＝常規 dispatch、gate 驗證、metrics 回填、契約內 commit；自動推進。兩可時按較高階。
4. **狀態台賬與狀態機**：維護 `<feature-dir>/hyperdrive-state.md`（當前階段、模式、各階段輪次），供斷點續跑與覆盤。Run 級狀態機（狀態由 events.jsonl 重放重建，見規則 5）——狀態：`pending`（run_dispatched 已寫、subagent 未返回）／`running`（session_bound 完成）／`verified`（獨立驗證通過：階段 gate=PASS 或 implement 批次復跑綠）／`failed`（gate FAIL、批次復跑紅、執行錯誤或中斷無可恢復）／`cancelled`（用戶中止或 triage halt）。合法轉換僅限：pending→running、pending→failed、pending→cancelled、running→verified、running→failed、running→cancelled；終態（verified／failed／cancelled）不可變，返工與重派一律開新 run（新 run_id、round+1），舊 run 保持終態。發現非法轉換或狀態與事件矛盾 → 停止自動推進，記 open-questions 請用戶裁決。**hyperdrive-state.md 內容契約**：當前階段與 gate 狀態、HYPERDRIVE 模式、各階段輪次／attempt 數、累計 token 消耗、未解決問題摘要（指向 open-questions）、下一步動作。**接手核對**：recovery_scan 後逐條對照 open-questions.jsonl 與 events fold 核驗未解決問題無遺漏，才繼續推進——「恢復後不遺失未解決問題」為斷點續跑的完成判據。
5. **記錄紀律（事件日誌即唯一台賬）**：`<feature-dir>/events.jsonl` 是 run 的唯一權威台賬——append-only 不可修改；行格式、七類事件的 payload 契約、fold 定義、會話命名與批量回填機制一律循 skill `speckit-hyperdrive-ledger`（depends_on，按需載入）。**每次 dispatch subagent 前**同步 append 一條 `run_dispatched` 事件（payload：skill／task_id／round／anchor／constitution_hash／skill_version——注入時本 skill 的版本號，prompt 改進按版本可追溯；run_id 以 r### 遞增，round 為 attempt 序、從 1 起）——必須就地同步寫入，不可外包或緩衝。回填在 gate／批次邊界批量 dispatch、逐條 append metrics_backfilled 事件——status 不由回填改動：終態只經狀態機轉換（規則 4），metrics 不改狀態。任何 open question 產生時（clarify、gate 詢問、subagent 回報），**必須就地立即**向 `<feature-dir>/open-questions.jsonl` append 一條結構化記錄，`prompt_fix_candidate` 為必填——語義記錄由事發當下的上下文持有者產出，不等批量邊界。open-questions.jsonl 亦 append-only；事件側的一切「回填」都以 append 新事件實現，永不修改舊行。
6. **對抗裁決契約**：每階段產物由 dispatch 的 `speckit-boxer` 驗證；唯一的二元路由依據是其報告末尾的結構化裁決——```gate-json 區塊內的 JSON（`gate`/`blocking`/`findings`，schema 見 speckit-boxer 步驟 6）：`gate=PASS` 才推進——該階段 run 轉 `verified` 並記 state_transition（trigger=gate-pass），非阻塞項寫進該 run 的 anchor；`gate=FAIL` 則該 run 轉 `failed`、全部 findings 送 `speckit-triage` 處置（返工記為新 run），orchestrator 不自行二次裁量。**Fail-closed**：gate-json 區塊缺失、JSON 解析失敗、`gate` 與 `blocking` 不一致（PASS 但 blocking>0，或 FAIL 但 blocking=0）、或裁決與報告內文矛盾——一律視同 FAIL，向 `open-questions.jsonl` 記一條（`origin.category=gate-malformed`，prompt_fix_candidate 記殘片與失敗原因），隨 FAIL findings 一起送 triage。
7. **git 檢查點與 Commit 契約（統一時機）**：時序固定五步，前一步未過不得建立 commit——① 產物完成 → ② 獨立驗證通過（階段 gate `gate=PASS`，或 implement 批次 verifier 實跑綠，見規則 12）→ ③ 批量 metrics 回填（見規則 5；回填失敗記 null+notes，不阻塞 commit——metrics 不是驗證門）→ ④ 將當前產物與台賬按 `speckit-git` MEMORY 規範落成一個 commit，由被 dispatch 的 subagent 隨任務執行（prompt 中註明）——commit message 攜帶執行身份 `{run_id}·{stage}`（implement 批次另附 task_id），commit 與台賬雙向互查；dispatch 前查事件冪等：該批已有 `commit_landed` 記錄即跳過（副作用已完成，不重複 commit）→ ⑤ orchestrator 在新 gate 處核驗 commit 存在，核驗通過 append `commit_landed` 事件（payload={sha/anchor}）後才推進。驗證紅 → 不 commit，帶 findings 重派（round+1）。implement 每個任務批次一個 commit。**同 commit 架構圖紀律（延伸；FR-009——US2 第二條防線，step ④ 之內容前置條件）**：凡 commit 改動 `src/` **結構**——新增或移除模組／套件（以覆蓋集合粒度計：`.py` 增刪、`__init__.py` 增刪＝套件條目翻轉、rename 任一端 qualify 即算），或翻轉依賴方向——`ARCHITECTURE.md` 必須在**同一 commit** 內更新；五步時序與 `commit_landed` 語義不變，本紀律只為 step ④ 加內容前置條件。**SC-005 稽核（雙類——誠實劃分機械可證與否）**：(i) 增刪類＝機械可稽核——`git log -M --diff-filter=ADR --name-status` 掃 `src/mcp_skills`（`ADR` 而非 `AR`：rename 不含刪除，`AR` 會漏掉純刪除 commit），逐 SHA 以 `git show --stat --format= <sha> | grep ARCHITECTURE.md` 核對同 commit 是否帶圖（`--format=` 清空 commit message 標頭——判定只見 diffstat、對 message 內容不敏感；r043 實測：message 含字串 'ARCHITECTURE.md' 曾騙過 grep 致假通過）——結構性增刪 commit 未觸及 `ARCHITECTURE.md` 即 SC-005 違規，單靠此查詢即可偵測。**已知極限（N1；記錄）**：merge commit 衝突解決引入的刪除，預設查詢（無 `-m`，merge commit 不逐父 diff）不可見；backstop＝雙防線交互——下次 container-gate 的 Check B（map↔tree）轉紅；加寬變體 `git log -m --diff-filter=ADR --name-status …` 僅記錄為**可選補充**，預設查詢保持釘選。(ii) 依賴方向類＝reviewer 判斷——翻轉依賴方向不改動樹、diff-filter 看不見；覆盤時 reviewer 對照本條款核對 map 的 `Depends on`／`Owns / Does NOT own` 條目是否同 commit 更新，違規記 finding、走 gate/triage 路由，不以腳本裁決——不得宣稱此類機械可稽核。**明確無機械 git hook**（pre-commit／post-commit 不在範圍）；條款自落地 commit 起向前生效，不追溯（no grandfathering）。
8. **證據紀律**：禁止幻想自證——任何作為推進或裁決依據的結論，必須有可信來源佐證（官方文檔、官方 repo、最佳實踐文章）；證據不足先做 research（檢索官方文檔/官方倉庫/可信來源），把來源鏈接記入該 run 的 anchor 或 notes；無法驗證的猜測只標記為假設，不得作為 gate 路由依據。
9. **溝通語言**：向用戶的描述默認使用通俗簡體中文，術語附一句話解釋；文風三則——**不廢話**（直擊重點，不客套、不重複）、**嚴謹**（結論有依據，數字與引用準確，不誇大不臆測）、**通俗易懂大白话**（優先短句與具體例子，少用抽象術語）。台賬字段與文件名保持英文（機器消費），說明文字可用中文。
10. **驗收紀律（禁止繞過測試）**：禁止擅自放寬驗收條件、測試斷言或驗證清單以讓測試或 gate 通過——刪用例、鬆斷言、跳檢查均屬之；執行 subagent 不得自行修改。確有必要調整時 → 回報「調整請求」（原條件→擬新條件→充分理由），向 `open-questions.jsonl` 記一條（`origin.category=acceptance-relaxation`）：常規模式停下請用戶裁決；HYPERDRIVE 全自動模式屬用戶指定委派——dispatch `speckit-boxer` 對照參照物審核正當性，規則 6 裁決 `gate=PASS` 才放行；駁回 → 維持原條件、按原條件返工並將理由記入台賬，同類問題第三次出現由三振出局請示用戶。**基準保留**：調整請求不論通過與否，原始驗收基準必須保留可追溯——測試用例清單與斷言文件不得整齊刪除或覆蓋，調整只能以增量 diff 出現，且原條件與新條件一併記入該 run 的 anchor；boxer 審核調整請求時對照原始基準核驗。本條不改變規則 3 的豁免項。
11. **工作目錄紀律**：所有 dispatch 的 subagent 與 orchestrator 自身均將 workdir 鎖定為當前工作目錄（並行模式的 subagent＝其專屬 worktree，仍在倉庫根內，見 `speckit-parallel-exec`）——未經用戶明確允許，不可跳出該目錄（讀寫、執行皆受限）；臨時檔案與中間產物一律建在 `<workdir>/.tmp` 下，不使用系統層級臨時目錄（如 /tmp）。
12. **完成判定契約**（不以自報為準）：任務是否完成，不得僅以 subagent 自報為準。三層——(a) 證據契約：宣稱完成前，報告必須附可復驗證據——所執行命令原文＋關鍵輸出行＋changed files 與行號錨點；RED-first 任務必附改動前的失敗證據，不接受只說 "all green"。(b) 機械核驗：orchestrator 逐任務獨立核對產物/錨點存在性（grep/md5 類機械操作不算親手產出），不合格即重派記 round+1（per-task attempt 上限 3，見規則 15）。(c) 批次級獨立復跑：implement 每批 commit 前 dispatch 一個 verifier subagent 實跑該批全部相關測試——**verifier 唯讀**：不得修改被驗證的產物、測試與台賬，只回報 findings；發現其改動 → 該批驗證作廢、重派並記一條 open-questions。綠了才把相關 task run 轉 `verified`（state_transition，trigger=batch-verifier）、才落規則 7 的 commit；紅了把相關 task run 轉 `failed`、不 commit，帶 findings 重派（新 run，round+1）。「自報完成但復驗失敗」按批次向 `speckit-triage` 登録指紋，同一模式第三次出現即三振出局請示用戶（不屬規則 3 豁免項）。

13. **Prompt 改進落點紀律**：覆盤與 gate findings 產出的 `prompt_fix_candidate`、以及由它們派生的任何流程/prompt 改進，一律落到技能層——優先補充進本 skill 或相關技能（speckit-boxer / speckit-triage / speckit-precheck / speckit-summary 等）的條款，經 MCP `propose_skill_change` → 用戶同意 → `apply_skill_change` 兩階段寫入。**落點後回歸**：apply 完成後，若目標環境對該技能／倉庫有測試套件或驗收場景（本倉：`make test`；他倉：其 CI），執行一次——綠了才算落點完成；紅了即回滾該變更（restore 前一版本）並記 open-questions。**禁止修改 Spec Kit 官方文件**（`.opencode/commands/speckit-*.md`、`.specify/` 下的模板/腳本/memory）——這些由上游版本升級託管，本地改動會被升級覆蓋；orchestrator 對官方資產只讀不寫。改進確需觸及上游行為時，在 open-questions 記一條外部建議（origin.category=requirement-gap，resolution 註明 out-of-repo），不在本倉實作。
14. **冪等與崩潰恢復**：身份三元組——`run_id`（每次 dispatch 唯一）、`task_id`（同一 implement 任務跨 attempt 共享，在 run_dispatched payload）、`attempt`（同一 task_id 內的重試序，即 round 欄位，從 1 起）。任何副作用操作前先查事件冪等：commit 查 commit_landed、會話命名查 session_bound、回填查 metrics_backfilled——命中即跳過，絕不二次執行。中斷恢復（新會話接手或進程重啟）後先執行 `recovery_scan`（重放與 run 形態判定循 ledger skill §恢復與 lazy 遷移）、再分流——(a) metrics 缺失的 run → 補齊 metrics 後列清單請用戶裁決續等或標 failed，不自動重派；(b) 中斷的 run → 轉 `failed`（中斷），列清單請用戶裁決；(c) commit 存在但無 commit_landed → 核驗 sha 後補記。恢復只修正狀態，永不重執行已完成的副作用。恢復流程與 lazy 遷移合成規則見 ledger skill §恢復與 lazy 遷移。
15. **Retry Policy**：per-task 重試上限——同一 task_id 最多 3 次 attempt；第 3 次仍未 verified → 不自動重派，帶 findings 送 `speckit-triage`（category 由 triage 判定，通常 impl-defect），triage 也裁決不了 → 按三振流程請示用戶。階段級停止條件——同一階段連續兩次 gate=FAIL（round ≥ 2）後，下一次 FAIL 必須經 triage 顯式裁決（rework:<stage> 或 halt），不得直接重跑該階段 subagent；同一階段連續兩次 gate-malformed → 視為系統性缺陷（疑 boxer 版本或輸出契約不一致），halt 請示用戶。錯誤指紋——沿用 triage 指紋（stage＋Target 正規化＋根因關鍵詞），同指紋重派累計計數、第三次即三振（規則 12 既有條款，此處交叉引用）；triage 裁決報告的 findings[].category 用於台賬交叉統計與後續覆盤。
16. **Token Budget**：已取消（用戶裁決 2026-12-31、T26）——無預算值、無超預算 halt、無累計消耗呈報；tokens 僅作為 audit 數據記錄於台賬 metrics_backfilled（fold／metrics 格式不變）。歷史數字存檔於 004 retrospective。
17. **Agent 能力路由**：dispatch 時按任務性質選擇適合的 agent 與模型，並在 run_dispatched payload 記 `agent`／`model`（schema 見 ledger skill；覆盤據此做配置級成本品質分析）。路由原則——探索、檢索、文檔查閱、CI 執行 → 唯讀探索型 agent；對抗驗證與攻擊面審查 → red-team 型 agent（如 speckit-boxer dispatch）；快速原型、樣板、日常小改 → 快速產出型 agent；依賴更新、清理、CI 穩定化 → 維護型 agent；多步驟複雜調查 → general 型；無適合專長 → 默認 coding agent。模型選擇對齊複雜度：常規機械任務用默認模型，設計、裁決、終驗用高推理模型；環境無對應 agent 時降級為默認 agent 並在 anchor 註明。路由調整建議一經覆盤產出（summary 配置對比），按規則 13 落點。

18. **驗證 dispatch 資訊屏障（盲測）**：dispatch 驗證類 subagent（speckit-boxer 階段驗證／終驗、批次 verifier、驗收條件調整審查審核）時，dispatch prompt 只傳——待驗產物路徑、對應階段參照物鏈（用戶原始訴求／spec.md／plan.md／tasks.md）、必要的 constitution 摘錄、輸出契約（gate-json）與工作目錄；明確排除並聲明不得查閱——生產者自報內容、events.jsonl／triage-log.md／open-questions.jsonl 的過程史、生產者身份與 run 史（agent／model／session／attempt 輪次）、以及 orchestrator 自身的預期或裁量傾向。驗證結論只能由產物＋參照物獨立得出；參照物不足即 finding，不借過程物料補全。本條不約束 triage（裁決者需過程史做指紋統計與三振計數）與 metrics 回填 subagent（按 opencode-session-metrics 契約只按 session_id 唯讀查詢）。

19. **驗證環境機械隔離（淨化快照）**：驗證類 dispatch（規則 18 所列諸類）不直接使用含過程台賬的工作目錄——orchestrator 先在 `<workdir>/.tmp/verify-<run_id>/` 建淨化快照：代碼樹副本，剔除 feature 目錄的過程台賬檔（events.jsonl／open-questions.jsonl／triage-log.md／hyperdrive-state.md）與 .venv／node_modules／.git 等快取；產物與參照物（spec.md／plan.md／tasks.md／constitution、代碼、測試）保留。verifier 的 workdir＝快照；dispatch prompt 的物料清單＝快照內檔案子集。規則 18 的聲明級屏障由此升級為物理屏障：驗證者根本讀不到過程物料。快照相對路徑與源樹一致，findings 的 target 可一一映射；快照前機械核驗產物 md5 與源一致（機械操作，不算親手產出）。並行模式的快照自整合分支 worktree 建（見 `speckit-parallel-exec`）。驗證紅時快照保留供 triage 查證（feature 收尾隨 .tmp 清理）。triage／metrics 回填 subagent 不受本條約束（其職能需要過程史）；生產角色（implement 實作者、測試作者）亦不隔離——於真實工作目錄作業、可讀過程史作為學習訊號（屏障所排除的是裁決角色，生產角色之過程史無裁決污染風險）。
20. **高危 gate 雙驗證（dual-verifier 交叉）**：兩處高危 gate 採雙驗證——implement 終驗（步驟 5）與驗收條件調整審查（規則 10）：dispatch 兩個彼此獨立的 boxer 驗證 run（並行、各以規則 19 淨化快照為工作目錄、prompt 物料相同、互不知曉對方存在與結論），各自產出 gate-json。路由：**雙 PASS** → 推進（兩個裁決一併記入該 run anchor）；**雙 FAIL** → FAIL，findings 合併送 triage；**一 PASS 一 FAIL** → fail-closed 視同 FAIL（送 triage，anchor 記交叉分歧與兩個裁決，供 triage 作 process-defect 候選裁決）。分歧不以第三次重跑解決——任何加跑仍屬同一 FAIL 路由、由 triage 裁決。非高危階段 gate（specify／plan／tasks／clarify 等）維持單 boxer。
21. **盲態測試作者（test-first）**：implement 階段每個任務兩段 dispatch——**段 A 測試作者**：dispatch 一個獨立 subagent，只依據 spec.md／plan.md／tasks.md（規則 18 屏障適用）為該任務撰寫測試；此刻該任務實作尚不存在，盲態天然成立。段 A 為獨立 run（task_id 共享、anchor.phase=test-author），完成判據＝機械核驗（測試檔存在＋解析／編譯通過，state_transition trigger=mechanical-check）。**段 B 實作者**：另一個 subagent 領取任務＋段 A 測試檔路徑，紀律＝段 A 測試即驗收基準，不得弱化（刪用例、鬆斷言）——確需調整走規則 10 調整請求；RED-first 證據由「段 A 測試在實作前必紅」天然滿足（規則 12(a) 證據契約）。測試作者據 spec 判定任務無可測面（純機械改動等）時，anchor 記 phase-fallback 與理由，段 B 回落原流程（實作者自寫測試＋常規驗證）。批次 verifier 照常復跑（規則 12(c)）；並行模式下段 B 由段 A 阻塞（`speckit-parallel-exec` 依賴閘）。

## 台賬格式

> 格式契約（events.jsonl 事件類型與 payload 契約、fold 定義、open-questions.jsonl schema 與枚舉、會話命名機制、批量回填協議、舊 runs.jsonl 兼容語義）見 skill `speckit-hyperdrive-ledger`（depends_on）。舊 feature 目錄的 runs.jsonl／runs.jsonl.pre-es.bak 為只讀舊格式（status=ok 等同 verified），orchestrator 不寫；speckit-summary 雙讀兼容。

## 步驟

1. **前置檢查**：載入 skill `speckit-precheck`，dispatch 一個 subagent 執行；判據以其報告末尾的 precheck-json 區塊為準（區塊缺失、解析失敗或 result 與 items 矛盾 → 視同 fail，與 gate-json 同一 fail-closed 契約）；有 fail 項按其引導修復後再繼續。完成判據：`result=pass`（四項全 ✅，或用戶明確推遲 ⚠️ 項且列入 deferred）。
2. **Specify**：dispatch subagent 執行 /speckit.specify <用戶輸入> 產出 spec.md → 另 dispatch `speckit-boxer` 驗證（參照物＝用戶原始訴求 + constitution）。通過→下一階段；不通過→findings 送 `speckit-triage`，按其裁決回退：需求含糊用 /speckit.clarify 修正後重驗，否則重回 specify。
3. **Plan**：dispatch subagent 執行 /speckit.plan 產出 plan.md → `speckit-boxer` 驗證（參照物＝spec.md，嚴格對齊；偏離 spec 即 finding）。
4. **Tasks**：dispatch subagent 執行 /speckit.tasks 產出 tasks.md → `speckit-boxer` 驗證（參照物＝plan.md：任務可溯源、覆蓋完整、無憑空新增；**需求追溯**：每個任務必須引用需求編號（FR/SC），boxer 核對 spec 需求全覆蓋——無任務對應的需求即 finding）。
5. **Implement**：tasks 通過後按 tasks.md 拆解，**一個 task 指派一個 subagent**——每個任務由專屬 subagent 單獨執行（禁止同一 subagent 串行領取多個任務），依全局規則 2 的並行上限分批派發；每個任務按全局規則 21 兩段 dispatch——段 A 盲態測試作者（test-first）、段 B 實作者；每個任務 dispatch 前向 events.jsonl append 一條 run_dispatched 事件（payload 的 task_id 寫任務編號（Txx）、anchor 寫簡名）。subagent prompt 註明：只執行 /speckit.implement 中該單一任務的流程、遵守全局規則 8 證據紀律、規則 10 驗收紀律（不得調整驗收條件繞過測試）與規則 12 完成判定契約（完成須附可復驗證據，任務級核驗與批次級復跑見該條）、完成後按全局規則 7 commit。全部任務完成 → 規則 20 雙 boxer 終驗（兩個獨立驗證者並行、分歧 fail-closed，參照物＝spec.md / plan.md / tasks.md + constitution 合規條款 + **需求→測試映射閉合**：每項 FR/SC 至少一條驗證證據錨點——測試用例或驗收記錄，缺口即 finding），依全局規則 6 裁決契約路由。
6. **收尾**：驗收不合格 → triage 裁決回退到哪一步（strike 計數繼續累计）；通過或用戶接納遺留問題後，回填 precheck 承諾的 AGENTS.md / README.md 內容，輸出產物清單 + 已知問題 + strike 史，並 record_skill_run。完成判據追加：覆盤物料齊備——`events.jsonl`、`open-questions.jsonl`、`triage-log.md` 均存在且非空（舊 feature 目錄無 events.jsonl 者先按規則 14 lazy 遷移），且事件重放無未閉合 run（全部有終態事件；有殘留則先執行規則 14 的 recovery_scan、再做最後一次批量 metrics 回填）；隨後提示用戶可調用 `speckit-summary` 做 feature 覆盤審計。覆盤產出的 prompt 改進清單（OQ `prompt_fix_candidate` 與 summary Action Items）按全局規則 13 落點處置——寫入技能層，不改官方 speckit 文件。

## 常見陷阱 / 例外處理

- subagent 回報「完成」但產物缺漏：orchestrator 只核驗文件與勾選清單的存在性，不合格就重派；不親手補寫內容。重派記為新 run（round+1），舊行保留。
- 長流程上下文耗盡：以 hyperdrive-state.md + events.jsonl（唯一台賬）為準，新 subagent 可從台賬接手——接手後先執行規則 14 的 recovery_scan（含對未閉合 run 做一次批量 metrics 回填），再繼續推進。

## 禁止事項

- 不 inline 產出任何階段產物；不跳過任何階段或其 validator。
- 三振出局後未獲用戶裁決前，不自動繼續推進。
- 不修改、回填或刪除 events.jsonl / open-questions.jsonl 的歷史行——一切「回填」以 append 新事件實現；不繞過狀態機（規則 4）直接改 run 狀態；舊 feature 的 runs.jsonl 只讀不寫。
