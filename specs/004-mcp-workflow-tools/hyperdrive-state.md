# hyperdrive-state — 004-mcp-workflow-tools

- 當前階段與 gate 狀態：**feature 收口——已交付／已驗收／已覆盤；post-close 三 Hold 執行中：A5 修復（r088 落地、r090 addendum 開跑）、P2-09 CLOSED、ontology CLOSED**
  - specify CLOSED（e8a39c0）；plan CLOSED（e18cb77、boxer r014 gate PASS）；tasks CLOSED（8c8d3d3、boxer r018 gate PASS＋F1–F7 absorb）
  - **implement 31/31 全數落地**（master）：T030 host iteration GREEN（1230/1230、零 skip/xfail、FR-024 双後端 289/289 対称、ba47cb6）；T031 **DELIVERED**（r085：make test 容器 gate GREEN——exit 0、junitxml 1230/0/0＋7 設計内 skip、image d90abdd054dc、208s；quickstart 七段 122/122 checks PASS；f66e737）
  - boxer-accept **ACCEPT**（r086：gate-json PASS blocking 0；AP-2/3/4/5＋hermeticity 独立復核 CONFIRMED SAFE；FR/SC 閉環無 gap；容器 gate 独立重跑 GREEN；F1–F9 recorded non-blocking——T24、503aa83）
  - retrospective **落地**（r087：f567dd0、+531 行——七節＋附錄 A 86 runs／B mermaid DAG）
- HYPERDRIVE 模式：ON（全自動；open questions 自動採納、高危操作才停）
- 階段輪次／attempt：T1–T25 strikes all =1（無三振）；implement 31/31 任務全數 round 1 落地、0 重派；stage rework 3 輪（specify/plan/tasks、全単輪收口）＋1 執行缺口修復（r080/T23）
- Token budget：**已完全取消**（用戶裁決 2026-12-31、T26）——無預算值、無超預算 halt、無累計消耗呈報；tokens 僅作為 audit 數據記錄於台賬 metrics_backfilled（fold／metrics 格式不變）。歷史數字存檔（burn 5,418,022、覆蓋 59/86——retrospective.md §②）。技能固化已 apply（用戶同意）：hyperdrive v21（規則 16 取消注記、提案口徑 20476 B）＋summary v8（「預算消耗核對」移除），両鏡像已同步
- 未解決問題摘要：OQ-001–017 全數自動採納閉環。**post-feature 提案全數已 apply（用戶同意 2026-12-31）**：
  - P_L `speckit-hyperdrive-ledger` v3→v4 — `prop-20261231-124705-753418e5ba92`（PF-1 stage 枚舉 11→14；PF-2 rename 驗證 `.data.title`；PF-4 `model` str|null 契約形態＋workflow 三工具節；append 後驗證紀律：misfile 教訓＋T25 枚舉一致性）
  - P_B `speckit-boxer` v5→v6 — `prop-20261231-124047-0d97a91d7b79`（PF-3 severity 枚舉 {CRITICAL,HIGH,MEDIUM,LOW} step 4＋step 6 統一）
  - hyperdrive v20 実測 20896 B ＞ 20480 B body 上限——P_L／P_B 承載全部新增；T26 取消提案已 apply：hyperdrive v21→**v22**（P2-09 拆分、規則 14 機制→ledger v5、提案口徑 20014 B、餘量 466 B）＋summary v8；**P_L2 ledger v4→v5**（P2-09 拆分承接、`prop-20261231-144028-5d27f5c5e202`＋`prop-20261231-144028-5690a1c040dc`、用戶同意、`4135d98` 鏡像入庫）——P2-09 CLOSED
- T24 boxer findings（F1–F9）處置：全部 recorded non-blocking；**A5 修復 batch——verification PASS、容器 gate 跑中**（用戶指示 2026-12-31「from 1 to 3, go」）：r088（孫悟空、`52f71b4`）F1/F3/F4/F6/F7/F8 修復＋F2 契約明文＋F5 钉；r090（豬八戒、`ac973b9`）F7 addendum——ENAMETOOLONG 三表面收口（mkdir＋両 stat 表面、只包該 errno）；**r091（沙悟淨、唯読）VERIFIER PASS**：F1–F8＋addendum 全 CONFIRMED（52 攻撃腿）、host suite 1268 passed、守衛矩陣零 diff＋41 passed、契約 strictly bounded、commit identity 核験過；metrics 已収集（r088/r089/r090/r091、.tmp/metrics-a5.json）。待辦：gate GREEN → merge → T27＋metrics 入賬＋收尾
- T25 stage 漂移：e0420–e0424（r087 記賬、5 行）`stage=retrospective` 不在枚舉——依 A12 原地修復為 `retro`（working-tree 狀態、未 commit、無 committed history 改寫）；e0425 記錄事件＋P_L v3 guardrail 延伸
- **T28 ledger 格式修復（2026-12-31、`6dea5e1`＋空行修復 commit）**：74 條五位 event_id（e00153–e00390、r031–r082 会话綁定腳本、37 對）違 `^e\d{4}$` class-3——fold 對真实台賬 fail-closed（實証、feature 自身 query 工具自 r082 失效）。依 A12/N2 正規化：零撞號、零語義変更、全維度審計干净、fold GREEN（441→443 events）。guardrail 延伸候選：append 後驗證加 event_id 格式檢查（ledger skill 下次提案）
- 下一步動作：**三 Hold 收口序列**——① r090（F7 addendum）落地 → ② 独立復験（沙悟淨、唯読：F1–F8＋r090 全 finding 重探＋全量 suite）→ ③ 容器 gate `make test`（Constitution I、worktree）→ ④ merge master＋T27 記賬 → ⑤ 收尾 commit（含 e0441＋ledger sync）。已完成：P2-09 拆分（v5/v22、`4135d98`）、ontology push（r089 verified：14/14 records promoted、batchId hyperdrive-004-retro-20261231）、T28 ledger 修復
- Handoff notes／carry-over：README「Project layout」樹未列 `src/mcp_skills/workflow/` 套件（T026 範圍外、carry-over 在案）；tasks.md T026 義務 (b)「(none」typo 已依 contracts §5 权威採用「no」（原文未改）；測試隔離紀律（`PYTHONPATH=$PWD/src`、`-o addopts=""`）留未來 worktree 用