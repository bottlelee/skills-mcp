# speckit-hyperdrive 自动化开发工作流 — 设计记录（最终形态）

> 状态：**已实现**。权威源为 skills MCP（global scope），本仓库 `skills/` 目录保留镜像副本（2026-12-25 同步）。
> 本文档记录「需求 → 最终实现」的映射与关键设计决策；各技能的操作细节以其在 MCP 中的正文为准，本文不复制。

## 1. 基线与定位

| 需求 | 最终实现 |
|---|---|
| 纯 orchestrator，不参与任何 inline 操作 | `speckit-hyperdrive`「基线角色」：只做 dispatch、验证路由与状态追踪；一切实际工作交给 subagent |
| 基于 speckit.org 做增强 | specify/plan/tasks/implement 四阶段复用 Spec Kit 官方 OpenCode 命令（`/speckit.*`，见 `.opencode/commands/`）；编排层叠加对抗质检、台账与 git 检查点 |
| 结合 skills MCP 的 `speckit-boxer` | 每阶段产出物由 dispatch 的 boxer 验证；其报告末行 `GATE: PASS / FAIL (<n> blocking)` 是唯一二元路由依据（hyperdrive 全局规则 6 × boxer step 6，双侧契约） |
| 用最通俗易懂的语言（默认简体中文）向用户描述内容 | hyperdrive 全局规则 9：面向用户的描述默认通俗简体中文、术语附一句话解释；文风三则——不废话（直击重点）、严谨（结论有依据）、通俗易懂（短句与例子优先）；台账字段与文件名保持英文（机器消费） |

## 2. 技能清单（skills MCP · global，权威源）

| skill | ver | 职责 | 本次变动 |
|---|---|---|---|
| speckit-hyperdrive | 8 | 主编排器：阶段串联、dispatch、路由、台账 | **v7→v8**：文风三则并入规则 9（见 §10 第四轮） |
| speckit-precheck | 2 | 前置四项检查 + 自动修复引导 | **v1→v2**：升级提示显式挂钩 speckit-upgrade（见 §10 第五轮） |
| speckit-triage | 2 | finding 裁决、回退路由、三振出局 | 核查已合规，未变 |
| speckit-boxer | 3 | 对抗验证 / Spec Kit 阶段 validator | **v2→v3**：新增 Acceptance Integrity 攻击类（见 §10 第二轮） |
| speckit-summary | 2 | feature 覆盘审计 + ontology 推送 | **v1→v2**：报告 §2 增 per-task 明细表 |
| speckit-upgrade | 1 | Spec Kit 两层升级与扩展管理 SOP + hyperdrive 建议扩充表 | **新建**（见 §10 第五轮） |
| speckit-git | 1 | MEMORY commit 规范与 git 纪律 | 引用经来源验证，未变；新增入 hyperdrive depends_on |
| speckit-git-initialize / -feature / -commit / -remote / -validate | 1 | Spec Kit git 扩展命令（机械操作层） | 未变 |
| opencode-session-metrics | 1 | 只读查询单会话 tokens/起止时间，回填台账 | 未变；hyperdrive 附件脚本 stage-1 引用它 |

依赖清理：v4 的 `depends_on` 混入了 `speckit-specify/clarify/plan/tasks/implement/constitution` 等**命令层 id**（它们是 OpenCode commands，不是库内 skill）；v5 移除，只保留真实技能依赖并新增 `speckit-git`。

## 3. 前置检查 → `speckit-precheck`

四项检查相互独立、逐项汇总；**任何一条不成立即自动载入并执行对应修复**；全部 ✅（或用户明确推迟 ⚠️ 项）才可进入 specify：

1. **git 管理**：`git rev-parse --is-inside-work-tree` 非 true → 引导 git init（必要时补初始 commit）。
2. **文档锚点**：根目录存在 README.md 与 AGENTS.md；缺失则经用户确认后建空文件，内容由 implement 收尾阶段回填（hyperdrive 步骤 6 兑现承诺）。
3. **Spec Kit 初始化**：`.specify/` 含 templates/scripts/memory；缺失引导按 speckit.org 官方方式初始化。另取 `.specify` 内文件最新 mtime，距今 >15 天 → 引导版本升级（仅引导，不阻塞）；用户同意升级 → 载入 `speckit-upgrade` 按其 SOP 执行（precheck 自身永不跑升级命令；升级在 feature 间隙做）。
4. **constitution**：`.specify/memory/constitution.md` 存在且非空；缺失 dispatch subagent 执行 `speckit-constitution`。

## 4. 工作流管线（hyperdrive 步骤 1–6）

```text
用户输入
  → [1] precheck（subagent）                 四项全 ✅ 才推进
  → [2] /speckit.specify → spec.md           boxer 验证（参照物＝用户原始诉求 + constitution）
  → [3] /speckit.plan    → plan.md           boxer 验证（参照物＝spec.md，严格对齐；偏离即 finding）
  → [4] /speckit.tasks   → tasks.md          boxer 验证（参照物＝plan.md：可溯源/覆盖完整/无凭空新增）
  → [5] implement                             一个 task 指派一个 subagent，禁止同一 subagent 串行多任务；
                                              按并行上限分批派发；每 task 独立 runs.jsonl 行（anchor 含 Txx）；
                                              全部完成 → boxer 终验（参照物＝spec/plan/tasks + constitution 合规条款）
  → [6] 收尾                                  回填 AGENTS/README、产物清单 + 已知问题 + strike 史、
                                              record_skill_run，提示调用 speckit-summary 覆盘
```

- 每阶段 `GATE: FAIL` → 全部 findings 送 `speckit-triage`：逐条分类（**必修**＝指定回退阶段／**记录不阻塞**／**驳回**）；需求含糊走 `/speckit.clarify` 修正后重验，其余按路由回退对应阶段。
- **三振出局**：同一 finding 指纹第 3 次出现 → 立即中止一切自动推进，写入 known-issues，向用户呈报三次复现史并请求裁决（接受风险／按案回修／终止任务）。全自动模式不豁免此处与验收裁决。
- **HYPERDRIVE 魔法词**（默认 OFF）：`HYPERDRIVE` / `HYPERDRIVE ON` → 全自动模式，open questions 一律采纳建议项、不停下等确认；`HYPERDRIVE OFF` → 自下一个 gate 起恢复逐阶段确认。流程中可随时发送。

## 5. 全局要求落实对照

| 需求 | 落点 |
|---|---|
| 每个任务 dispatch 给 subagent，constitution.md 按需注入 | hyperdrive 基线角色 + 全局规则 1：设计/实作/验收类任务附全文；台账回填、指标查询等机械任务可只附 Core Principles 摘录；读不到即中止交还用户 |
| 默认每次只启动一个 subagent | 全局规则 2：默认队列深度 1；仅用户明示最大并行数 N>1 时按批派发 |
| HYPERDRIVE ON/OFF 魔法词，默认 OFF | 全局规则 3 + description 触发分支 |
| finding 重复 3 次三振出局 | triage 步骤 3–4（指纹台账计数 → halt 请示）；hyperdrive 禁止事项兜底 |
| 禁止幻想自证，必要时 research 佐证 | 全局规则 8：作为推进/裁决依据的结论必须有可信来源（官方文档、官方 repo、最佳实践文章），来源链接记入 run 的 anchor/notes；无法验证的猜测只标记为假设。boxer 的「无证据不发明漏洞」Gotcha 是 validator 侧呼应 |
| 不可擅自调整验收条件绕过测试；必须调整时给充分理由由用户裁决，自动模式下由 boxer 审核 | hyperdrive 全局规则 10（验收纪律）：调整请求结构化回报（原条件→拟新条件→理由）记入 open-questions.jsonl（`origin.category=acceptance-relaxation`）→ 常规模式停下请用户裁决；全自动模式按委派 dispatch `speckit-boxer` 审核，GATE: PASS 才放行、驳回维持原条件返工（第三次复发由三振出局兜底）。规则 3 澄清此为自动模式下唯一指定委派项。boxer v3 step 3「Acceptance Integrity (Gate Cheating)」攻击类负责 gate 侧检测删/跳/xfail/弱化验收条件，审核调整请求时严格对照参照物核心理由 |
| 通俗简体中文沟通 | 全局规则 9 |

## 6. 审计覆盘：文件与格式设计（research 结论）

所有本地产物落在同一 `<feature-dir>`（即 `specs/<NNN-slug>/`，与 Spec Kit feature 目录约定一致）：

| 文件 | 生产者 | 用途与格式 |
|---|---|---|
| `hyperdrive-state.md` | hyperdrive | 状态检查点：当前阶段、HYPERDRIVE 模式、各阶段轮次；支撑断点续跑与上下文耗尽后的接手 |
| `runs.jsonl` | hyperdrive | 每个 subagent run 一行 JSON（append-only）：`run_id / stage / skill / session_id / started_at / ended_at / duration_s / status / round / anchor{artifacts[], summary} / tokens{input, output, reasoning, cache_read} / notes`。dispatch 前同步写 status=running 骨架行（不可外包/缓冲），机械数据在 gate/批次边界批量回填——dispatch 一个 metrics subagent 逐 id 查询 `opencode-session-metrics`，语义记录事发就地写；implement 阶段每 task 一行 |
| `open-questions.jsonl` | hyperdrive | 每个 OQ 一行（append-only）：`oq_id / stage / asked_at / question / origin{category, trigger, source_artifact} / options[] / resolution / prompt_fix_candidate`。`prompt_fix_candidate` 必填——OQ 起因的结构化记录，直接供 prompt 优化 |
| `triage-log.md` | triage | 裁决台账，每行 `日期 \| stage \| fingerprint \| verdict`；指纹＝stage + 规范化 Target（路径/符号级，不含行号）+ 根因关键词，用于三振计数 |
| `known-issues.md` | triage | 遗留问题清单（三振出局或「记录不阻塞」裁决时写入） |
| `retrospective.md` | summary | 七节覆盘报告（下详） |

枚举与语义（hyperdrive「台账格式」节约定）：

- `stage`：specify | boxer-check-specify | clarify | plan | boxer-check-plan | tasks | boxer-check-tasks | implement | boxer-accept | triage | summary
- `origin.category`：requirement-gap | terminology-ambiguity | tech-choice | scope-boundary | missing-default | acceptance-relaxation（验收条件调整请求）
- tokens 四字段语义对齐 **OTel GenAI semconv**（`gen_ai.usage.input_tokens / output_tokens / reasoning.output_tokens / cache_read.input_tokens`）；回填失败记 null + notes 注明原因，不阻塞流程。

`retrospective.md` 固定七节（speckit-summary 步骤 3）：

1. Executive Summary（≤10 行：总时长/总 tokens/返工轮次/OQ 数/strike 数/总体结论）
2. 执行效率（per-stage 聚合表 + 最长板分析；implement 附 per-task 明细表——Txx、时长、tokens、重派次数）
3. Open Questions 分析（category 聚类 → top 根因 → prompt 改进清单，每条含可直接粘贴的改写文本与目标 skill/命令）
4. Plan 设计准确度（finding 归因到 spec|plan|tasks|code 四源的占比、spec→plan 偏离率、tasks 溯源缺口数）
5. 质量与遗留（strike 史、known-issues、验收结论）
6. Action Items（每条：建议 | owner（具体到 skill/命令/prompt）| 预期效果 | 可验证判据）
7. Ontology 推送记录

Ontology 推送规则（接入时执行；未接入则跳过并在 §7 记录原因）：

- 先 `ontology_search` 确认既有 about/tags label 并复用；
- 可迁移教训 → `experience_record(kind=lesson)`（一条一个 record，summary ≤500 字，detailMarkdown 放完整上下文）；重大路由裁决（如三振后的用户决定）→ kind=decision；值得复用的效率数据点 → kind=task_trace；
- `batchId=hyperdrive-<feature>-retro-<YYYYMMDD>`；sourceRefs 仅限 feature-dir 内相对路径；禁推密钥、凭据与敏感绝对路径；
- 提交后 experience_status 校验：全绿 → review_promote 过审；任何 flagged/rejected → 留队人工处理，处置建议写入报告 §7。

**台账记录架构裁决（2026-12-25，第三轮）**：

- **数据两层归属**：语义层（OQ 起因/`prompt_fix_candidate`、anchor 摘要、triage 裁决）必须由事发当下的上下文持有者就地生成，任何记录器无法代劳；机械层（started_at/ended_at/tokens/duration）的权威源是 `opencode.db`，台账回填只是查询与誊写。
- **采纳（方案 B）**：骨架行由 orchestrator 在 dispatch 前同步写入（崩溃容错锚点）；机械数据在每个 gate 通过（裁决后、规则 7 commit 前）与 implement 任务批次边界批量回填；收尾前做最后一次清尾，确保无 `status=running` 残留。
- **否决：常驻 LLM subagent 记录器**——OpenCode 的 subagent 没有空闲常驻形态（dispatch→干活→结束），硬撑超长 dispatch 会成为单点故障且时序失真（started_at 须在 dispatch 前落盘）；机械数据已在数据库中，派 LLM 常驻抄库属成本倒挂；append-only + orchestrator 单写者是最简单可靠的并发模型。
- **评估未采纳：OpenCode 插件事件层采集器**（留作未来工程项）——插件可订阅 `session.created / session.idle / tool.execute.after` 等事件实现零 token 常驻记录（来源：opencode.ai/docs/plugins）；前置难题是 run_id↔session 的归属映射与 stage/task 上下文只存在于 dispatch prompt 中，插件事件层无法获知。

## 7. speckit-git：commit = MEMORY（research 结论）

三层结构（两处引用均经来源验证，见 §9）：

```text
<type>(<scope>): <祈使句 summary，目标 ≤50 字符，硬上限 72>

intent(hyperdrive): 让用户从想法一路走到实现且每步带对抗质检
decision(naming): skill id 用连字符不用点号——MCP slug 校验拒点号
rejected(asset-resource): server 加 asset 通道——收益未证，先用 skill resource 复用
constraint(store): 写库必须走 propose→consent→apply 两段式
learned(slug): MCP slug regex 不允许点号，别再试

Confidence: high
Tested: stage-1 script against real and missing session ids
```

- **subject** ＝ 标准 Conventional Commits；**body 行动行** ＝ Contextual Commits 开放规范的五型（`intent / decision / rejected / constraint / learned(scope)`，必填性规则见 skill 正文表格——如 rejected 必须带弃因，防止后续会话重做死路）；**trailers** ＝ Lore protocol 风格（`Confidence: / Tested: / Directive:`），git 原生、无需自定义解析即可机器查询。
- **写入时机**与 hyperdrive 绑定（全局规则 7）：每个阶段 gate 通过一个 commit；高危操作（重派、回退、清理）前后各一个；implement 每任务批次一个。`git show <sha>` 即 agent 的工作报告。
- **召回协议**（记忆读侧）：会话开始 `git log --oneline -15` 扫近期 intent；按类型深潜 `git log --grep 'decision(' --grep 'learned(' -i`；开新工作前先检索相关 rejected/learned。台账管精细过程数据，commit message 管决策与教训记忆，二者互为索引。
- **纪律**：atomic 拆分、一 commit 一 intent；共享分支禁 force-push/改写历史；commit 禁密钥与敏感绝对路径（引用文件只用仓库相对路径）；auto-commit hook（`speckit-git-commit`）产出的 message 同样必须符合 MEMORY 规范——自动化不豁免。
- **分层**：`speckit-git` 管消息内容与纪律层；五个 `speckit-git-*` 扩展命令管机械操作层（初始化/建分支/自动提交/remote 检测/分支校验），两层互不替代。

## 8. 存储与同步

- **权威源**：skills MCP，global scope（project scope 当前禁用，需 `MCP_SKILLS_PROJECT`）。读取用 `skills://skill/global/<name>` resource；任务开始先查 `skills://index`。
- **本地镜像**：本仓库 `skills/` 目录。server 存储与本仓库相互独立，每次 apply 后需手动同步受影响文件（当前已同步 hyperdrive v8、boxer v3、summary v2、precheck v2、upgrade v1；字节级一致性经 MCP resources/read 直连比对验证）。
- **写入协议**：`propose_skill_change` → 向用户完整展示 diff → 同意 → `apply_skill_change`；提案 TTL 24h，skill 被修改后旧提案自动失效。按 skill 执行完任务后必须 `record_skill_run` 并按 policy 决定是否演进（create/update/none）。

## 9. 研究依据（验证记录）

| 结论 | 来源 |
|---|---|
| 五型 typed action lines 是现存开放规范，非本设计发明 | Contextual Commits SPEC — `github.com/berserkdisruptors/contextual-commits`（扩展 Conventional Commits；rejected 行必须说明弃因） |
| commit trailer 层有学术与工程先例 | Lore: Repurposing Git Commit Messages as a Structured Knowledge Protocol for AI Coding Agents — `arxiv.org/abs/2603.15566`（git 原生 trailers、免自定义解析、可查询） |
| subject 行格式 | Conventional Commits v1.0.0 — `conventionalcommits.org` |
| 台账 token 字段对齐业界遥测语义 | OpenTelemetry GenAI semconv — `gen_ai.usage.input_tokens / output_tokens`、`reasoning.output_tokens`、`cache_read.input_tokens`（`open-telemetry/semantic-conventions-genai`） |
| 阶段命令与初始化方式 | Spec Kit 官网 `speckit.org`；本仓库 `.opencode/commands/speckit.*.md` |
| 两层升级模型（CLI self upgrade/--tag/dry-run；项目文件 manifest-aware integration status→upgrade→extension update） | Spec Kit 官方 `docs/upgrade.md`（github/spec-kit main 分支，一手核实） |
| 官方扩展目录共 5 个及版本：git 1.0.11（opt-in）、agent-context 1.0.3、assess 1.0.3、bug 1.0.2、github 1.0.9；社区 catalog 不审计代码 | `extensions/catalog.json` + `extensions/README.md`（SPECKIT_CATALOG_URL） |
| extension CLI 命令集（search/add/remove/list/info/update/--dev） | Spec Kit 官方 `docs/extensions/cli.md` |
| after_tasks/after_implement hook 不触发的上游缺陷已修复——但 hyperdrive 仍显式 dispatch，不依赖 extensions.yml hook | github/spec-kit issue #1701（2026-03-04 修复关闭） |

## 10. 变更记录

- **2026-12-25（第五轮）**：研究 Spec Kit 升级流程与 extensions 用法后，新建 `speckit-upgrade` v1（CLI 与项目文件两层升级、dev 版本防降级特例、社区扩展未读源码不装；建议表 git 必装 / agent-context 建议 / github 可选）；`speckit-precheck` v1→v2（步骤 3 显式挂钩 speckit-upgrade，depends_on 声明）。本仓实际安装 `git` + `agent-context` 两扩展（落盘 `.specify/extensions.yml`、`.specify/extensions/`，新增 6 个 `.opencode/commands/speckit.git.*` / `speckit.agent-context.update.md`）；本地镜像新增 speckit-upgrade.md、同步 speckit-precheck.md。来源见 §9 末四行。
- **2026-12-25（第四轮）**：语言风格补充——不废话、严谨、通俗易懂；`speckit-hyperdrive` v7→v8 将文风三则并入全局规则 9（与规则 8 分工：8 管结论来源，9 管表达方式）。
- **2026-12-25（第三轮）**：用户问「是否可以有常驻 subagent 负责记录所有活动数据」——架构裁决后落地方案 B（`speckit-hyperdrive` v6→v7）：骨架行就地同步写、机械数据 gate/批次边界批量回填（一次 dispatch 一个 metrics subagent 逐 id 查询）、OQ 语义记录必须事发就地写不等批量、收尾判据增加无 `status=running` 残留、接手段落先清尾；否决常驻 LLM 记录器与插件事件采集器两案，理由存档于 §6「台账记录架构裁决」块。
- **2026-12-25（第二轮）**：新增全局要求「不可擅自调整验收条件绕过测试；必须调整时给出充分理由由用户裁决，自动模式下由 `speckit-boxer` 审核」——
  - `speckit-hyperdrive` v5→v6：规则 10（验收纪律：禁止删用例/松断言/跳检查；调整请求记 OQ 台账，常规模式请用户裁决、全自动模式委派 boxer 审核，驳回维持原条件返工并由三振机制兜底）；`origin.category` 新增枚举 `acceptance-relaxation`；规则 3 措辞澄清（终验失败回退仍请示用户，调整审查为唯一指定委派项）；步骤 5 dispatch prompt 加规则 10 指针。
  - `speckit-boxer` v2→v3：step 3 新增「Acceptance Integrity (Gate Cheating)」攻击类——检测删除/跳过/xfail/弱化的验收条件、断言与验证清单（记 confirmed CRITICAL/HIGH）；被委派审核调整请求时严格对照参照物核心理由，不采信仅听起来的合理化借口。
  - 镜像同步；triage/precheck/summary 核查后未动（规则 10 复用三振兜底机制；summary 的 category 聚类自动兼容新枚举）。
- **2026-12-25（第一轮）**：对照重述后的需求核查全部 12 个技能，更新三个——
  - `speckit-hyperdrive` v4→v5：implement「一 task 一 subagent、禁止串行多任务」+ 每 task 独立 runs 行；constitution 改按需注入（含 description 同步）；新增 GATE 裁决契约、git 检查点、证据纪律（禁止幻想自证 + research 佐证）、简体中文沟通基线四条全局规则；depends_on 清理命令层 id 并新增 speckit-git。
  - `speckit-boxer` v1→v2：新增 step 6——作为阶段 validator 被 dispatch 时末行输出 `GATE: PASS / FAIL (<n> blocking)`，confirmed CRITICAL/HIGH → FAIL，仅 MEDIUM/假设性 → PASS 并列「Recorded, non-blocking」留档。
  - `speckit-summary` v1→v2：报告 §2 增加 implement per-task 明细表（Txx、时长、tokens、重派次数），消费 hyperdrive 新的每 task runs 粒度。
  - `speckit-precheck / speckit-triage / speckit-git(+5) / opencode-session-metrics` 核查已合规，未改动；本地镜像同步；本文档改写为最终形态设计记录。
- 2026-12-23～24：技能体系创建与演进（hyperdrive v1–v4、triage v1–v2、boxer/precheck/summary/git 家族 v1）。
