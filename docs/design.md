# Skills MCP 服務設計

- 日期：2026-11-23（v2：已納入 2026-11-23 審閱決策，見 §11）
- 狀態：**已審閱並確認**（2026-11-23 全部決策定案，見 §11）
- 需求來源：`docs/draft.md`；設計討論見 `docs/idea.md`
- 技術方向：Python + 官方 `mcp` SDK（FastMCP）；transport：stdio + HTTP 雙端點（`/sse` SSE、`/mcp` Streamable HTTP）
- 審批機制：兩段式 tools（`propose` → 用戶同意 → `apply`）+ client 端 tool approval 硬攔截
- 部署：容器化（podman build/run）；**所有測試必須在容器內通過**

---

## 1. 目標與定位

為 agent 提供一個可復用的「程序性記憶 / SOP 庫」，形成閉環：

**發現（index）→ 按需載入（skill 全文）→ 執行 → 覆盤（記錄執行）→ 演進（更新既有 / 沉澱新建）**

分工（對應 idea.md 的「MCP 層 vs Agent 宿主層」邊界）：

- **服務（MCP server）負責**：resources 暴露、狀態存儲、寫入校驗、版本與審計、客戶端通知。
- **agent 負責**：「哪個 skill 匹配任務」「執行後要不要更新」的判斷。服務透過 server instructions 與各 tool 的 description 指導這個判斷（draft 需求 5 的落地）。

設計原則：

1. **漸進式揭露**：index（輕量）→ 全文（按需）→ 歷史（按需）；絕不一次把所有 skill 塞進 context。
2. **一切寫入走兩段式**：propose（校驗 + 產 diff，不寫入）→ apply（用戶同意後寫入）。
3. **追加 + 原子**：history / audit / runs 均 append-only；文件寫入用臨時檔 + rename。
4. **純文本存儲**：Markdown + JSONL，git-friendly，人類可直接閱讀與 diff。
5. **單一事實來源**：index 全部自動生成，不手動維護。

---

## 2. 功能清單

| # | 功能 | 來源 | 說明（章節） |
|---|---|---|---|
| F1 | skills 作為 MCP resources 暴露 | draft-1 | 唯讀 resources：index / skill / history / version / proposal / template（§4.2） |
| F2 | project / global 分存儲 | draft-2 | 兩個獨立 scope；local 模式為獨立目錄、sqlite 模式以 `(scope, skill_id)` 鍵於同一 store；同名可共存，URI 與 tool 參數帶顯式 scope（§3.1 / §3.8） |
| F3 | index.md；接入時只返回 index 目錄 | draft-3 | `resources/list` 只返回 URI 目錄；instructions 要求任務開始先讀 `skills://index`（§4.1 / §4.2） |
| F4 | agent 可讀取 / 新建 / 更新 skill | draft-4 | 讀 = resources；建 / 改 = 兩段式 tools（§4.3） |
| F5 | MCP description 告知判斷策略 | draft-5 | server instructions 完整決策策略 + 每個寫入 tool 的 description 帶判斷要點（§4.1） |
| F6 | 更新需用戶同意並展示差異 | draft-6 | propose 回傳 unified diff，agent 必須完整展示，用戶同意後 apply（§5） |
| F7 | 歷史版本，默認保留最近 10 個 | draft-7 | `history.jsonl` + `versions/`，可配置 prune（§6） |
| F8a | 標籤與關鍵詞檢索 | 擴展 | `search_skills`，供新建前去重與精確過濾（§4.3） |
| F8b | 執行記錄與統計 | 擴展 | `record_skill_run` → `runs.jsonl`；統計進 index 與 run 回應，作為「要不要更新」的判斷依據（§4.3） |
| F8c | 提案（proposal）管理 | 擴展 | list / discard；TTL 過期；同 skill 被 apply 後自動失效（§5） |
| F8d | 回滾 | 擴展 | `propose(action=rollback, target_version)`；產生新版本，歷史不丟（§6） |
| F8e | 歸檔（軟刪除）+ 恢復 | 擴展 | `propose(action=delete)` 整目錄移入 `archive/`；`propose(action=restore)` 還原為新版本；不提供直接硬刪（§4.3） |
| F8f | scope 遷移（晉升 / 降級） | 擴展 | `propose(action=move)`：project → global（已驗證通用性）等；不改內容版本（§4.3） |
| F8g | 校驗與去重提示 | 擴展 | frontmatter / 章節校驗；create 時相似名稱 warning（落地 idea.md 的去重檢查）（§7） |
| F8h | 審計日誌 | 擴展 | `audit.jsonl`：who / when / what / why / proposal id（§3.6） |
| F8i | 並發保護 | 擴展 | per-skill flock + 原子寫 + 內容 hash 失效機制（§7） |
| F8j | 客戶端變更通知 | 擴展 | 寫入後發送 `notifications/resources/updated`（§4.3） |
| F8k | 密鑰掃描警告 | 擴展 | 內容命中 key / password 特徵時在 propose 結果中 warning，apply 前用戶須確認（§7） |
| F8l | git-friendly | 擴展 | local 模式全純文本，可對目錄 init git 獲得無限歷史（§6） |
| F8m | 同意硬攔截（client tool approval） | 決策 1 | `apply_skill_change` 在 client 端配置為必須用戶批准；兩段式 + 審計為縱深防禦（§5.1） |
| F8n | 集中存儲後端 | 決策 2 | `StoreBackend` 抽象：LocalFS / SQLite 雙實現；HTTP 中心模式下 global 與 project 跨機共享（§3.8） |
| F8o | LLM 輔助合併建議 | 決策 3 | propose 回傳 `merge_candidates`（相似度證據）；agent（LLM）判斷 duplicate/subcase 並向用戶提合併建議（§4.4） |
| F8p | 雙 HTTP 端點 | 決策 4 | 同進程提供 `/sse`（SSE）與 `/mcp`（Streamable HTTP）；可選 Bearer token（§4.5） |
| F8q | 容器化部署 | 新需求 | Dockerfile + podman；HTTP 模式掛載 `/data`；測試門禁：全部測試在容器內通過（§10） |
| F9 | 數量上限與淘汰 | 新需求（2026-11-26） | 每 scope ≤ 50 active skills（可配置，0=不限）；撞頂 propose/apply 硬擋 `CAP_REACHED`（附 `eviction_candidates` 證據）；index 容量標記 + ≥90% 壓力預警；淘汰永遠走人工兩段式歸檔；歸檔保留期 GC（§3.10） |
| F10 | skill 附件腳本（內嵌 A′） | 討論定案（2026-11-26） | skill 可內嵌配套數據處理腳本（`skill.md` 的 `## 附件腳本` 節、每 stage 一個子節）；版本化單位 = 整包（SOP + 全部腳本）；body >50KB 為升方案 B（獨立 asset）觸發；server 不執行腳本（§3.11） |

---

## 3. 存儲設計

### 3.1 目錄結構

```
$MCP_SKILLS_HOME/                   # global scope，默認 ~/.mcp-skills
├── index.md                        # 自動生成（實體化，供人類 / git）
├── skills/
│   └── <slug>/
│       ├── skill.md                # 當前版本（frontmatter + 正文）
│       ├── history.jsonl           # 版本元數據，保留最近 N（默認 10）
│       ├── versions/
│       │   └── v<N>.md             # 歷史全文，保留最近 N
│       ├── runs.jsonl              # 執行記錄，ring buffer，默認 200
│       └── .lock                   # flock 鎖文件
├── proposals/
│   └── <proposal_id>.json          # 待審批 / 已終態提案
├── archive/
│   └── <slug>__<YYYYMMDD-HHMMSS>/  # 歸檔的 skill（整目錄移入）
└── audit.jsonl                     # 全部寫操作審計

<projectRoot>/.mcp-skills/          # project scope，結構與上完全相同
```

- server 啟動時自動創建缺失目錄，並生成空 index。
- `MCP_SKILLS_PROJECT` 未設置時 project scope 禁用（instructions 中說明；tool 調用時報 `SCOPE_DISABLED`）。
- 兩個 scope 根目錄各自自包含（proposals / archive / audit 不跨 scope）。
- 時間戳：**存檔與 hash 基準一律用 UTC ISO8601**；文檔中 `+08:00` 僅為示意（review 定案 D3）。

### 3.2 `skill.md` 格式

```markdown
---
name: db-migration-check
description: DB schema 遷移前的必做檢查清單（備份、回滾腳本、鎖表窗口）
scope: project
tags: [database, migration, checklist]
version: 3
created: 2026-11-01
updated: 2026-11-23
---

## 適用場景
（何時該用；觸發條件）

## 前置條件
（環境 / 權限 / 依賴）

## 步驟
1.

## 常見陷阱 / 例外處理
（偏離與例外的沉澱點，執行覆盤最常改的區塊）

## 禁止事項
```

- `name` 必須與目錄 slug 一致；`description` 是 agent 匹配的第一依據，要求一句話、具體、可判斷。
- 執行統計**不**寫進 frontmatter（避免每次 record_run 都改寫 skill.md），讀取時從 `runs.jsonl` 計算。
- 同一份骨架以 `skills://template` resource 提供給 agent 抄寫。

### 3.3 `history.jsonl`（append-only）

```json
{"version":3,"ts":"2026-11-23T10:00:00+08:00","action":"update","reason":"補充回滾步驟","source":"agent","session":"s-123","prev_sha256":"…","content_sha256":"…"}
```

- `source` 目前恒為 `agent`（無手動路徑），保留為擴充點（review 定案 D2）。

### 3.4 `runs.jsonl`（append-only，ring buffer）

```json
{"ts":"2026-11-23T09:12:00+08:00","outcome":"failure","notes":"步驟 3 備份命令在從庫上超時，需先確認主從狀態","session":"s-123"}
```

- ring buffer：local 以「重寫留最後 N 行」、sqlite 以 `DELETE` 留最後 N 行，**觀察行為一致**（review 定案 D1）。

### 3.5 Proposal（`proposals/<id>.json`）

```json
{
  "id": "prop-20261123-101203-ab12cd",
  "status": "pending",
  "created": "2026-11-23T10:12:03+08:00",
  "expires": "2026-11-24T10:12:03+08:00",
  "action": "update",
  "scope": "project",
  "skill_id": "db-migration-check",
  "reason": "兩次失敗都在步驟 3 備份超時，補充主從狀態確認",
  "session": "s-123",
  "base_sha256": "…",
  "content_sha256": "…",
  "content": "<目標完整內容 markdown>",
  "diff": "<unified diff>",
  "warnings": ["相似既有 skill: db-backup-check (global)"],
  "applied_at": null
}
```

- `content` 在 propose 時物化（rollback 也拷入目標版本內容）；`delete` 無 content（diff 為全文刪除）。
- `move`：內容不變，記錄 `target_scope`，不产生版本號。
- 同一 skill 允许多個 pending proposal 並存；apply 一個後其餘自動轉 `invalidated`（apply 回應中列出）。
- **過期與清償（review 定案 B5）**：`expired` 為 **lazy 態**——`list_proposals` / `apply` / `propose` 時比對 `now > expires` 判定（無 daemon）；已過期提案在被讀到時視同 `expired`。終態（applied / discarded / invalidated / 已過期）提案的保留天數由 `MCP_SKILLS_PROPOSAL_KEEP_DAYS` knob 調控：默認 `0` = **不限**（全部留存供抽查），僅當操作員顯式設置正值時才按年齡 cutoff 移除並寫 `op=prune` audit；local 模式 `proposals/` 由此在正值模式下避免無限累積。C-0 citation rule (contracts/proposal-lifecycle-contracts.md §5, quoted verbatim): "the early return gates retention-based pruning only; the FR-009 expired-marking duty (§2/§6) applies regardless of retention knobs".

### 3.6 `audit.jsonl`（append-only）

```json
{"ts":"…","op":"apply","action":"update","proposal_id":"…","scope":"project","skill_id":"db-migration-check","new_version":4,"reason":"…","session":"s-123","invalidated":["prop-…"]}
```

`op` ∈ `apply` | `discard` | `prune`；`action` ∈ `create` | `update` | `rollback` | `delete` | `move` | `restore`（`op=apply` 時必填，`discard`/`prune` 為 null）（review 定案 B7）。`delete` 的 apply 記為 `op=apply, action=delete`，**不再另發 `archive` op**（原 `archive` op 移除）。

### 3.7 index（resource + 實體 `index.md`）

同一生成函數產出：每次成功寫入後原子覆寫各 scope 根目錄的實體 `index.md`；`skills://index` resource 返回實時生成結果（含兩個 scope）。示例：

```markdown
# Skills Index
> auto-generated · 2026-11-23T10:00+08:00
> 任務開始前查此表找匹配 skill；執行完 skill 後 record_skill_run 並按 policy 決定是否演進
> capacity: global 2/50 · project 1/50

## global (2/50)
| skill | description | ver | tags | runs ok/total | updated | read |
|---|---|---|---|---|---|---|
| code-review-flow | PR review 檢查清單與評語規範 | 5 | review, workflow | 18/19 | 2026-11-18 | skills://skill/global/code-review-flow |

## project (1/50)
| skill | description | ver | tags | runs ok/total | updated | read |
|---|---|---|---|---|---|---|
| db-migration-check | DB schema 遷移前檢查清單 | 3 | database, migration | 11/12 | 2026-11-23 | skills://skill/project/db-migration-check |

## cap pressure（僅當任一 enabled scope ≥90% cap 時出現，§3.10）
- global 45/50 (≥90%) — eviction candidates（僅證據，淘汰一律兩段式審批）:
  - `legacy-check` — never_run · runs 0/0 · created 2026-05-01
  - `old-deploy-flow` — stale · runs 2/5 · last_run 2026-06-01

## pending proposals (1)
- prop-20261123-101203-ab12cd: update db-migration-check (project) — 補充回滾步驟 · expires 2026-11-24T10:00
```

- `> capacity:` 行與標題的 `(n/cap)` 僅在 cap > 0 時出現（`MCP_SKILLS_MAX_SKILLS_PER_SCOPE`，§3.10）；cap = 0（不限）時維持舊格式。
- `## cap pressure` 節列出撞頂證據（`eviction_candidates`），讓 agent 在任務開始讀 index 時即可主動合併 / 淘汰，不必等 `CAP_REACHED`。

### 3.8 存儲後端抽象（決策 2：集中存儲）

`StoreBackend` 介面統一抽象存儲；同一領域模型（skill / version / run / proposal / audit 以 `(scope, skill_id)` 為鍵），兩個實現：

| 後端 | 選取 | 適用 | 特點 |
|---|---|---|---|
| `local`（LocalFS） | `MCP_SKILLS_STORE=local`（默認） | stdio 本地模式 | §3.1–3.7 目錄布局；純文本、git-friendly |
| `sqlite`（SQLite） | `MCP_SKILLS_STORE=sqlite` | HTTP 中心模式 | 單文件 + WAL；global 與 project 集中於同一 store，跨機共享 |

SQLite schema（內容仍以純 TEXT 存儲，可整體導出為 markdown）：

```sql
skills    (scope, skill_id, content, version, created, updated, PRIMARY KEY(scope, skill_id))
versions  (scope, skill_id, version, ts, action, reason, source, session,
           prev_sha256, content_sha256, content, PRIMARY KEY(scope, skill_id, version))
runs      (scope, skill_id, ts, outcome, notes, session)
proposals (id, status, created, expires, action, scope, skill_id, reason, session,
           base_sha256, content_sha256, content, diff, warnings_json, applied_at,
           PRIMARY KEY(id))
audit     (ts, op, action, proposal_id, scope, skill_id, new_version, reason, session, invalidated_json)
```

- 中心模式下 project scope 以 **slug** 標識（client 側 `MCP_SKILLS_PROJECT_SLUG`），不再是宿主機路徑——同一專案多台機器共享同一份 project skills。
- **中心模式 = 一個容器實例服務「一個 project」的多台機器**（review 定案 A1）。`scope ∈ {global, project}`，`global` 為「該 instance 內的跨機共享」（非跨所有 project 的 global）；不同 project = 不同容器 / 不同 db。故 `(scope, skill_id)` 主鍵不需加 project 維度、schema 維持原樣。
- local 模式行為與 v1 設計（§3.1–3.7）完全一致；實體 `index.md` 僅 local 模式物化（sqlite 模式 index 只是生成的 resource）。
- 選 SQLite 的理由：零外部依賴、單文件易備份 / 掛載、容器場景最簡；若已有想直接接的集中 DB（如 Postgres），`StoreBackend` 介面不變、加一個實現即可（§11 未決 1）。

### 3.9 Canonical frontmatter 與 hash 基準（review 定案 A2）

兩段式 hash（`base_sha256` / `content_sha256`）與 diff 都建立在「canonical 單位」上，規則如下：

- **agent 擁有欄位**（取自 agent 送來的 markdown）：`name`、`description`、`tags`，以及正文。
- **server 擁有欄位**（server 在每次寫入時覆寫、忽略 agent 值）：`scope`（= 參數）、`version`（新版本號）、`created`（建檔時設定、之後不可變）、`updated`（本次 apply 時刻）。
- `name` 仍須 == slug（校驗）。
- **hash 一律算 canonical 存檔 bytes**（= server 填好 frontmatter 後的完整 markdown）：`content_sha256` = 提案目標內容的 canonical hash；`base_sha256` = 提案時當前存檔的 canonical hash。
- `versions/v<N>.md` 存該版的 **canonical bytes**。
- **rollback** = 取目標版「正文」，mint 成新版本號、frontmatter 由 server 重寫（避免 v7 檔案內寫 `version:3`）。
- **diff 基準** = canonical current vs canonical proposed；frontmatter 的 `version`/`updated` 行會出現，屬預期。

### 3.10 數量上限與淘汰（2026-11-26 定案）

目標：控制 index 初始載入的 context 成本，維持庫的質量。分工不變——**server 管硬約束與證據、agent 管判斷、用戶管同意**。

**上限（硬約束）**

- `MCP_SKILLS_MAX_SKILLS_PER_SCOPE`（默認 **50**，`0` = 不限），**每 scope 獨立計數**：global active ≤ cap、project active ≤ cap。
- 計數對象 = 該 scope 的 **active** skill（歸檔已軟刪，不佔額度）。
- 強制點（雙層：`propose_skill_change` 時 active 數 ≥ cap 即拒絕；`apply_skill_change` 寫入前複查——authoritative）與撞頂行為：

| action | 計數 scope | 強制點 | 撞頂行為 |
|---|---|---|---|
| `create` / `restore` | 目標 `scope` 的 active 數（restore = 還原目的地） | propose 拒絕 + apply 前複查（authoritative） | **`CAP_REACHED`**，不產生提案（propose 側）；apply 側複查同碼 raise 擋下（零寫入、提案維持 pending——詳見「pending 提案」列） |
| `move` | 目標 `target_scope`（源 scope 自動釋放一額） | 同上 | 同上 |
| pending 提案 | **不計入** cap（propose 只查 active 數、**不**計 pending 數——49/50 時可同時存在多個 pending create 提案） | apply 串行決定 | 被擋提案**維持 pending**（內容未變、非 stale），該 scope 淘汰一個 skill 後舊提案可直接 apply，不需重新 propose |

- 已超額的既有庫不批量淘汰；上限只擋新增，由 agent + 用戶漸進修剪。

**質量信號（server 端確定性計算，只出證據）**

對每個 active skill 分類，優先級 `never_run > stale > failing`（同時命中取優先級高者）：

| signal | 條件 | 語義 |
|---|---|---|
| `never_run` | `runs.total == 0` | 建了從未使用，價值未證實 |
| `stale` | `last_run` 早於 `MCP_SKILLS_STALE_DAYS`（默認 **90** 天） | 久未使用 |
| `failing` | `total ≥ 3` 且 `success/total < 0.5` | 持續失敗 → agent 應優先考慮 **update 修好**而非淘汰 |

**`eviction_candidates`** = never_run 組（`created` 升序）→ stale 組（`last_run` 升序）→ failing 組（成功率升序），取前 **10**；entry = `{name, uri, signal, runs{total,success,failure,partial}, last_run, created, updated}`。

**曝露面**

1. `CAP_REACHED` 錯誤體（§4.3 B6 格式）：`{ok:false, error:"CAP_REACHED", message, scope, count, cap, eviction_candidates, next}`——`next` 為處理指引文案。
2. index（§3.7）：標題 `## global (n/cap)`；任一 enabled scope ≥ **90% cap**（比率固定 0.9，不開放配置）時出現 `## cap pressure` 節。
3. 其餘 tool 回傳不變（不擴 surface）。

**淘汰流程（agent 判斷、用戶同意；server 絕不自動歸檔）**

```mermaid
flowchart TD
    TRIG["CAP_REACHED（或 index 顯示 ≥90% 壓力）"] --> Q1{"create 的 merge_candidates 有 duplicate/subcase?"}
    Q1 -->|是| MERGE["① 優先合併：改 update 既有 skill 或向用戶提合併建議（不佔新額度）"]
    Q1 -->|否| PICK["② 確需新建：從候選選一個（never_run / stale 優先；清單是證據非判決，也可選清單外 skill，或反饋「候選都該留」由用戶決定）"]
    PICK --> P1["propose_skill_change(action=delete)"]
    P1 --> P2["向用戶完整展示 diff（全文刪除）+ 淘汰理由"]
    P2 --> P3["apply_skill_change（歸檔軟刪，可 restore；同一兩段式 + client approval）"]
    P3 --> P4["重新 propose create"]
```

**歸檔保留（歸檔側的數量治理）**

- `MCP_SKILLS_ARCHIVE_KEEP_DAYS`（默認 **180**，`0` = 不限）：歸檔快照（local `archive/<key>/`、sqlite `archived` 表）超過保留期由 GC 自動清除（每筆自成一筆事務、寫一筆 `op=prune` 審計）；復用 `_gc_best_effort`（主寫入事務外執行、best-effort、不使主操作失敗）。restore 僅在保留期內可用（超期 → `ARCHIVE_NOT_FOUND`）。

### 3.11 附件腳本（內嵌 A′ 慣例，2026-11-26 定案）

**動機**：agent 依 skill 執行時常需生成數據處理腳本（典型用例：調用 CMDB MCP 的數據整合，一次需多腳本多段處理）。這類腳本具可复用性，應能沉澱回庫、下次 skill 載入時一并取得，而非每次重新生成。

**方案 = A′（整包內嵌，非獨立 asset）**：`skill.md` 正文可含一個**選用的** `## 附件腳本` 節，每個 stage 一個 `### stage-N` 子節 + fenced code block。仍是**單一 `content` 字串**——腳本與 SOP 同存於一個 skill、同一個版本；**一條 pipeline = 一個 skill**。

**核心不變量（多段 pipeline 的命門）**

> **版本化單位 = 整包（SOP + 全部 stage 腳本），絕非單腳本。** 段間有 I/O 合約（stage N 輸出 = stage N+1 輸入），單腳本獨立版本化會靜默漂移、斷鏈。

A′ 由此免費取得：一次 read 載入整條 pipeline、一個 diff 一併 review 全 pipeline（unified diff 只顯示改動 hunk，未動腳本不進 diff）、零 schema / 零 store 變更、純文本 git-friendly。

**四條慣例（agent 遵循；server 不強制、不執行）**

1. **參數化**：邊段（取數 / 落地）的 run-specific 輸入（日期 / tenant / 查詢條件 / 輸出去向）走 **argv**；中段是**純函數**——只認 `$WORKDIR` 下的檔名、零硬編碼。SOP「步驟」節寫「本次填哪些參數」。這是「防污染」規則的延伸（§7：不寫主機名 / 臨時路徑 / 一次性憑證）。
2. **段間資料合約寫在 SOP、不寫腳本**：固定 `$WORKDIR` 慣例（`mktemp -d`）；SOP 明寫每段「讀什麼檔、寫什麼檔」；腳本只認 `$WORKDIR` 相對檔名、不認絕對路徑（順帶規避段間絕對路徑漂移）。
3. **大小閘門 = A′→B 遷移觸發**：body（去 frontmatter）> `BODY_WARN_BYTES`（預設 32KB）warning、> `BODY_REJECT_BYTES`（預設 50KB）直接拒絕——閾值可經 `MCP_SKILLS_BODY_WARN_BYTES` / `MCP_SKILLS_BODY_REJECT_BYTES` 配置（lo=1024；warn > reject 時拒絕載入 config）。**撞 50KB 線即「該做 B」的信號**；A′ 是有上限的簡易方案、非永久方案。
4. **邊界**：整條 pipeline = 一個 skill。若某中段是**跨 pipeline 通用的 transform**，日後可能該拆成獨立 skill（merge / 邊界判斷、`merge_candidates` 思維），不屬 A′ 範圍。

**執行與安全邊界（與現行分工一致）**

- MCP resource **不會自動執行**——agent `resources/read` 取得腳本內容 → 自己寫檔 → 自己執行；**server 絕不執行腳本**（server 管存儲 / 曝露、agent 管執行）。
- 腳本是**會被執行**的程式碼（攻擊面大於純文字 SOP），故與 skill 內容走**同一套**兩段式 `propose` / `apply` + client tool approval + 密鑰掃描（§7）；用戶 apply 時已 review 整包 diff = 信任錨點。

**落地範圍（2026-11-26 已落地，離線容器內測試綠）**

- 零 schema / 零 store / 零雙後端測試變更。
- 已落地（兩處小改 + 文檔同步）：`templates/skill.md` 加選用（註解式）`## 附件腳本` 骨架；`instructions`（§4.1 / `server.py` `INSTRUCTIONS`）補一句附件腳本慣例（腳本隨 SOP 同版本、同一兩段式 + 密鑰掃描、run-specific 輸入必 argv 參數化）；`tests/integration/test_server_read.py` 加兩處子串斷言鎖入。
- **方案 B（未來、M8 級，本期不採用）**：獨立 asset resource（`skills://skill/<scope>/<name>/asset/<file>`）+ **原子 bundle 版本化**（skill 的某 version = 該刻全部 asset 的快照、rollback 還原整包）。觸發條件：整包 > 50KB、或需**分階段 lazy load**（到 stage N 才 read 該腳本、省 context）。成本：domain model（SkillRow 帶 assets）+ 雙後端 storage primitive + write path（對整包做 diff / hash）+ 通知 + 雙後端參數化測試。

---

## 4. MCP 介面

server name：`skills`。

### 4.1 Server instructions（draft 需求 5 的核心）

initialize 返回的 `instructions` 文案初稿（實現時可潤色，決策規則不得弱化）：

> 本服務是 agent 的可復用技能（SOP）庫，分兩個 scope：`global`（跨專案通用）與 `project`（僅當前專案）。
>
> **讀取（任務開始時）**
> 1. 先讀 `skills://index`（輕量清單：名稱 / 一句話描述 / 標籤 / 執行統計）。不要一次讀取所有 skill 全文。
> 2. 任務與某 skill 的 description 或 tags 匹配時，讀 `skills://skill/<scope>/<name>` 取得全文，按其步驟執行；需要時再讀 `.../history`、`.../version/<n>`。
>
> **覆盤（每次依 skill 完成任務後，必做）**
> 1. 調用 `record_skill_run` 記錄：outcome = `success` | `failure` | `partial`；notes 寫出與 skill 步驟的偏離。
> 2. 然後三選一：
>    - **none**：skill 按原樣有效，或偏離屬環境偶發（一次性故障、臨時條件、機器特有）。**單次偶發失敗不構成更新理由。**
>    - **update**：skill 缺步驟 / 步驟錯誤 / 有未覆蓋的固定例外，且偏離具重複性（回看該 skill 的 runs 統計：≥2 次同方向偏離，或高置信的永久性規則）。先確認沒有更合適的既有 skill（`search_skills`）。
>    - **create**：出現可復用的新流程。propose 會回傳 `merge_candidates`（相似既有 skill 的證據）：存在 `duplicate` / `subcase` 候選時，**優先 update 既有 skill 或向用戶提出合併建議，而非直接新建**；確認無重疊才 create。
> 3. 防污染：不把環境特有信息（主機名、臨時路徑、一次性憑證）寫入 skill；更新用最小 diff；改完 description 仍能準確描述該 skill。
>
> **附件腳本（數據處理類 skill）**：skill 依賴數據處理腳本時，腳本與 SOP 同版本、內嵌於正文 `## 附件腳本` 節（每 stage 一個子節）；run-specific 輸入（日期 / tenant / 查詢條件 / 輸出去向）走 argv、中段腳本只認 `$WORKDIR` 檔名零硬編碼；腳本同 SOP 走兩段式 propose/apply + 密鑰掃描、server 不代執行。
>
> **寫入（強制流程）**
> - 任何 create / update / rollback / delete / move 一律：`propose_skill_change` → **把回傳的 diff 完整展示給用戶** → 得到用戶明確同意 → `apply_skill_change`。
> - 未經用戶同意不得 apply；不得繞過 propose 直接修改 skills 目錄下任何文件。
> - 提案有 TTL（默認 24h）；skill 在提案後被修改時舊提案自動失效，需重新 propose。
>
> **容量與淘汰（硬上限）**
> - 每 scope 最多保留 50 個 active skill（`MCP_SKILLS_MAX_SKILLS_PER_SCOPE` 可配，0=不限）；超出後 create / restore / move 到該 scope 被拒（`CAP_REACHED`）。
> - `CAP_REACHED` 回傳與 index（任一 scope ≥ 90% cap 時）含 `eviction_candidates`（`never_run` → `stale` → `failing` 優先）——**是證據、不是判決**。
> - 撞頂時：① 優先合併——update 既有 skill 或合併（用 merge_candidates 證據，不佔新額度）；② 確需新建：選一個候選 → `propose_skill_change(action=delete)` → 向用戶完整展示 diff + 淘汰理由 → 同意後 `apply_skill_change` → 重新 propose create。
> - server 絕不自動歸檔；淘汰 = 歸檔（可 restore），與其他寫入同樣走兩段式 + 用戶同意。
> - index 顯示 cap pressure（≥90%）時，主動向用戶提出合併 / 淘汰建議。
>
> **scope 選擇**：僅當前專案適用 → `project`；跨專案通用 → `global`（晉升 global 需用戶同意）。

每個寫入 tool 的 description 也各帶一句關鍵約束（例如 apply：「僅在用戶已看到 diff 並明確同意後調用」），避免 agent 只看 tool 列表時漏掉規則。

### 4.2 Resources（全部唯讀，text/markdown）

| URI | 內容 |
|---|---|
| `skills://index` | 兩 scope 合併 index（§3.7） |
| `skills://skill/<scope>/<name>` | 當前 skill 全文 |
| `skills://skill/<scope>/<name>/history` | 版本列表表（version / 時間 / reason / source / action） |
| `skills://skill/<scope>/<name>/version/<n>` | 指定版本全文 |
| `skills://proposal/<id>` | 提案詳情（action / reason / diff / warnings / 過期時間） |
| `skills://template` | 新建 skill 骨架（frontmatter + 固定章節） |

- `resources/list` 只返回 URI 目錄（含 title/description 元數據），不含全文——與 instructions 配合，滿足 draft-3「第一次接入只返回 index 目錄」。
- 同名 skill 可同時存在於兩個 scope；URI 路徑帶 scope，無歧義、無 shadowing 規則。

### 4.3 Tools

通用約定：所有寫入 tool 帶可選 `session`（agent 會話標識，寫入審計）。**回傳格式（review 定案 B6）**：每個 tool 一律回傳單一 `TextContent`，內容為 JSON 物件（成功 `{ok: true, ...}`、失敗 `{ok: false, error: <CODE>, message}`）；失敗時**同時**將 MCP tool result 的 `isError` 設為 `true`。e2e 以解析後 JSON 斷言錯誤碼。

| 錯誤碼 | 含義 |
|---|---|
| `SCOPE_DISABLED` | project scope 未配置（缺 `MCP_SKILLS_PROJECT`） |
| `SKILL_NOT_FOUND` / `PROPOSAL_NOT_FOUND` | 目標不存在 |
| `INVALID_SLUG` / `VALIDATION_ERROR` | 命名 / 格式校驗失敗 |
| `NO_CHANGE` | 新內容與當前完全一致，未建提案 |
| `PROPOSAL_EXPIRED` / `PROPOSAL_NOT_PENDING` | 提案已過期或已終態 |
| `PROPOSAL_STALE` | 提案後 skill 被改（hash 不符），或 **create/move 目標 slug 已存在**（review B2/B4），需重新 propose |
| `VERSION_NOT_FOUND` | rollback 目標版本已超出保留數（被 prune），無法回滾（review B3） |
| `CAP_REACHED` | 目標 scope 的 active skill 數已達上限（`MCP_SKILLS_MAX_SKILLS_PER_SCOPE`）；錯誤體另含 `scope` / `count` / `cap` / `eviction_candidates` / `next`（§3.10） |

**`search_skills(query?, scope?, tags?)`**
- 返回輕量列表：`[{scope, name, description, version, tags, runs:{total, success, last_run}, updated, uri}]`
- 用途：create / update 前去重；skill 多時對 index 做精確過濾（省 context）。
- **query 語義（review 定案 C3）**：對 `name` + `description` + `tags` 做大小寫不敏感 substring 匹配；`tags` 參數為精確多值過濾（須全部命中）；`scope` 限定單一 scope。三者皆缺省時返回該範圍全數。

**`propose_skill_change(action, scope, skill_id, content?, reason, target_version?, target_scope?, session?)`**
- `action`：`create | update | rollback | delete | move | restore`
- 參數要求：
  - `create`：`content`（完整 markdown）必填；`skill_id` 即新 slug
  - `update`：`content`（新全文）必填
  - `rollback`：`target_version`（int）必填，內容自動取自歷史（超出保留數 → `VERSION_NOT_FOUND`，review B3）
  - `delete`：無 content（歸檔軟刪）
  - `move`：`target_scope` 必填；不產生內容新版本。apply 時改寫 frontmatter `scope`、URI 隨之改變（`skills://skill/<old>/<name>` → `skills://skill/<new>/<name>`，舊 URI 轉 `SKILL_NOT_FOUND`）；目標 scope 已有同名 slug → `PROPOSAL_STALE`（review B4）
  - `restore`：從 `archive/` 還原一個歸檔 skill 到原 scope；內容取歸檔時的全文，mint 成新版本（frontmatter 重寫、`version` 續增）；該 slug 目前存在 → `PROPOSAL_STALE`。`skill_id` = 歸檔 slug（review B1）
  - `reason` 對所有 action 必填（寫入 history / audit；空 reason 直接拒絕）
- 行為：校驗（§7）→ **容量檢查**（create / restore / move 目標 scope 撞頂 → `CAP_REACHED`，§3.10）→ 去重檢查（create 時相似名稱 warning）→ 生成 diff + hash → 寫 proposal 文件。**不修改任何 skill 文件。**
- 返回：`{ok, proposal_id, uri, diff, warnings, merge_candidates, expires_at, next: "向用戶完整展示 diff 與合併候選；用戶同意後調用 apply_skill_change"}`
- `merge_candidates`：`[{scope, name, relation: duplicate|subcase|related, evidence, suggestion}]`——create 時必填（可能為空陣列）；update 時提示可能同時受影響的 related skill（§4.4）

**`apply_skill_change(proposal_id, session?)`**
- 前置檢查：status = pending、未過期；update / rollback / delete 須 當前內容 hash == `base_sha256`；**create / move / restore 須 目標 slug 不存在**（存在 → `PROPOSAL_STALE`，需重新 propose）（review B2）；**create / move / restore 須 目標 scope 未撞頂**（active 數 ≥ cap → `CAP_REACHED`；提案維持 pending，淘汰後可直接再 apply，§3.10）。
- 成功：寫 `skill.md` + `history.jsonl` + `versions/` + prune + 重新生成 index + audit；同 skill 其餘 pending 提案 → `invalidated`；發送 `notifications/resources/updated`（skill / index / proposal URI）。
- 返回：`{ok, scope, skill_id, version, invalidated: [...]}`
- description（給 agent 看）：「僅在用戶已看到 diff 並明確同意後調用；PROPOSAL_STALE 時向用戶說明並重新 propose。」

**`discard_proposal(proposal_id, reason?, session?)`**
- 用戶拒絕、或 agent 決定不採用；status → `discarded`，寫審計。

**`list_proposals(scope?)`**
- 返回 `[{id, action, scope, skill_id, created, expires, status, reason}]`；diff 全文不在此返回（需要時讀 `skills://proposal/<id>`）。

**`record_skill_run(scope, skill_id, outcome, notes?, session?)`**
- `outcome`：`success | failure | partial`；`notes` = 偏離觀察（agent 判斷 update / none 的主要輸入）。
- append `runs.jsonl`（ring，默認 200 條）。
- 返回：`{ok, stats: {total, success, failure, partial, last_run}, recent: [最近 3 條]}`——agent 用 `recent` / `stats` 判斷偏離是否重複。

### 4.4 去重與合併建議（LLM 輔助，決策 3）

- **分工**：server 不做 LLM API 調用（免密鑰管理與額外成本）；這個閉環裡的「LLM」就是接入的 agent 本身。server 負責產出**結構化相似度證據**（`merge_candidates`），agent 負責判斷、向用戶解釋，用戶做決定。
- 證據計算（server 端，純文本算法）：標籤重疊、`##` 級章節標題重疊、名稱 token 相似（前綴 / 编辑距離）、description 關鍵詞重疊 → 加權得分，映射為 `relation`：
  - `duplicate`（高重疊）：建議不新建，改 update 既有 skill
  - `subcase`（單向包含，新內容像既有 skill 的細分支）：建議 update 既有 skill（歸入「常見陷阱 / 例外處理」或既有章節）
  - `related`（部分重疊）：提示用戶注意兩者邊界，可在各自 description 中互相區分
- agent 行為（instructions + propose description 約束）：create 提案必須向用戶一併展示 `merge_candidates`；存在 `duplicate` / `subcase` 時給出「合併到 X」的具體建議（哪段內容歸到哪），用戶三選：新建 / 合併 / 放棄。
- **閾值定案（review 定案 C2）**：`relation` 的映射閾值以固定 fixture 釘死（M3 前先定 2–3 組期望）；`subcase`（單向包含）純文本判斷為啟發式、**品質非硬保證**，僅供 agent 判斷參考。
- 後續可選（本期不做）：若確需 server 內嵌 LLM 評分，留 `MCP_SKILLS_LLM_ENDPOINT` 擴展點。

### 4.5 Transport 與接入（決策 4）

同一 codebase、同一領域邏輯，三種接入方式（**stdio 與 http 為兩個獨立子命令 / 進程**；http 進程內同時提供 `/sse` 與 `/mcp`，review 定案 D4）：

| 方式 | 入口 | 場景 |
|---|---|---|
| stdio | `python -m mcp_skills stdio` | 本地 agent，client 直接拉起進程 |
| SSE（legacy） | `/sse`（endpoint + messages 路徑由 SDK settings 決定） | 舊版 HTTP client |
| Streamable HTTP | `/mcp` | **推薦**；多 agent 並發接入中心服務 |

- HTTP 模式 = 中心部署：一個容器實例服務多台機器 / 多 agent，存儲後端用 `sqlite`（§3.8）。
- 可選認證：`MCP_SKILLS_HTTP_TOKEN` 設置後，`/sse` 與 `/mcp`（含 `/messages/`）要求 `Authorization: Bearer <token>`；**`GET /health` 免認證**（供容器 HEALTHCHECK）；stdio 不受影響（review 定案 D5）。
- 實現（M5 定案，見 §11 E1）：SDK 的 `sse_app()` / `streamable_http_app()` 是兩個獨立 Starlette app，Starlette 不支援同路徑雙掛（先匹配者勝、內層 404 終止），故用單一**路徑分發 ASGI app**（`web.py`，不用 FastAPI）：`/health`（JSON，免認證）→ `/sse` + `/messages/` → SDK SSE app → `/mcp` → SDK Streamable HTTP app → 其餘 404。uvicorn 服務，端口 `MCP_SKILLS_HTTP_PORT`（默認 9527，可配置），默認僅綁 **loopback**（`127.0.0.1` + `::1`，dual-stack where available），對外暴露須顯式設置 `MCP_SKILLS_HTTP_HOST`（§4.6 升級須知與治理限制）。
- 子 app lifespan：`StreamableHTTPSessionManager` 在自己的 Starlette lifespan 內啟動 task group，分發層必須**把 ASGI server 的 lifespan 顯式轉發給兩個子 app**，uvicorn 以 `lifespan="on"` 運行（`auto` 模式會靜默吞掉握手異常，誤判為「不支援 lifespan」）。
- transport security：SDK 對 `host=127.0.0.1` 默認自動啟用 DNS rebinding protection（僅放行 localhost Host），中心部署由非 localhost 客戶端接入、認證由 Bearer token 負責，故顯式傳 `TransportSecuritySettings(enable_dns_rebinding_protection=False)`。

### 4.6 HTTP 綁定默認、升級須知與治理限制（003 hardening：FR-019 / FR-020）

- **Loopback-only 默認綁定（FR-019 / A7）**：`run_http` 未顯式指定 host 時僅綁回環地址——`127.0.0.1` **與** `::1`（dual-stack where available；平台無可用 IPv6 loopback 時跳過該 listener、寫明提示後僅以 v4 繼續，絕不靜默）。非回環客戶端預設不可達。認證語義凍結：bearer-token 行為、fail-closed gate、免認證 `GET /health`（容器 HEALTHCHECK 依賴）全部不變。
- **`MCP_SKILLS_HTTP_HOST`＝本批次唯一 bind override**：未設置 ⇒ loopback 默認；設置為單一有效 IPv4/IPv6 位址（任一家族皆可）⇒ **僅**綁定該地址——操作員的明確決策，意即下方治理限制 (a)(b) 全部適用；無效值或無法綁定的值 ⇒ 啟動失敗並報錯（no silent fallback，不留任何 listener）。
- **升級須知（FR-019 upgrade note）**：先前曾對外暴露的部署——含以端口映射運行的容器中心模式（`podman run -p 9527:9527 …`）與 `make run`——本變更後必須**顯式設置 `MCP_SKILLS_HTTP_HOST`**（例如 `=0.0.0.0`），否則容器內 server 僅綁 loopback、映射端口無服務可達。容器內 HEALTHCHECK poll `http://127.0.0.1:9527/health`，loopback-only 默認**不影響**它（Dockerfile 無需改動）。
- **治理限制（FR-020——本批次以文書誠實揭露、不做 server 端強制；per-proposal apply tokens 不在本批次範圍）**：
  - **(a) apply 前的用戶同意屬 client-side convention**：client tool approval 的強制性完全在 client 端配置（§5.1）；HTTP 中心模式下所有呼叫端共用同一 token，server 端無法驗證任何呼叫在 apply 前是否真的經過用戶確認——審計鏈（含 reason / session 欄位）是用戶可隨時抽查的軌跡，不是同意證明。
  - **(b) 共用 bearer token 無法提供逐用戶歸因**（no per-client attribution）：server 無法區分是哪個呼叫端發起請求，request 也無法被歸屬到特定 client；因此審計記錄（`audit.jsonl`）的 `session` / `reason` 欄位均由呼叫端自行填寫（caller-self-reported）——屬聲明、非 server 驗證過的身分，審查時應以「附帶 caveats 的證據」讀之。

---

## 5. 審批流程（draft 需求 6）

```
agent                      user                   skills MCP
 │  執行完: record_skill_run ─────────────────────────────▶
 │  按 §4.1 policy 判斷 update / create
 │  propose_skill_change ─────────────────────────────────▶  校驗 + diff + hash
 │  ◀────────────────── {proposal_id, diff, warnings} ─────
 │  向用戶完整展示 diff + warnings
 │  user: 同意 / 拒絕 / 提修改
 │  [同意] apply_skill_change ────────────────────────────▶ hash 復查 → 寫入
 │  ◀────────────────────── {version: N} ─────────────────
 │  [拒絕] discard_proposal ──────────────────────────────▶
 │  [修改] user 給意見 → agent 修改內容 → 新 propose（舊提案 discard）
```

提案狀態機：

```
pending ──apply──▶ applied
pending ──discard──▶ discarded
pending ──TTL 過期──▶ expired
pending ──同 skill 被 apply / hash 不符──▶ invalidated
```

規則要點：

- 同一 skill 同時只允許一個提案被 apply；apply 成功時同 skill 其餘 pending → `invalidated`，並在返回中列出（agent 需知會用戶）。
- 「展示 diff 給用戶」是**流程約束**：靠 instructions + apply 的 description + 審計鏈（proposal reason / diff 全量入審計；保留天數由 retention knobs 調控——默認不限，正值屬操作員明確決策），用戶可隨時抽查；MCP 協議層不強制。硬攔截由 client tool approval 提供（§5.1）。
- 用戶提出修改時，agent 修改內容後**重新 propose**（舊提案 discard），避免「同意 A、應用 B」的漂移。

### 5.1 同意強制：client tool approval（決策 1）

- `apply_skill_change` 在 **client 端配置為必須用戶批准**：即使 agent 被誤導跳過「展示 diff」，client 的批准對話框仍會攔下 apply、由用戶最終確認。這是防禦縱深的第一層（兩段式 + instructions 是第二層，審計是兜底）。
- 各 client 語法不同，推薦配置示例：
  - Qwen Code：將 `mcp__skills__apply_skill_change` 設為需批准（skills 的其餘 tool 可常規放行）。
  - Claude Code：`permissions` 中對 `mcp__skills__apply_skill_change` 設 default ask。
- MCP 協議沒有「敏感 tool」標記，強制性完全在 client 配置；README 必須醒目列出此要求。
- **治理限制（FR-020 (a)）**：上述同意強制完全依賴 client 配置——用戶同意屬 client-side convention，server 端無法驗證 apply 前是否真的經過用戶確認；HTTP 中心模式所有呼叫端共用同一 token 時尤其如此。完整敘述與關聯條款見 §4.6。

---

## 6. 版本與歷史（draft 需求 7）

- v1 = 創建；每次 apply（update / rollback）成功產生新版本號（單調遞增）。
- **rollback = 以舊內容新建一個版本**：append-only，歷史不丟，rollback 動作本身也被版本化（history 中 action=rollback）。
- `move` / `delete`（歸檔）不產生內容版本，只寫審計。
- 保留策略：`history.jsonl` 與 `versions/` 各保留最近 N 個（N = `MCP_SKILLS_HISTORY_LIMIT`，默認 **10**），超額 FIFO prune；prune 動作寫審計。
- 超過 N 個的更早版本：僅當用戶對 skills 目錄自行 git 管理時可恢復（F8l）——這是「只留 10 個」的逃生門。

---

## 7. 校驗與安全

- **slug**：`^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$`；一切路徑構造 `resolve()` 後校驗在 scope 根目錄內，阻止 path traversal。**無 rename action**（改名 = delete + create）；update 時仍強制 frontmatter `name` == slug（review 定案 D8）。
- **create 校驗**：frontmatter 必填（agent 提供）`name` / `description` / `tags`；`name` == slug；`scope` 須與目標 scope 參數一致（server 最終以參數為準填 canonical，§3.9）；**正文**（= 去掉 frontmatter 的 body，review 定案 D7）> 50KB 拒絕、> 32KB warning（context 成本；閾值可配置，§3.11 慣例 3）。
- **章節檢查**：缺「適用場景」/「步驟」→ warning（不阻斷）。
- **去重**：create 時檢索同名前綴 / 高相似名稱，進 warnings（agent 需向用戶說明）。
- **密鑰掃描**：正則命中（`sk-`、`AKIA`、`api[_-]?key\s*=`、`password\s*=`、PEM 頭等）→ warning；agent 必須隨 diff 一併展示；用戶確認後才可 apply。
- **並發**（review 定案 A3）：
  - local 後端兩把鎖——**per-skill `.lock`**（`fcntl.flock`）包該 skill 目錄的讀-校驗-寫；**scope 級鎖**（`<scope_root>/.lock`）包 `index.md` 重寫 + `audit.jsonl` 追加（跨 skill 的 scope 級寫入，per-skill 鎖擋不住）。寫入 = 臨時檔 + `os.replace` 原子。
  - sqlite 後端以 **每 request 一筆連線 + `busy_timeout` + WAL（多讀單寫）** 保證原子性；寫路徑由 DB 單寫者串行。
  - propose / apply 全程持鎖 / 持事務完成 讀-校驗-寫。
- **信任鏈**：skill 內容會進入 agent context；信任錨點是「用戶在 apply 時已審查 diff」。來源於第三方的內容（如網上教程）經此流程由用戶把關。
- **依賴驗證與刪除保護（003 hardening，fail-closed）**：propose 階段存在性校驗（未解析 id ⇒ `VALIDATION_ERROR` 列名拒絕、零存儲）；apply 階段在序列化邊界內重算（缺 id ⇒ `DEPENDENCY_UNRESOLVED`、零寫入）。刪除保護的dependent扫描 **fail-closed**：scope 內無法嚴格解析的Stored skill（frontmatter 破損或 `depends_on` 結構性損壞——注意 `split_markdown` 對破損 YAML 靜默降級為 `fm={}`，故探測不可只靠例外）視同「可能依賴」，普通與 force 路徑一律以 `DEPENDENCY_REQUIRED` 列名拒絕，絕不在被低估的集合上繼續。此為運維需知的 fail-closed 義務（非豁免）。舊版懸空依賴邊保留有效：preservation update 附帶非阻塞 warning 列名每個未解析 id；修復面向機器可讀表面 = `search_skills` 回應欄位 `unresolved_legacy_dependencies`——該表面只列**可提取的已声明 id**；解析失敗的 skill 由刪除側拒絕列名、永不在此出現（表面 ≠ 偵測邊界）。
- **審計**：apply / discard / archive / prune 全量記錄 `audit.jsonl`（含 proposal id、reason、session）。

---

## 8. 配置

| 環境變量 | 默認 | 說明 |
|---|---|---|
| `MCP_SKILLS_STORE` | `local`（鏡像內為 `sqlite`） | 存儲後端：`local` / `sqlite`（§3.8） |
| `MCP_SKILLS_HOME` | `~/.mcp-skills` | local 模式：global scope 根目錄 |
| `MCP_SKILLS_PROJECT` | 未設置（project scope 禁用） | local 模式：project 根目錄（宿主機路徑） |
| `MCP_SKILLS_DATA` | `~/.mcp-skills/skills.db`（鏡像內 `/data/skills.db`） | sqlite 後端：db 文件路徑 |
| `MCP_SKILLS_PROJECT_SLUG` | 未設置（sqlite 模式 project scope 禁用） | sqlite 模式：project 標識（slug，非路徑） |
| `MCP_SKILLS_HISTORY_LIMIT` | `10` | 每個 skill 保留版本數 |
| `MCP_SKILLS_PROPOSAL_TTL_HOURS` | `24` | 提案過期時間 |
| `MCP_SKILLS_PROPOSAL_KEEP_DAYS` | `0` | 終態提案保留天數（GC knob-controlled；`0` = 不限，正值才按年齡清除，§3.5 / review B5） |
| `MCP_SKILLS_AUDIT_KEEP_DAYS` | `0` | 審計記錄保留天數（GC knob-controlled；`0` = 不限，正值才按年齡清除） |
| `MCP_SKILLS_RUNS_LIMIT` | `200` | 每個 skill 保留執行記錄數 |
| `MCP_SKILLS_MAX_SKILLS_PER_SCOPE` | `50` | 每 scope active skill 上限（`0` = 不限，§3.10） |
| `MCP_SKILLS_STALE_DAYS` | `90` | stale 信號閾值（`last_run` 距今天數，§3.10） |
| `MCP_SKILLS_ARCHIVE_KEEP_DAYS` | `180` | 歸檔快照保留天數（GC，`0` = 不限，§3.10） |
| `MCP_SKILLS_HTTP_PORT` | `9527` | HTTP 模式監聽端口（可定義） |
| `MCP_SKILLS_HTTP_HOST` | 未設置（= loopback-only 默認） | HTTP 綁定地址：未設置 ⇒ 僅綁 `127.0.0.1` + `::1`；設置為單一有效位址（任一家族）⇒ 僅綁該地址（操作員明確決策，§4.6 治理限制全部適用）；無效值 ⇒ 啟動失敗報錯（no silent fallback）。先前曾對外暴露的部署（含容器端口映射 / `make run`）升級後須顯式設置此項——§4.6 升級須知 |
| `MCP_SKILLS_HTTP_TOKEN` | 未設置（不認證） | 設置後 `/sse` 與 `/mcp` 要求 Bearer token |
| `MCP_SKILLS_WORKFLOW_ROOT` | 未設置（= server 進程於配置加載時的工作目錄） | workflow 台賬（feature ledger）的包含邊界（containment root）：每條 ledger 路徑必須解析於其內（FR-009；逃逸 ⇒ `WORKFLOW_ROOT_ESCAPE`，零寫入）。配置加載時一次性 canonicalize（解析 symlinks）並 freeze 於 `Config.workflow_root`——進程運行中的 cwd 變化不移動邊界。與存儲後端無關：local / sqlite 行為一致 |

Retention knobs default to unlimited (`0`) and are knob-controlled. Positive-retention deviation declaration (contracts/error-and-config-contracts.md §4 item 2 / proposal-lifecycle-contracts.md §5 — ships with this knob documentation): setting a positive retention value knowingly deviates from Constitution Principle II's permanent-retention guarantee and constitutes an explicit operator decision; the constitution text itself is not amended, defaults align code to it, and positive values retain the established age-cutoff GC semantics unchanged. C-0 citation rule (contracts/proposal-lifecycle-contracts.md §5, quoted verbatim): "the early return gates retention-based pruning only; the FR-009 expired-marking duty (§2/§6) applies regardless of retention knobs".

客戶端配置示例：

```jsonc
// 本地 stdio（每專案一份 client 配置）
{
  "mcpServers": {
    "skills": {
      "command": "python",
      "args": ["-m", "mcp_skills", "stdio"],
      "env": { "MCP_SKILLS_PROJECT": "/path/to/your-project" }
    }
  }
}
```

```jsonc
// 中心 HTTP（多機共用；/sse 與 /mcp 均可接入，推薦 /mcp）
{
  "mcpServers": {
    "skills": {
      "url": "http://skills-host:9527/mcp",
      "headers": { "Authorization": "Bearer YOUR_HTTP_TOKEN" }
    }
  }
}
```

---

## 9. 實現規劃（Python）

- 依賴：`mcp`（官方 SDK，**pin 版本**）、`pyyaml`、`uvicorn`；測試：`pytest`、`httpx2`（e2e 真實 HTTP 連入；`httpx2` 為 `mcp` 2.x 自身依賴）；Python ≥ 3.10。M5 定案不使用 FastAPI（ASGI 分發層已足夠，見 §4.5）。
- **SDK 驗證（review 定案 C1，2026-11-23 完成）**：spike 確認 `mcp` **2.3.0** 下 `sse_app()` 與 `streamable_http_app()` 可於同一 ASGI app 共存、兩套 session 互不衝突（條件見 §4.5：lifespan 須轉發、DNS rebinding 須顯式關閉）。
- 包結構：

```
mcp-skills/
├── pyproject.toml
├── Dockerfile               # podman build
├── Makefile                 # make test = 容器內跑全部測試（§10.2）
├── README.md
├── docs/design.md
├── tests/
│   ├── unit/                # 存儲 / 校驗 / diff / 相似度（雙後端參數化）
│   ├── integration/         # propose/apply 閉環（雙後端參數化）
│   └── e2e/                 # 容器內起 HTTP server，SDK client 走 /mcp 與 /sse 全流程
└── src/mcp_skills/
    ├── __main__.py          # CLI 子命令：stdio | http
    ├── server.py            # FastMCP 裝配：instructions / resources / tools
    ├── web.py               # FastAPI：掛載 /sse 與 /mcp、Bearer 認證、/health
    ├── config.py            # 環境變量解析
    ├── store/
    │   ├── base.py          # StoreBackend 抽象 + 領域模型
    │   ├── local.py         # LocalFS 後端（§3.1–3.7 布局）
    │   ├── sqlite.py        # SQLite 後端（§3.8 schema，WAL）
    │   ├── skill.py         # frontmatter 解析 / 校驗
    │   ├── merge.py         # merge_candidates 相似度計算（§4.4）
    │   ├── index.py         # index 生成
    │   ├── diff.py          # unified diff
    │   └── lock.py          # flock + 原子寫（local 後端）
    └── templates/skill.md   # skill 骨架
```

- 里程碑：
  - **M1 存儲層**：`StoreBackend` 抽象 + LocalFS / SQLite 雙實現 + 單元測試（校驗、prune、TTL、hash 失效；同一用例集對兩後端參數化）
  - **M2 讀側**：resources + `search_skills`
  - **M3 寫閉環**：propose（含 merge_candidates）/ apply / discard + 通知 + 集成測試（含並發衝突）
  - **M4 執行閉環與收口**：`record_skill_run` / 統計 + instructions 定稿 + README（含 client tool approval 配置要求）
  - **M5 transport**：stdio + `/sse` + `/mcp` + Bearer token + e2e（兩種 HTTP 端點各跑一遍全流程）
  - **M6 容器化**：Dockerfile（podman）+ Makefile；**驗收門禁：`make test` 在容器內全綠**
  - **M7 數量上限與淘汰**（2026-11-26）：每 scope cap（默認 50）+ propose/apply 雙層硬擋 `CAP_REACHED` + `eviction_candidates` 證據（never_run/stale/failing）+ index 容量標記與 ≥90% 壓力預警 + 歸檔保留期 GC；淘汰永遠走人工兩段式（§3.10）
- 測試策略：同一套領域用例對兩個後端參數化；e2e 在容器內起真實 uvicorn 實例（真實端口），不 mock transport。

---

## 10. 容器化部署（新需求：所有測試必須在容器裡通過）

> 本主機容器工具統一用 **podman**（不用 docker）。

### 10.1 鏡像

正式 image 同一個 `Dockerfile` 兩條建置路徑——`ARG BASE_IMAGE` 參數化 + 全部相依自 `vendor/wheels` 離線安裝：

```dockerfile
ARG BASE_IMAGE=python:3.12-slim
FROM ${BASE_IMAGE}
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY tests ./tests
COPY vendor/wheels ./vendor/wheels
# package + test deps（測試門禁在 image 內跑）；全部自 vendor/wheels（含 setuptools/wheel 供 PEP 517 build isolation）
RUN python3 -m pip install --no-cache-dir --no-index --find-links=./vendor/wheels ".[test]" \
    && rm -rf ./vendor/wheels
RUN useradd -m app && mkdir -p /data && chown app /data
USER app
ENV MCP_SKILLS_STORE=sqlite \
    MCP_SKILLS_DATA=/data/skills.db \
    MCP_SKILLS_HOME=/data
VOLUME ["/data"]
EXPOSE 9527
# exec form（sh form 多行字串會被 BuildKit 拆成多條指令）；
# HEALTHCHECK 內建 3 次重試（間隔 2s）：容納啟動窗口 + 規避 podman HEALTHCHECK 邊界（本 host podman 6.2.0 實測 OCI format 仍丟棄 HEALTHCHECK）
# 首次 healthcheck exec 的偶發連線失敗（2026-11-23 M6 驗收觀測，重啟可複現、第二次必愈）
HEALTHCHECK CMD ["python3", "-c", "import time, urllib.request\nok = False\nfor _ in range(3):\n    try:\n        urllib.request.urlopen('http://127.0.0.1:9527/health', timeout=3); ok = True; break\n    except Exception:\n        time.sleep(2)\nraise SystemExit(0 if ok else 1)"]
CMD ["python3", "-m", "mcp_skills", "http"]
```

- **本環境可直連 registry（經 podman registry mirror）**：`podman build -t mcp-skills .`（base `python:3.12-slim`，由 podman mirror 拉取）為標準建置 / 測試路徑（`make test`）；**可複現離線建置**：`make build-offline` ≙ `podman build --format docker --build-arg BASE_IMAGE=python:3.11-slim -t mcp-skills .`（本地 base `python:3.11-slim` + vendor/wheels 離線安裝）。兩路徑產出功能等價 image。
- **`--format docker` 必要**：podman 默認 OCI format 會靜默丟棄 `HEALTHCHECK`（本 host podman 6.2.0 實測仍丟棄；2026-11-23 M6 驗收發現）。
- **本 host 網路可達**：PyPI 可達（`vendor/wheels` 自公有 PyPI 下載）；Docker Hub 经 **podman registry mirror** 可達（`mirror.ccs.tencentyun.com`，設於 `/etc/containers/registries.conf.d/docker-mirrors.conf`，由 `/etc/docker/daemon.json` 遷移而來）——`podman pull python:3.12-slim` 等均可成功；`docker` daemon 亦配置同批次 mirror。本地 podman store 已有 `python:3.11-slim` / `3.12-slim` / `3.14.10-slim`。
- 鏡像默認 HTTP 中心模式（`/sse` + `/mcp` + `/health`）；stdio 用法：`podman run --rm -i --entrypoint python3 mcp-skills -m mcp_skills stdio`。
- **綁定與可達性（003/FR-019）**：鏡像內 server 默認僅綁 loopback——`podman run -p 9527:9527 …` 要使映射端口到達服務，容器內須顯式 `-e MCP_SKILLS_HTTP_HOST=0.0.0.0`（升級須知見 §4.6）。**HEALTHCHECK 不受影響**：其 poll 的是容器內 `http://127.0.0.1:9527/health`，loopback-only 默認綁定正好覆蓋該地址——Dockerfile 因此無需改動。
- `/data` 掛持久卷：SQLite 中心存儲落盤；備份須 **`PRAGMA wal_checkpoint(TRUNCATE)` 後拷貝 `skills.db`**，或連 `-wal`/`-shm` 三檔一起拷（WAL 模式下單拷 `.db` 會漏未 checkpoint 資料，review 定案 C4）。
- 非 root 運行；不內置任何初始 skill（決策 5）。

### 10.2 測試門禁（硬要求）

**所有測試必須在容器內通過**，宿主機直接 `pytest` 不作數：

```
make test
# ≙ podman build --format docker -t mcp-skills . \
#     && podman run --rm --entrypoint python3 mcp-skills -m pytest -q tests
```

- 覆蓋：unit（雙後端參數化）+ integration（雙後端）+ e2e（容器內起真實 uvicorn，SDK client 分別走 `/mcp` 與 `/sse` 完成：讀 index → propose → apply → 版本 +1 → index 更新 全流程）。
- 交付 / CI 判定標準 = 這條命令全綠。

### 10.2.1 本環境建置備註（CachyOS；PyPI + Docker Hub 均經 mirror 可達）

本環境實測（2026-11-28）與一般網路可達環境相同，標準 `make test` 即可使用；以下為本 host 特定事實：

- **OS / 工具**：CachyOS（rolling Arch）；`podman 6.2.0`、`docker 29.10.0`（daemon 運行中）、`make` 均已安裝。本設計仍以 podman 為主。
- **Registry mirror（podman）**：`/etc/containers/registries.conf.d/docker-mirrors.conf` 配置 `mirror.ccs.tencentyun.com` 等 mirror（由 `/etc/docker/daemon.json` 遷移），故 `podman pull` / `podman build`（`FROM python:3.12-slim`）可直接成功；本地 store 已有 `python:3.11-slim` / `3.12-slim` / `3.14.10-slim`。
- **Python**：系統 `python3.11` / `python3.14`；`.venv` 為 **3.14.10**（PATH 優先）。皆 ≥ 3.10，**不存在**「host `python3` 是 3.6.8 取到過舊 wheel」問題。
- **vendor/wheels**：自**公有 PyPI** 下載（`pip download ...`）；interpreter 用 `.venv/bin/python`（3.14）或系統 `python3.11`/`python3.14` 皆可。
- **HEALTHCHECK**：podman 6.2.0 實測 `--format oci` 仍丟棄 `HEALTHCHECK`，建置仍須 `--format docker`。

### 10.3 運行示例

```
# 標準（本環境可直接用：registry 經 podman mirror 可達）
podman build -t mcp-skills .
# 可複現離線建置（本地 base + PyPI wheels）
make build-offline
podman run --replace -d --name skills-mcp --restart=always \
  -p 9527:9527 \
  -v skills-data:/data \
  -e MCP_SKILLS_HTTP_TOKEN=*** \
  -e MCP_SKILLS_HTTP_HOST=0.0.0.0 \
  mcp-skills
```

`-e MCP_SKILLS_HTTP_HOST=0.0.0.0` 是 FR-019 後讓 `-p` 映射端口可達服務的必要顯式設置（默認僅綁容器內 loopback，§4.6）——不加則容器健康檢查通過、但宿主/外部客戶端連不上。client 按 §8 的 HTTP 配置接入 `http://<host>:9527/mcp`。

---

## 11. 決策記錄（2026-11-23 審閱）

| # | 問題 | 決定 | 落地章節 |
|---|---|---|---|
| 1 | 同意的強制性 | 依賴 **client 端 tool approval** 對 `apply_skill_change` 硬攔截；兩段式 + 審計保留為縱深防禦 | §5.1 |
| 2 | 跨機器共享 | **集中存儲**（不用 git：client 可能無 git 工具）——SQLite 後端 + HTTP 中心模式 | §3.8 / §4.5 |
| 3 | 去重 / 合併 | 加 **LLM 輔助合併建議**：server 出結構化相似度證據（`merge_candidates`），agent（LLM）判斷並向用戶提合併建議；server 不內嵌 LLM API 調用 | §4.4 |
| 4 | transport | stdio、`/sse`（SSE）、`/mcp`（Streamable HTTP）同時提供 | §4.5 |
| 5 | 初始 skill 模板庫 | **不初始化 skill**，庫從空開始（`skills://template` 骨架保留供新建時抄寫） | — |
| 6 | instructions 語言 | **維持 zh-TW**，不做語言切換 | §4.1 |
| 新 | 部署 | **容器化（podman）；所有測試必須在容器內通過** | §10 |
| 新 2 | 監聽端口 | 可經 `MCP_SKILLS_HTTP_PORT` 定義，初始默認 **9527** | §8 / §10 |
| 新 3 | 正式 image | 本環境為**網路可達**：PyPI 可達 + Docker Hub 经 **podman/docker registry mirror**（`mirror.ccs.tencentyun.com`，設於 `/etc/containers/registries.conf.d/docker-mirrors.conf`）可達，標準 `podman build`（`ARG BASE_IMAGE=python:3.12-slim`）+ `make test` 即可；vendor/wheels 自公有 PyPI。`Dockerfile` 仍以 `ARG BASE_IMAGE` 參數化、相依自 `vendor/wheels` 離線安裝（`make build-offline`，本地 `python:3.11-slim`）供可複現建置；podman build 須 `--format docker`（6.2.0 實測 OCI format 仍丟棄 HEALTHCHECK） | §10.1 / §10.2.1 |

### 確認結果（2026-11-23）

此前 3 個未決項全部確認，**無剩餘未決項**：

1. 集中存儲引擎 = **SQLite**（確認）。
2. 中心模式 project 標識 = **slug**（`MCP_SKILLS_PROJECT_SLUG`，多機共享同一份 project skills）（確認）。
3. 監聽端口 = `MCP_SKILLS_HTTP_PORT` 可配置、初始 **9527**（用戶指定）；認證 = 可選 Bearer token；TLS 由反代處理。

設計定案，可自 M1 開始實現。

### Review 定案（2026-11-23，實現前 review 補完）

| # | 決定 | 落地章節 |
|---|---|---|
| A1 | 中心模式 = 一容器一 project；`global` 為 instance 內跨機共享；schema 維持 `(scope, skill_id)` | §3.8 |
| A2 | canonical frontmatter（server 管 version/updated/created/scope，agent 管 name/description/tags）；hash 算 canonical bytes；rollback 取正文 mint 新版本 | §3.9 |
| A3 | local 加 scope 級鎖（index/audit）；sqlite 每 request 連線 + `busy_timeout` + WAL 單寫者 | §7 |
| B1 | 新增 `restore` action（歸檔還原為新版本） | §2 / §4.3 |
| B2 | apply create/move/restore 目標已存在 → `PROPOSAL_STALE` | §4.3 |
| B3 | rollback 目標被 prune → `VERSION_NOT_FOUND` | §4.3 |
| B4 | move 改寫 frontmatter scope、URI 改變；同名衝突 → `PROPOSAL_STALE` | §4.3 |
| B5 | `expired` 為 lazy 態；終態提案 GC retention knob-controlled（`MCP_SKILLS_PROPOSAL_KEEP_DAYS` 默認 `0` = 不限，正值才按年齡清除並寫 `op=prune`） | §3.5 / §8 |
| B6 | 每個 tool 回單一 `TextContent`（JSON），失敗另設 `isError=true` | §4.3 |
| B7 | audit 加 `action` 欄位；移除 `archive` op（delete = `op=apply, action=delete`） | §3.6 / §3.8 |
| C1 | pin `mcp` SDK 版本；M5 前 spike 驗證 SSE + Streamable HTTP 共掛 | §9 |
| C2 | merge `relation` 閾值以 fixture 釘死；`subcase` 為啟發式、非硬保證 | §4.4 |
| C3 | `search_skills` query = name+description+tags 大小寫不敏感 substring；tags 精確過濾 | §4.3 |
| C4 | WAL 備份須 checkpoint 或拷三檔 | §10 |
| D1–D8 | runs ring 觀察行為一致 / `source` 保留 / UTC 存檔 / stdio-http 措辭 / `/health` 免認證 / 參數化測試範圍 / 大小限制=body / 無 rename | §3 / §4 / §9 / §10 |

### M5 定案（2026-11-23，transport 實現）

| # | 決定 | 落地章節 |
|---|---|---|
| E1 | 不雙掛 Starlette 同路徑（`Router` 首次 FULL match 即返回，第二 app 不可達）；用單一 ASGI 路徑分發層（`web.py`）；server lifespan 顯式轉發兩子 app + uvicorn `lifespan="on"`；DNS rebinding protection 顯式關閉；bind 原為 `0.0.0.0`——**003/FR-019 修訂**：默認僅綁 loopback（`127.0.0.1` + `::1`），對外暴露須顯式 `MCP_SKILLS_HTTP_HOST`（§4.5 / §4.6） | §4.5 / §4.6 |
| E2 | SQLite 事務連線改為 **per-thread**（`threading.local`）：SDK 把 sync handler 派到 worker thread、async handler 跑在 event loop thread，原 instance 級 txn slot 會跨線程借出連線 → `sqlite3.ProgrammingError`（M5 e2e 雙端點並發時發現，A3 的「每 request 連線」在寫入臨界區內的精化） | §3.8 / §7 |
| E3 | async tool 將阻塞 `service.*` 調用 offload 到 worker thread（`asyncio.to_thread`）：event loop 為所有 session 共用（SSE 心跳等），寫入期間不得阻塞 | §4.5 |

### M7 定案（2026-11-26，數量上限與淘汰）

| # | 決定 | 落地章節 |
|---|---|---|
| F1 | 上限 = **每 scope 各 50**（`MCP_SKILLS_MAX_SKILLS_PER_SCOPE`，`0`=不限；active only，歸檔不佔額）；propose + apply **雙層硬擋** `CAP_REACHED`（apply 被擋的提案維持 pending，淘汰後可直接再 apply） | §3.10 / §4.3 |
| F2 | 質量信號 `never_run` / `stale`（90 天）/ `failing`（≥3 次且成功率 <50%），優先級 never_run > stale > failing；`eviction_candidates` 取前 10，**僅證據**（曝露於 CAP_REACHED 錯誤體 + index ≥90% cap 的 `## cap pressure` 節） | §3.10 / §3.7 |
| F3 | **淘汰永遠人工**：server 絕不自動歸檔；淘汰 = `propose(delete)` → 展示 diff → 用戶同意 → `apply`（歸檔可 restore）；撞頂時優先合併（merge_candidates） | §3.10 / §4.1 |
| F4 | 歸檔保留 `MCP_SKILLS_ARCHIVE_KEEP_DAYS`（默認 180 天，`0`=不限），超期由既有 `_gc_best_effort` 清除並寫 `op=prune` 審計 | §3.10 |
| F5 | index **維持 scope 內字母序**，不依呼叫次數 / 近因性排序（2026-11-26 用戶同意）：index 是匹配表非排行版（agent 須掃全表、排序與當前任務相關性無關）；累計熱度會把 stale 高頻 skill 釘在表頭；穩定順序保持 diff-friendly 且 `record_skill_run` 不觸發 index 幻覺變動。低價值端由 cap pressure / candidates 覆蓋；日後若確需熱度提示，加**獨立小節**（如 recently active，依 `last_run`、≤5 條）而非重排主表 | §3.7 |
| F6 | **兩層頻率 index**（主 index = top 10 依呼叫次數；agent 熱清單無命中才讀全量 index）亦**拒絕**（2026-11-26，F5 補記，用戶同意）：① 規模錯配——線上 4/50，top-10 即全表，cap 時全表亦僅 ~2–3KB，收益為零而成本先行；② 完整性保證由結構性降為指令性——現行機制下一次 read = 全集、recall 由構造保證，兩層制需 agent 自行判斷「熱清單無命中」並自願二次讀取，而該觸發情境恰是陌生任務下最可能跳過可選步驟之時；③ 頻率軸仍錯（同 F5）——stale 高頻與 `failing` 高次數 skill 被釘進快車道表頭（與 M7 降級信號反方向）、新沉澱 `never_run` skill 在快車道不可見；④ top-10 成員 / 順序隨每次 `record_skill_run` 邊界擾動 → 物化 `index.md` 每次 run 快車道段重寫；⑤ 規模已有正確軸路徑：`search_skills` 相關性過濾 + M7 curation（cap pressure / `eviction_candidates`）。**Revisit 觸發**：持續 >30 skills/scope 或實際觀察到命中落在熱清單外；屆時依 F5「獨立小節」條（`last_run`、≤5 條、同一 resource 一次 read、不設兩段式 gate） | §3.7 |

### A′ 定案（2026-11-26，附件腳本內嵌）

| # | 決定 | 落地章節 |
|---|---|---|
| G1 | 附件腳本走 **A′（整包內嵌）**：`skill.md` 的 `## 附件腳本` 節（每 stage 一個 `### stage-N` + fenced code）；單一 `content` 字串、一條 pipeline = 一個 skill；**非**獨立 asset resource | §3.11 |
| G2 | **核心不變量**：版本化單位 = 整包（SOP + 全部 stage 腳本）、絕非單腳本（段間 I/O 合約、防漂移斷鏈）；由此免費取得一次 read / 一個 diff review 全 pipeline / 零 schema-store 變更 | §3.11 |
| G3 | 四條慣例（agent 遵循、server 不強制不執行）：① 邊段 run-specific 參數走 argv、中段純函數只認 `$WORKDIR` 檔名零硬編碼（防污染延伸）；② 段間資料合約寫 SOP 不寫腳本 + `$WORKDIR`（`mktemp -d`）慣例；③ body >32KB warn / **>50KB 拒 = A′→B 遷移觸發**（閾值可經 env 配置）；④ pipeline = 一個 skill（通用中段 transform 日後或拆獨立 skill） | §3.11 |
| G4 | 執行 / 安全邊界：MCP resource 不自動執行，agent read→寫檔→自跑、**server 絕不執行**；腳本是執行碼、攻擊面更大，仍走同一兩段式 propose/apply + client approval + 密鑰掃描 | §3.11 / §7 |
| G5 | **狀態 = 已落地**（2026-11-26）：`templates/skill.md` 註解式 `## 附件腳本` 骨架 + `instructions`（§4.1 / `server.py`）一句慣例 + `test_server_read.py` 兩處斷言；零 schema / store / 雙後端測試變更；離線容器內測試門禁綠（exit 0） | §3.11 |
| G6 | **方案 B**（獨立 asset + 原子 bundle 版本化）暫不採用、列 **M8 級**後備；觸發 = 整包 >50KB 或需分階段 lazy load；成本 = domain model + 雙後端 storage primitive + 整包 diff/hash write path + 通知 + 雙後端測試 | §3.11 |
