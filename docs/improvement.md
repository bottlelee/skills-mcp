# `speckit-hyperdrive` 改進優先級清單

> **v2 修訂（2026-12-30）**：逐項對照现行技能 **v13**（`skills/speckit-hyperdrive.md`）與相關技能（speckit-boxer / speckit-triage / speckit-precheck / speckit-summary），為每項標註覆蓋狀態並重排實施順序。原清單的優先級屬於技術評估，本版再扣除「v13 已做掉的部分」——避免重複工程。
>
> **流程制約**：技能內容改動一律走 skills MCP `propose_skill_change` → 用戶同意 → `apply_skill_change` 兩階段寫入；repo 根目錄 `skills/` 鏡像隨 git commit 同步。不可直接改檔案。

## 狀態圖例

| 標記 | 含義 |
|---|---|
| ✅ 已覆蓋 | v13 已落實，仅需確認或結案 |
| 🟡 部分覆蓋 | 機制已存在，但條款分散／不完整，補條款即可 |
| 🔴 新工作 | v13 無對應機制，需新增設計 |

---

## 🔴 P0：必須優先修復

直接影響流程正確性、資料一致性及驗證可信度。

| ID | 改進項目 | 現況（v13 對照） | 具體措施 | 驗收標準 |
|---|---|---|---|---|
| P0-01 | Git Commit 時機統一 | 🟡 部分——「verifier 綠了才 commit」（規則 12c）、「metrics 回填在 commit 前」（規則 5）已存在，但順序散落在規則 5／7／12 三處 | 收斂為單一「Commit 契約」條款：任務完成 → 獨立驗證 → Metrics 回填 → Commit，顯式寫出順序與各步驟失敗分支 | 驗證失敗時不得建立正式檢查點；條款可一處讀完整個時序 |
| P0-02 | JSONL Append-only 一致性 | 🔴 新——現行設計為「骨架行＋就地回填 running 行」：append-only 但回填是受控原地修改，非 Event Sourcing | 改用 Event Sourcing：所有狀態變更（dispatch、gate、commit、回填）皆為新事件，狀態由事件日誌重建 | 所有狀態可由事件日誌完整重建；向後相容：舊 runs.jsonl 可讀取或遷移 |
| P0-03 | Gate 結果結構化 | 🔴 新——boxer 輸出自然語言末行 `GATE: PASS` / `GATE: FAIL (<n> blocking)`，hyperdrive 規則 6 以其為唯一路由依據，無 schema 校驗 | 使用 JSON Schema 定義 verdict（status / blocking_findings / recorded），boxer 與 orchestrator 兩端同時改；解析失敗一律視同 FAIL（fail-closed） | 格式錯誤不得被當作 PASS；findings 結構化後可直接餵 triage |
| P0-04 | Subagent 執行狀態機 | 🟡 部分——runs.jsonl 已有 `status=running/ok`＋null+notes 降級，但無正式狀態枚舉與轉換規則 | 定義 pending、running、verified、failed、cancelled 狀態與合法轉換表；非法轉換記入台賬並 halt | 禁止非法狀態轉換；狀態可由事件日誌重放驗證 |
| P0-05 | 崩潰恢復與冪等性 | 🟡 部分——有 run_id、有斷點接手（hyperdrive-state.md＋台賬＋殘留 running 行批量回填，見「常見陷阱」），但無 attempt_id，恢復後重複 commit／重複 dispatch 無冪等防護 | 引入 run_id／task_id／attempt_id 三元組；恢復時先做「副作用核對」（commit 是否存在、run 行是否已 verified）再繼續 | 中斷後恢復不會重複執行已完成的副作用操作 |
| P0-06 | 驗收條件不可繞過 | ✅ 基本覆蓋——規則 10「驗收紀律」已完整（調整請求審計、acceptance-relaxation 記錄、boxer 復核、三振出局） | 僅需補「原始驗收基準強制保留」：調整請求通過後原條件仍存檔可對照 | 未經授權不得刪除測試或放寬斷言；調整前後基準可追溯 |

**修訂後建議：P0 的實際新工作只有 P0-02／03／04／05；P0-01／06 是條款級修補，可與前者順路完成。**

---

## 🟠 P1：高優先級

主要提升多 Agent 協作可靠性及自動化決策安全性。

| ID | 改進項目 | 現況（v13 對照） | 具體措施 | 驗收標準 |
|---|---|---|---|---|
| P1-01 | DAG 任務依賴管理 | 🔴 新——dispatch 無依賴概念；但 Spec Kit tasks.md 可能已含任務順序／[P] 標記，可優先利用現有產物而非另建格式 | 為 Tasks 增加 depends_on、blocked_by（先盤點 tasks.md 現有結構再決定） | 前置任務未完成時不得執行依賴任務 |
| P1-02 | 並行工作區隔離 | 🔴 新——規則 11 現行方向相反（所有 subagent 鎖定同一 workdir） | 使用 Git Worktree 隔離 Subagent | 並行任務不會互相覆寫檔案 |
| P1-03 | HYPERDRIVE 風險分級 | 🟡 部分——已有 HYPERDRIVE ON/OFF 二元模式＋規則 3 兩處豁免（三振、終驗失敗）强制人工介入 | 增加 low、medium、high 決策等級，把現有豁免項納入 high 的顯式定義 | 高風險操作必須人工批准 |
| P1-04 | Triage 裁決標準化 | 🟡 部分——speckit-triage 已有指紋化台賬＋裁決分類（proceed／rework／halt），缺顯式映射表 | 建立 Failure Category 與 Rollback Mapping 對照表，裁決報告引用 category | 相同類型問題採用一致的回退策略 |
| P1-05 | Retry Policy | 🟡 部分——三振出局（同指紋第三次）已是全局停止條件 | 補充 per-task 最大重試次數與錯誤指紋定義，與 triage 指紋共用 | 重複失敗不會形成無限循環 |
| P1-06 | 任務驗證隔離 | 🟡 部分——規則 12(c) 已有批次級 verifier subagent 實跑測試 | 補「唯讀」條款：verifier 不得修改被驗證產物，只回報 findings | Verifier 不能修改被驗證產物 |
| P1-07 | Constitution 版本鎖定 | 🔴 新——規則 1 按需注入 constitution 全文，但未記錄版本 | 每次 Run 記錄 Constitution Hash 於 runs.jsonl anchor | 可追溯每個任務使用的規範版本 |
| P1-08 | 結構化需求追溯 | 🟡 部分——boxer 對 tasks 的驗證已含「任務可溯源、覆蓋完整」，但為人工裁量、非結構化映射 | 建立 Requirement → Plan → Task → Test 映射產物 | 每項需求都有對應驗收證據 |

---

## 🟡 P2：中優先級

提升執行效率、可觀測性與長期維護能力。

| ID | 改進項目 | 現況（v13 對照） | 具體措施 | 驗收標準 |
|---|---|---|---|---|
| P2-01 | Token Budget 管理 | 🔴 新 | 設定 Run、Stage、Task 預算 | 超出預算時觸發明確策略 |
| P2-02 | 動態並行控制 | 🔴 新——規則 2 默認並行度 1 是現行基線 | 根據 DAG、資源限制及衝突風險調整並行度 | 不超過配置的並行上限 |
| P2-03 | Metrics 標準化 | ✅ 已覆蓋——台賬格式節已宣告 token 字段對齊 OTel GenAI semconv（gen_ai.usage.*） | 仅需確認實際回填數據與 semconv 一致 | 可統計各階段 Token、時間及失敗率 |
| P2-04 | Prompt 版本追蹤 | 🔴 新——skill version 存在於 frontmatter，但未記入 runs | 記錄 Skill Version、Prompt Hash 於每 run | 每次執行可追溯 Prompt 版本 |
| P2-05 | 自動覆盤分析 | 🟡 部分——speckit-summary 已做 feature 覆盤審計 | 擴展為分析 Runs、Open Questions、Triage Log 自動生成帶證據的改進建議 | 自動生成具證據的改進建議 |
| P2-06 | Context 壓縮策略 | 🟡 部分——「常見陷阱」已有 hyperdrive-state.md＋台賬接手機制 | 標準化為結構化狀態摘要模板，恢復後核對未解決問題清單 | 恢復後不遺失未解決問題 |
| P2-07 | Git Commit Metadata | 🔴 新 | Commit message 加入 Run ID、Task ID、Stage | Commit 可對應執行記錄 |
| P2-08 | Precheck 結構化 | 🟡 部分——precheck 已輸出逐項 ✅/⚠️/❌ 清單，機械可讀但非 JSON | 將環境檢查輸出轉成 JSON | 所有檢查結果可機械判讀 |
| P2-09 | Skill 正文容量管理 | 🔴 新（2026-12-30 實測觸限）——hyperdrive 正文 20280/20480 bytes（99%），任何實質性新條款都會撞服务器 body 上限（propose 直接 validated=False）｜✅ 拆分已落地（2026-12-31：規則 14 恢復／lazy 遷移機制→ledger v5 §恢復與 lazy 遷移、政策留 hyperdrive v22；提案口徑餘量 466 B） | 二選一：拆分（把「台賬格式＋附件腳本」拆成獨立 skill、以 depends_on 串接）或持續壓縮；並規定每次 propose 前檢查 body 位元組數 | 不再出現因 body 超限被拒的提案；hyperdrive 至少保留一輪實質性新增的餘量 |

---

## 🟢 P3：長期優化

全部為新工作（v13 無對應機制）。

| ID | 改進項目 | 具體措施 |
|---|---|---|
| P3-01 | Mutation Testing | 檢查測試能否發現程式碼缺陷 |
| P3-02 | Property-Based Testing | 驗證程式的不變條件 |
| P3-03 | Agent 能力路由 | 根據任務類型選擇適合的模型 |
| P3-04 | 執行成本分析 | 比較不同 Agent 配置的成本與品質 |
| P3-05 | Skill Regression Testing | Skill 修改後自動執行回歸測試 |
| P3-06 | MCP 工作流程整合 | ✅ 已完成（2026-12-31）——004-mcp-workflow-tools 交付：`workflow_record_event`／`workflow_parse_gate`／`workflow_query_metrics` 三工具上線（獨立 Spec Kit 週期＋`make test` 容器門檻 GREEN＋boxer-accept ACCEPT＋retrospective r087） |
| P3-07 | 審計報告生成 | 自動輸出完整 Feature 執行報告 |
| P3-08 | Workflow 可視化 | 展示 DAG、執行狀態及失敗回退路徑 |
| P3-09 | 容器 gate 鏡像新鮮度 | 🔴 新（2026-12-31、OQ-018）——A5 batch 期間 worktree 内 `make test` 産生陳舊鏡像（树 predates r088／r090、false-green [100%] exit-0；内容標記核験抓获、--no-cache 重建解決；根因未確認、疑 buildah COPY 層緩存復用） | Makefile 強制新鮮度：默認 `--no-cache`（OQ-018 建議項、hyperdrive-auto 已採納）或 embedded git-sha build-arg＋運行時断言；修复前維持「gate 判定前核験鏡像内容 vs 受測树」運行紀律 | 容器 gate 不再出現 false-green；鏡像内容与受測树一致有機械保証 |

---

# 修訂後建議實施順序

```text
Phase 1：核心可靠性（P0）
│
├── P0-03 Structured Gate        ← 最脆的單點：自然語言 verdict 是全局路由依據
├── P0-01 Commit 契約收斂        ← 條款級，最便宜，順路做
├── P0-04 狀態機                 ← 為 02／05 提供轉換语义基礎
├── P0-02 Event Sourcing         ← 狀態機的事件承載（含舊格式相容）
├── P0-05 冪等與恢復             ← 依賴 02 的事件日誌與 04 的狀態定義
└── P0-06 驗收基準保留           ← 條款級收尾
        │
        ▼
Phase 2：多 Agent 協作（P1 中影響串行模式的部分）
│
├── P1-06 Verifier 唯讀條款      ← 條款級
├── P1-04 Triage Category 映射   ← 條表級
├── P1-05 Retry Policy           ← 與 triage 指紋共用
└── （P1-01 DAG / P1-02 Worktree 押後至啟用並行模式前，見原則一）
        │
        ▼
Phase 3：決策與追溯
│
├── P1-03 風險分級
├── P1-07 Constitution Hash
└── P1-08 需求追溯
        │
        ▼
Phase 4：效率與可觀測性
│
└── P2 全部項目（P2-03 已覆蓋，仅確認）
        │
        ▼
Phase 5：進階能力
│
└── P3 按需求實施
```

## 最值得先處理的五項（修訂版）

以最小改動取得最大可靠性收益：

1. **P0-03：結構化 Gate**——自然語言 verdict 解析是全流程單點故障，改 boxer 輸出端＋hyperdrive 解析端兩處。
2. **P0-02：Event Sourcing**——一次性解決審計日誌一致性，含舊格式相容方案。
3. **P0-05：冪等與崩潰恢復**——防止重複 commit／重複 dispatch 產生副作用。
4. **P0-01：Commit 契約收斂**——純條款級，與上述改動同一批 propose 順路完成。
5. **P1-06：Verifier 唯讀條款**——純條款級，補上 12(c) 的權限缺口。

（原清單第 5 項 P1-02 Worktree 隔離按「避免過度工程化」原則押後——默認並行度為 1，串行模式下無實際風險暴露。）

### 實施時的兩個重要原則

**第一，避免過度工程化。**

目前預設並行度為 1，可以先保留串行執行。DAG 排程與 Worktree 隔離應在啟用並行模式之前完成，不必阻礙串行模式的其他改進。

**第二，保持向後相容。**

現有 `runs.jsonl`、`open-questions.jsonl`、`hyperdrive-state.md` 已經承擔恢復與審計功能。重構時應提供舊格式讀取或遷移方案，避免破壞既有執行記錄。

---

## 實施進度（2026-12-31 更新）

| 日期 | 項目 | 落地結果 |
|---|---|---|
| 2026-12-30 | P0-01、P0-03、P1-06、P0-06 | boxer v3→v4（gate-json 結構化裁決塊）；hyperdrive v13→v15（fail-closed 路由、五步 Commit 契約、verifier 唯讀、驗收基準保留、規則 10 引用掃尾） |
| 2026-12-30 | P0-02、P0-04、P0-05 | hyperdrive v15→v16（**純 Event Sourcing**：events.jsonl 唯一 run 台賬、run 狀態機、冪等與崩潰恢復、lazy 遷移；runs.jsonl 退役為只讀歷史）；summary v3→v4（events 重放／舊格式雙讀） |
| 2026-12-30 | P1-04、P1-05 | triage v2→v3（Failure Category × Rollback Mapping 表、台賬第 5 欄、裁決報告帶 category）；hyperdrive v16→v17（Retry Policy：per-task 上限 3、階段級停止條件、gate-malformed 系統性 halt） |
| 2026-12-31 | P1-03、P1-07、P1-08（＋P2-09 拆分） | **新建 speckit-hyperdrive-ledger v1**（台賬格式契約拆分：事件 schema／fold／命名／回填協議）；hyperdrive v17→v18（決策風險分級、constitution_hash、需求追溯＋映射閉合；正文 21023→17544 bytes，容量餘量恢复 ~2.9KB）；summary v4→v5（契約引用改指 ledger skill） |
| 2026-12-31 | P2 全部收尾（01／02／04／05／06／07／08） | hyperdrive v18→v19（規則 16 Token Budget 三級預算＋超支明確策略、規則 2 衝突感知降並行＋DAG/worktree 前置註記、skill_version、state.md 內容契約＋接手核對、commit 帶 `{run_id}·{stage}`、步驟 1 precheck-json fail-closed 判據）；ledger v1→v2（run_dispatched schema＋skill_version）；precheck v2→v3（precheck-json 區塊＋欄位契約）；summary v5→v6（自動分析：fold 重放聚合＋建議綁定證據） |
| 2026-12-31 | 默認並行 3＋P1-01／P1-02＋P3-01～05／07／08 | **新建 speckit-parallel-exec v1**（依賴閘 blocked_by、衝突檢查、worktree 生命週期、integrator 整合、merge 衝突路由、串行降級）；hyperdrive v19→v20（**默認 N=3**、規則 2 指向 parallel-exec、規則 11 worktree 豁免、規則 13 落點後回歸＝P3-05、新規則 17 Agent 能力路由＋agent/model 入賬＝P3-03）；ledger v2→v3（run_dispatched＋agent/model/blocked_by?、commit_landed＋integrate?）；boxer v4→v5（mutation probe＝P3-01、property-based probe＝P3-02，均於一次性副本執行守唯讀紀律）；summary v6→v7（配置成本×品質分析＝P3-04、審計附錄：全 run 清單＝P3-07＋mermaid workflow 圖＝P3-08） |
| 2026-12-31 | **A5 修復 batch 閉環**（T24 F1–F9、T27） | r088＋r090 落地（`52f71b4`/`ac973b9`）、r091 verifier PASS（52 攻撃腿）、容器 gate 双 GREEN（batch 树 1268／合并树 1274）、merge `b61010f`；陳舊鏡像事故（false-green 抓获）→ OQ-018＋P3-09 backlog；ledger v6（P_L3、用戶同意）；P2-09 拆分＋ontology push 同輪閉環 |
| 2026-12-31 | **P3-06 閉環——backlog 31/31**＋T26 token budget 取消 | 004-mcp-workflow-tools 完整 Spec Kit 週期交付：implement 31/31、T031 DELIVERED（make test 容器 gate GREEN 1230/0/0＋quickstart 七段 122/122、f66e737）；boxer-accept ACCEPT（r086，F1–F9 recorded non-blocking/T24）；retrospective（r087，f567dd0）。Post-feature 兩階段（用戶同意已 apply）：ledger v3→v4（stage 枚舉 14 值／rename 驗證 `.data.title`／model `str | null`／append 後驗證紀律／workflow 三工具節）＋boxer v5→v6（severity 四值統一）。T26：token budget 完全取消——hyperdrive 規則 16 取消注記（v20→v21）＋summary 預算條款移除（v7→v8）——用戶同意已 apply |

**全部 31 項完成**（P0×6、P1×8、P2×9、P3×8）——P3-06（MCP 工作流程整合）經獨立 Spec Kit feature 004-mcp-workflow-tools 閉環：specify→plan→tasks→implement 完整週期＋`make test` 容器門檻（Principle I），三工具上線（`workflow_record_event`／`workflow_parse_gate`／`workflow_query_metrics`；boxer-accept ACCEPT、retrospective r087）。注意：hyperdrive 正文實測 20896 B（resource 口徑）已達 20480 B 上限——規則 16 取消（T26 裁決）後縮至 20476 B（餘量 4 B）；P2-09 拆分（規則 14 機制→ledger v5 §恢復與 lazy 遷移、政策留 hyperdrive v22）後 20014 B（提案口徑、餘量 466 B）——拆分閉環；後續實質性條款一律由 ledger／boxer／parallel-exec／新技能承接，hyperdrive 只做指針與裁量。**Token budget** 經用戶裁決取消（2026-12-31、T26）——P2-01 之落地（hyperdrive v19 規則 16）因裁決失效，歷史記錄保留。
**設計取捨記錄**：P0-02 採純 ES 單軌（用戶裁決：倉庫尚新，雙軌冗餘是可接受的損失）；歷史 feature 目錄零侵入（summary 雙讀兜底＋lazy 遷移，不強制搬遷）。

---

## 總結

| 狀態 | 項目數 | 說明 |
|---|---:|---|
| ✅ 已覆蓋 | 2 | P0-06（基本）、P2-03 |
| 🟡 部分覆蓋 | 11 | 條款級修補即可：P0-01／04／05、P1-03／04／05／06／08、P2-05／06／08 |
| 🔴 新工作 | 18 | 含全部 P3；P0／P1 中的新工作為 P0-02／03、P1-01／02／07、P2-09 |
| **合計** | **31** | |

**最終建議：先完成 P0（實際新工作僅 4 項），再補 P1 條款級缺口；DAG／Worktree 押後至啟用並行模式前；最後才優化 Token 成本和並行效能。**