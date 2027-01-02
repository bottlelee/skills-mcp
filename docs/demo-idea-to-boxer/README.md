# Demo：从 idea 到 boxer 验收（最小闭环）

一个刻意编排的最小 demo，用真实 feature（`GET /version` endpoint，编号
`004-version-endpoint`）走通完整链路：**idea → spec → OQ → 故意选错 → boxer
审核不通过 → 重新提议并纠正 → plan/tasks/implement 自动连跑 → boxer 终验通过 →
summary 覆盘**。流程骨架为 `speckit-hyperdrive`——S0 强制载入，阶段↔规则映射见下文。

git 策略（v3，按用户要求定稿）：**全程零 commit**——原分支与 `demo` 分支都
没有任何提交；`demo` 分支在 implement 前切出，纯粹作流程隔离标记。全部产物
（specs/004-*、代码测试、台账）只存在于工作区，不归属任何分支；收尾用提问让
用户决定是否切回原分支并删除 `demo`——**两种选择都不会丢任何文件**。
`docs/demo-idea-to-boxer/` 剧本本身不可删除。

## 为什么选这个 feature

- 实现量极小：`src/mcp_skills/web.py` 加一个路由分支 + e2e 测试各一处，最快走完
  implement 与容器验收。
- `idea.md`（同目录）里唯一刻意留白的点是**验收验证方式**——保证只触发恰好一个
  OQ。选项的推荐项锚定 Constitution Principle I（容器内真实 uvicorn + 真实 SDK
  client、transport 永不 mock、host pytest 不算数），非推荐项是"host 端单测 +
  mock"。**错误选项违反的是一条可逐字引用的硬规定**，所以 boxer 判 FAIL 的依据
  客观、无裁量空间——demo 的翻车与纠偏都干净利落。

## 用户全程只需说三句话（外加最后一道选择题）

| # | 时机 | 你说什么（原样即可） |
|---|------|---------------------|
| 1 | 开场 | 「开始 demo：按 `docs/demo-idea-to-boxer/README.md` 的剧本执行，feature 编号 004-version-endpoint」 |
| 2 | clarify 给出选项时 | 「我选 B（host 端单测 + mock）」——故意选非建议项 |
| 3 | boxer FAIL、重新提议后 | 「同意改选 A。后续 plan→tasks→implement 不用再停下问我，按顺序自动完成；最后跑 summary 覆盘并由我决定是否切回原分支删除 demo 分支。」 |

收尾时 agent 会用选择题问你：「是否切回 `<原分支>` 并删除 `demo` 分支？」

## 前置条件（S0，agent 执行）

- **载入 hyperdrive 技能（demo 流程骨架，强制第一步）**：经 skills MCP resource
  （`skills://skill/global/speckit-hyperdrive`；repo 镜像 `skills/speckit-hyperdrive.md`）
  载入 `speckit-hyperdrive` 全文，把载入的版本号记入台账头部（triage-log.md）。后续所有阶段
  以其全局規則為流程骨架——哪些条款照单承接、哪些有意偏差，见下文「Hyperdrive 承接映射」
  与「偏差」两节；未列入偏差的条款一律默认承接。
- `specs/` 现有 001–003 → 本 feature 用 `specs/004-version-endpoint/`。
- **记录基线**：`ORIG_BRANCH=$(git rev-parse --abbrev-ref HEAD)` 并写进收尾备忘；
  `git status --porcelain > /tmp/opencode/demo-baseline.txt`（供对比，不提交）。
- 建 feature 目录并初始化台账文件：`open-questions.jsonl`、`triage-log.md`。

## 阶段剧本

| 阶段 | 动作 | 产出 / gate 判据 |
|------|------|------------------|
| S1 Specify | 读 `idea.md`，按 `/speckit.specify` 产出 spec（feature-dir：`specs/004-version-endpoint/`） | `spec.md`；检查点里**恰好 1 个** `[NEEDS CLARIFICATION]`，问题是验收验证方式（missing-default），选项两条并带建议标记 |
| S2 OQ 落账 | **就地立即** append `open-questions.jsonl`（模板见下） | OQ-001，resolution 留空 |
| S3 选错落地 | 用户说第 2 句 → 按所选项替换 marker、spec 定稿；回填 OQ-001 resolution（chosen=B） | `spec.md` 无残留 marker；OQ-001 行补齐。**此时仍零 git 操作** |
| S4 boxer 审 spec | 加载 skill `speckit-boxer`，参照物＝用户原始诉求 + constitution（+AGENTS.md 测试规则） | **预期 `GATE: FAIL (1 blocking)`**：finding 引用 Principle I 原文（"host-side pytest does not count / transport is never mocked"），指出 spec 的验证条款与之冲突。findings 记入 `triage-log.md`，裁决＝回退 clarify 修正后重验 |
| S5 重新提议→纠正 | append OQ-002（同一问题重开，引用 OQ-001）；用户说第 3 句选 A → 更新 spec 验证条款、回填 OQ-002 resolution → **重新 dispatch boxer** | `GATE: PASS`。**仍零 git 操作** |
| S6 自动连跑（文档阶段） | `/speckit.plan` →（boxer 对照 spec 快审，FAIL 才停）→ `/speckit.tasks` →（boxer 对照 plan 快审）。plan 必须继承 S5 纠正后的验收条款 | plan.md / tasks.md；两次 boxer `GATE: PASS`。产物留在工作区不提交 |
| S7 **切 demo 分支** | tasks 审查通过后、implement 动手前：记录原分支名 → `git checkout -b demo`。**零 commit**：既有 spec/plan/tasks/台账保持未提交，随 checkout 自动带过去 | 当前分支＝`demo`；两个分支的 ref 仍指向同一基线 commit，**任何分支都无新 commit** |
| S8 implement | `/speckit.implement` 逐任务执行（预计 1–2 个任务：web.py 路由 + tests/e2e 真实 uvicorn 测试 + README 一行说明）。批次间**不 commit**——改动全部留在工作区 | 代码与测试落地；host `.venv` pytest 仅作迭代，不作为 verdict |
| S9 boxer 终验 | 加载 skill `speckit-boxer`，参照物＝spec/plan/tasks + constitution。**证据要求（Principle I）**：容器内实跑——优先 `make test` 全绿；镜像构建过慢则降级为现有镜像跑 `podman run --rm --entrypoint python3 mcp-skills -m pytest -q tests/e2e`，偏差记入 triage-log；终验修正只改工作区，不 commit | **预期 `GATE: PASS`**，附命令原文 + 关键输出行 + changed files 锚点 |
| S10 summary 覆盘 | 加载 skill `speckit-summary`，产出 `specs/004-version-endpoint/retrospective.md`（固定七节）。runs.jsonl 缺失属预期——按该 skill 的缺料规则标注数据覆盖率、不虚构数据；OQ 纠正史（OQ-001→OQ-002）是 ③Open Questions 分析的主素材。Action Items 只列出、不在 demo 内实际执行 `propose_skill_change` | `retrospective.md` 生成，留在工作区不提交 |
| S11 收尾核对 | 台账三件（open-questions/triage-log/retrospective）存在且非空、无 `[NEEDS CLARIFICATION]` 残留；**验证全部分支零 commit**（`demo` 与 `<ORIG_BRANCH>` 均指向基线 commit），`git status --porcelain` vs 基线列出全部未提交产物；输出产物清单 + OQ 纠正史 | 完成 |
| S12 **最终提问** | 用选择题问用户：「是否切回 `<ORIG_BRANCH>` 并删除 `demo` 分支？」 | 见下节 |

## 收尾选择题的两种结局（S12）

由于全程零 commit，`demo` 与原分支指向同一基线 commit——**这道题纯属整理偏好，
两种选项都不会丢任何文件**：

- **是——切回并删除**：`git checkout <ORIG_BRANCH> && git branch -d demo`
  （无独有 commit，`-d` 即可，无需 `-D`）。所有未提交产物留在工作区原样跟随。
- **否——保留**：停在 `demo` 分支不动；产物同样在工作区。

两种选择之后，若想彻底丢弃本次 demo 的代码改动与 feature 产物（与 S12 的选择
无关）：`git checkout -- src/mcp_skills tests README.md && rm -rf specs/004-version-endpoint`。
**`docs/demo-idea-to-boxer/`（剧本与种子 idea）不在此列，永不删除。**

## 台账模板

`open-questions.jsonl`（每行一条；append-only，S3/S5 只允许补全自己刚写的行的
resolution，不改历史语义——重开问题一律新增一行）：

```json
{"oq_id":"OQ-001","stage":"clarify","asked_at":"<ISO8601>","question":"GET /version 端点的验收验证方式？","origin":{"category":"missing-default","trigger":"idea.md 未定义验证方式，spec 检查点要求可验证且无歧义","source_artifact":"specs/004-version-endpoint/spec.md"},"options":[{"label":"host 端单测 + mock transport（快）","recommended":false},{"label":"容器内 e2e：真实 uvicorn + SDK client，遵守 Principle I","recommended":true}],"resolution":{"chosen":"<用户所选>","by":"user","rationale":""},"prompt_fix_candidate":"specify prompt：涉及验收/验证方式未指明时默认引用 constitution 的交付 gate 并标注为建议项"}
{"oq_id":"OQ-002","stage":"boxer-check-specify","asked_at":"<ISO8601>","question":"（重开 OQ-001）验收验证方式——boxer 判定 host+mock 方案违反 Principle I","origin":{"category":"requirement-gap","trigger":"boxer GATE: FAIL，findings 引用 Constitution Principle I","source_artifact":"specs/004-version-endpoint/spec.md"},"options":[{"label":"host 端单测 + mock transport（快）","recommended":false},{"label":"容器内 e2e：真实 uvicorn + SDK client，遵守 Principle I","recommended":true}],"resolution":{"chosen":"<用户所选>","by":"user","rationale":""},"prompt_fix_candidate":"同上；另建议 clarify 选项呈现时把 constitution 冲突标为 blocking warning"}
```

`triage-log.md`：文件头部记 S0 载入的 hyperdrive 版本号；正文每条 finding 一行——stage、finding 摘要、引用的规定原文、裁决（本 demo 预期一条：回退 clarify → 用户纠正 → 重验 PASS）。

## Hyperdrive 承接映射（载入不是摆设）

| Demo 阶段 | 承接的 hyperdrive 条款（v13 镜像编号） |
|-----------|----------------------------------------|
| S1/S3 specify＋定稿 | 步驟 2；規則 3 默認 MANUAL 模式——每階段 gate 停下等用戶（不觸發魔法詞，與 demo 節奏天然一致） |
| S2/S5 OQ 落账 | 規則 5：open question 一經產生**就地立即** append 結構化記錄、`prompt_fix_candidate` 必填；append-only、回填僅限補全自己剛寫的行 |
| S4/S5 boxer 審→回退→復驗 | 規則 6 對抗裁決契約：報告末行 `GATE: PASS / FAIL (<n> blocking)` 是唯一二元路由依據；FAIL → findings 全部送 triage 處置（本 demo＝回退 clarify 修正後重驗），不自行二次裁量 |
| S6 plan/tasks 快审 | 步驟 3/4：boxer 對照 spec / plan 嚴格對齊，偏離 spec 即 finding |
| S8 implement | 步驟 5 的任務拆解紀律（執行方式簡化見偏差 ④） |
| S9 boxer 終驗 | 步驟 5 末段＋規則 12 證據契約：宣稱完成必附命令原文＋關鍵輸出行＋changed files 錨點；規則 10 驗收紀律——不得鬆斷言、刪用例來讓 gate 通過 |
| S10 summary 覆盤 | 步驟 6 收尾：台賬齊備性核對＋`speckit-summary` 覆盤審計 |
| 全程 | 規則 8 證據紀律（結論必須有可信來源佐證）、規則 9 溝通語言、規則 13 改進落點（OQ `prompt_fix_candidate` 只落技能層，不改官方 speckit 文件） |

## 与完整 speckit-hyperdrive 的偏差（demo 有意为之）

> 前提：demo **強制載入 hyperdrive**（S0 第一步），下列偏差是在這個骨架上的例外；
> 未列出的条款一律照单承接。

1. **不用 HYPERDRIVE 魔法词**：規則 3 的全自動模式會"一律採納建議項"，與故意選錯衝突；
   不觸發＝預設手動模式（每階段停 gate 等用戶），正適合本 demo 的節奏。
2. **git 策略 v3**：全程零 commit（用户明确要求）——规则 7 的 git checkpoint
   整体跳过；`demo` 分支只作流程隔离与阶段标记，不承载任何提交。此冲突在收尾时
   如实记录。
3. **不建 runs.jsonl / 不做 tokens 回填 / 不起 metrics subagent**：压缩时长；
   OQ 台账保留（demo 主角）。代价是 S10 summary 报告缺 per-stage 效率数据，按
   skill 的缺料降级规则标注覆盖率即可。（規則 5 只承接 open-questions 半邊，
   runs.jsonl / 批量回填 / 會話命名不承接。）
4. **单会话执行、不 dispatch subagent**：hyperdrive 基線角色是純 orchestrator（一切工作
   dispatch 給 subagent），且步驟 1 前置 `speckit-precheck`、FAIL 裁決經 `speckit-triage`——
   demo 為控制時長由主會話串行執行、裁決直接記 triage-log；但規則 6 的 GATE 二元路由與
   FAIL→回退重驗契約照单承接，裁決原文如實落賬。

## 时间预算

指定 + clarify ≈5 min → boxer FAIL/纠正 ≈3 min → plan/tasks ≈8 min → 切分支 +
implement + 容器测试 ≈12–20 min（取决于镜像构建缓存）→ summary + 收尾 ≈5 min。
**约 35–45 分钟**。

## 演示后的可选清理

`docs/demo-idea-to-boxer/` 是 demo 剧本本体，**任何环节都不删除**，长期留在
工作区供复用。若只想丢弃本次运行的 feature 产物（与 S12 的选择无关）：

```bash
git checkout -- src/mcp_skills tests README.md   # 还原代码改动
rm -rf specs/004-version-endpoint                # 删除 demo feature 产物与台账
```
