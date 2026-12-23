我们需要设计一个自动化开发工作流技能 `speckit-hyperdrive`，存入 skills MCP，同时本地也保留一份。

# 基线

- 它是一个 orchestrator 的角色，它不参与任何 inline 操作。
- 它是基于 https://speckit.org/ 做增强的。
- 它结合里来自 skills MCP 的 `boxer` 技能。

# 前置检查

- 检查代码仓库是否是 git 管理，如果不是就引导用户做 git 初始化
- 检查 README.md/AGENTS.md 是否存在，没有就引导用户创建，可以是空文件，后续自动填充。
- 检查是否已做了 speckit 初始化，没有就引导用户创建。并且根据目录的最后更新时间，每个 15 天引导用户进行版本升级。
- 检查是否有 consititution.md，没有就执行 `speckit-consitution`

以上是一个独立的 sub-skill，命名为 `speckit-precheck`, 任何一条前置条件不成立，则自动载入并执行。

# 工作流

在接收用户的输入后

- 执行 `speckit-specify`， 执行 `boxer` 对产出物 `spec.md` 做验证，验证不通过的，使用 `speckit-clarify` 进行修正
- specify 通过后，执行 `speckit-plan`, 对产出物 `plan.md` 执行 `boxer` 验证，严格遵循 `spec.md`, 不通过的就重新修正
- plan 通过后，执行 `speckit-tasks`, 同样要对产出物做 `boxer` 校验，参照物是 `plan.md`
- tasks 通过后，执行 `speckit-implement`， 所有任务完成后， `boxer` 做验收，不合格的内容，要做裁决，决定需要回到哪一步来执行。

注：另外建一个 `speckit-triage` 负责 `boxer` 的结果裁决。

# 全局要求

- 每个任务都 dispatch 给 subagent 执行，`consititution.md` 必须注入。
- 默认每次只启动一个 subagent，除非用户有指定最大并行数。
- 如果用户给出 `HYPERDRIVE/HYPERDRIVE ON` 魔法词，则进入全自动模式，所有 open questions 都接受建议项
- 用户可以用 `HYPERDRIVE OFF` 来退出自动模式
- 默认是 `HYPERDRIVE OFF`
- 如果某个 boxer finding 重复出现 3 次，则“三振出局”，列为遗留问题，中止自动推进，申请用户裁决。

# 审计覆盘

- speckit-hyperdrive 需要记录 spcify/plan/tasks/implement 过程的每一个 subagent 的开始和结束时间，对应的工作内容锚点,消耗的 tokens 数量，
- speckit-hyperdrive 需要记录每个 open question 的起因，作为 prompt 优化的参考。你设计一个文件名和内容格式。
- 新增一个 `speckit-summary`, 用于整个 feature 完成后，做覆盘审计。主要目标是如何优化提示词来减少 OQ 的产生，评估 tasks 执行效率，plan 的设计准确度等，要形成有参考价值的内容。你设计一个文件名和内容格式。
- 如果有接入 `ontology-mcp`, 将覆盘报告中有助于提升 agent 效率和准确率的内容，推送到 ontology.

以上的本地产物都输出到同一个 feature 目录下。你设计对应的文件名和内容格式。

以上要求需要做 research 来确定最佳的设计

# speckit-git

- 专注于 git workflow 的关联技能
- commit 内容严格按照通用的 agent memory 格式编写，作为 MEMORY 持久化的方式
- 任何跟 git 流程相关的最佳实践内容

以上要求需要做 research 来确定