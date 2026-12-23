---
scope: global
version: 1
created: '2026-12-23T19:17:30.701436+00:00'
updated: '2026-12-23T19:17:30.701436+00:00'
name: speckit-git
description: Git workflow 紀律與 agent-memory commit 規範——commit message 以類型化行動行（intent/decision/rejected/constraint/learned）書寫，使 git log 成為跨会话持久記憶；含寫入時機、召回協議與 git 最佳實踐清單。agent 在 Spec Kit 倉庫產生 commit、新會話需恢復上下文、或用戶要制定/審計 git 紀律時載入。
tags:
- speckit
- git
- memory
depends_on:
- speckit-git-initialize
- speckit-git-feature
- speckit-git-commit
- speckit-git-remote
- speckit-git-validate
---


## 適用場景

- agent 即將在 Spec Kit / agent 協作倉庫產生 commit——commit message 即持久化 MEMORY。
- 新會話開始，需要恢復「上次做了什麼、為什麼這麼做、踩過什麼坑」。
- 用戶要求制定或審計倉庫的 git workflow 紀律。

## Commit = MEMORY 規範（嚴格遵循）

三層結構：Conventional Commits subject ＋ body 類型化行動行（記憶層）＋ 可選 trailers（機器查詢層）。格式依據：Contextual Commits 開放規範（五型行動行）＋ Lore protocol（arXiv 2603.15566，trailer 層）。

```text
<type>(<scope>): <imperative summary，目標 ≤50 字符，硬上限 72>

intent(hyperdrive): 讓用戶從想法一路走到實現且每步帶對抗質檢
decision(naming): skill id 用連字符不用點號——MCP slug 校驗拒點號
rejected(asset-resource): server 加 asset 通道——收益未證，先用 skill resource 複用
constraint(store): 寫庫必須走 propose→consent→apply 兩段式
learned(slug): MCP slug regex ^(a-z0-9)([a-z0-9-]{0,62})?(a-z0-9)$ 不允許點號，別再試

Confidence: high
Tested: stage-1 script against real and missing session ids
```

硬規則：

1. **One commit, one intent**——不相關改動必須拆分（atomic）。
2. Body 行動行五型，72 字符硬換行、一條一行；必填性如下：

| 類型 | 何時必須 | 記錄內容 |
|---|---|---|
| `intent(scope)` | 每個 commit | 用戶訴求與動機（why，不是 what） |
| `decision(scope)` | 存在過備選方案時 | 所選方案＋一句理由 |
| `rejected(scope)` | 拋棄過某做法時 | 被棄選項＋弃因——防止後續會話重做死路 |
| `constraint(scope)` | 有硬限制塑形實現時 | 限制本身與來源 |
| `learned(scope)` | 發現坑或事實時 | 可複用結論；覆盤與召回的首選目標 |

3. `type` 詞表：feat | fix | refactor | docs | test | chore | skills；仓库領域前綴（如 `skills:`、`index/server:`）用作 scope。
4. 可選 trailers（Lore 風格）：`Confidence:`、`Tested:` / `Not-tested:`、`Directive:`——供機器查詢，節制使用。
5. commit message 禁密鑰、憑據與敏感絕對路徑；引用本地文件僅用倉庫相對路徑。

## 寫入時機（commit 即檢查點）

1. `speckit-hyperdrive` 每個階段 gate 通過後 → 一個 commit（階段＝天然檢查點）；triage 裁決、三振裁决等台賬變化併入同批或獨立成 commit。
2. 高危操作（重派、回退、清理類命令）前后各一個 commit——該 run 的 diff 就是一等公民產物，`git show <sha>` 即 agent 自己的工作報告。
3. implement 的任務批次邊界 → 每批一個 commit。

## 召回協議（記憶的讀側）

1. 會話開始：`git log --oneline -15` 掃近期 intent。
2. 按類型深潜：`git log --grep 'decision(' --grep 'learned(' -i`；單文件歷史 `git log -p -- <path>`。
3. 與 feature-dir 台賬（runs.jsonl / open-questions.jsonl / triage-log.md）互為索引：台賬管精細過程數據，commit message 管決策與教訓記憶。
4. 開新工作前先檢索相關 `rejected(`/`learned(` 條目，避免重做死路、重踩已知坑。

## 最佳實踐清單

- [ ] Atomic 且自說明：subject 一行讓 reviewer 明白 what＋why。
- [ ] 共享分支禁 force-push / 改寫歷史；個人分支合并前先 rebase。
- [ ] 分支命名走 `speckit-git-feature`（sequential/timestamp 編號），用 `speckit-git-validate` 校驗。
- [ ] 機器本地狀態不入庫（`.specify/.gitignore` 已排除 feature.json、local-config 等）。
- [ ] 破壞性 git 操作前置防護銜接（如 git-guardrails 類 hook 技能）；本技能自身永不主動執行 push / reset --hard / clean。
- [ ] auto-commit hook（`speckit-git-commit`，conventional 風格）產出的 message 同樣必須符合上述 MEMORY 規範——自動化不豁免 body 行動行。

## 相關技能

- `speckit-git-initialize` / `speckit-git-feature` / `speckit-git-commit` / `speckit-git-remote` / `speckit-git-validate`：Spec Kit git 擴展命令（機械操作層）；本技能管訊息內容與紀律層，兩層互不替代。
- `speckit-hyperdrive`：階段 gate commit 的生產者；其台賬是本技能召回協議的數據源之一。
