---
scope: global
version: 1
created: '2026-12-25T05:49:01.899888+00:00'
updated: '2026-12-25T05:49:01.899888+00:00'
name: speckit-upgrade
description: Spec Kit 兩層升級與擴充管理 SOP——CLI（specify self check/upgrade，先 dry-run）與項目檔案（manifest-aware：integration status → 逐 key upgrade → extension update），dev 版本安全處理與行為變更核對；含 hyperdrive 建議擴充表（git 必裝 / agent-context 建議 / github 可選）。precheck 的 15 天升級提示被用戶接受、或用戶主動要求升級/更新擴充時載入。
tags:
- speckit
- upgrade
- extensions
depends_on:
- speckit-git
---


## 適用場景

- `speckit-precheck` 檢測到 `.specify` 超 15 天未更新，用戶同意升級。
- 用戶主動要求「升級 Spec Kit / 更新擴充」。
- feature 之間的例行維護。**feature 進行中不升級**——hyperdrive 流程中途換基線會污染 runs 台賬與產物參照物。

## 前置條件

- 目標倉庫 git 工作區乾淨：未提交變更先 commit（升級的回滾錨點就是 git 本身）或 stash。
- 記錄當前基線：`.specify/init-options.json` 的 `speckit_version`、`.specify/integration.json` 的 `installed_integrations` keys。

## 步驟

1. **版本對比（只讀）**：`specify self check`（對照最新 GitHub release）＋ `specify check`（環境掃描）。**dev/預發布特例**：本地版本高於最新穩定版時（如 1.5.x.dev0 > v1.5.y），不自動降級——向用戶呈現兩個選項（留在 dev / 切回穩定 tag）並等裁決。
2. **升級 CLI**：先停掉可能在跑的 `specify mcp` server 進程（uv 無法替換正在運行的環境）→ `specify self upgrade --dry-run` 預覽 → 用戶確認 → `specify self upgrade`；需釘版本用 `--tag vX.Y.Z[suffix]`。舊版 CLI 無 self upgrade 時手動兜底：`uv tool install specify-cli --force --from git+https://github.com/github/spec-kit.git@vX.Y.Z`（pipx 安裝則用 pipx 等價命令）。
3. **更新項目檔案（manifest-aware，首選路徑）**：`specify integration status` → 對每個已安裝 key 執行 `specify integration upgrade <key>` → `specify extension update`。報「managed files 被本地修改」時**停下逐項看 diff**，經用戶確認才可 `--force`——不許為了讓報錯消失而強推。`constitution.md` 不經此路徑更新；specs/、源碼、git history 官方確認安全（specs/ 完全排除在模板包之外）。
4. **Fallback（僅當 manifest 缺失或損壞）**：commit 完成後 `specify init --here --force --integration <key>`，事後審查全量 diff。現有倉庫出現「directory is not empty」警告屬預期行為（只合併 Spec Kit 基礎設施檔案）。
5. **驗證與行為變更**：`specify self check` 顯示 Up to date；抽查 slash command 檔案存在（opencode 集成即 `.opencode/commands/speckit.*.md`）；閱讀新版 release notes，逐條處理行為變更。已知示例：#3790 起 `/constitution` 不再回寫模板（運行時解析），可選清理＝把 plan-template 的 Constitution Check 節重置為指標 `[Gates determined based on constitution file]`，或 `specify preset add constitution-sync` 保留舊行為。
6. **擴充管理**：盤點 `specify extension list [--json]`；發現 `specify extension search [query] [--verified]`；詳情 `specify extension info <name> [--versions]`；安裝/更新按下方建議表（`specify extension add <id>` / `specify extension update [id]`）；卸載 `specify extension remove <name>`。組織可用 `SPECKIT_CATALOG_URL` 指向自建 catalog；**社群 catalog（catalog.community.json）擴充官方聲明不審計代碼——安裝前必須讀源碼**（證據紀律），未讀不裝。
7. **收尾**：按 `speckit-git` MEMORY 規範寫一個升級 commit（learned 行記錄版本與行為變更，rejected 行記錄放棄路徑，trailers 記 Tested/Not-tested）；record_skill_run。完成判據：CLI 與項目檔案到達目標版本（或用戶明確選擇保持現狀），驗證輸出已寫入 commit message。

## hyperdrive 建議擴充（官方 catalog.json 數據，2026-12 研究）

| 擴充 | 目錄版本 | 與 hyperdrive 的關係 | 建議 |
|---|---|---|---|
| git | 1.0.11 | 規則 7「git 檢查點」的落地件：feature 分支編號/校驗/remote 檢測＋auto-commit hook。注意現已改為 opt-in，需顯式 `specify extension add git` | **必裝** |
| agent-context | 1.0.3 | 自動管理編碼 agent 上下文檔案（如 AGENTS.md/CLAUDE.md，帶 plan 引用與可配置 marker）——契合 precheck「AGENTS/README 回填」承諾與 constitution 注入 | 建議 |
| github | 1.0.9 | tasks 清單 → GitHub issues，implement 後可選動作 | 可選 |
| assess / bug | 1.0.3 / 1.0.2 | 想法評估上游漏斗（go verdict → /speckit.specify）與獨立 bug 流程；不在 hyperdrive 主鏈上 | 按需 |

## 常見陷阱 / 例外處理

- IDE 類 agent 升級後出現重複 slash commands：刪除舊命令檔案再重啟；CLI 類直接檢查對應目錄（`.opencode/commands/` 等）。
- uvx 是一次性臨時環境，不會更新持久安裝的 CLI——版本對不上時先分清用的哪個。
- 遷移安裝（自訂 `PIPX_HOME`/`UV_TOOL_DIR`/`XDG_DATA_HOME`）升級時必須保持同一組環境變數，否則裝錯位置；Windows 上 uv tool 場景 `self upgrade` 只印出命令不執行，需手動跑一次。
- 上游 issue #1701（after_tasks/after_implement hook 不觸發）已於 2026-03-04 修復關閉。但 hyperdrive **仍不依賴** extensions.yml hook 自動觸發——orchestrator 顯式 dispatch，行為確定且可審計；git 擴充的 auto_commit hook 屬錦上添花，不是主流程前提。
- `specify self upgrade` exit code 124 語義有歧義（內部超時 vs installer 真超時），按輸出訊息區分。

## 禁止事項

- 不為消除「本地已修改」報錯而直接 `--force`；未經用戶確認不降級 dev 版本；fallback init 前必先 commit。
- 不在 hyperdrive feature 流程進行中執行升級。
- 不自動安裝未讀源碼的社群擴充。
