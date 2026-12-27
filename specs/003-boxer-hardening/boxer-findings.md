# Boxer 审查报告（需求源证据）— mcp-skills server

来源：本 session speckit-boxer 对抗审查（2026-12-23），PoC 脚本 `/tmp/opencode/boxer-poc.py`（可重复执行，F1/F2/F4*/F5 已实跑确认；*F4 为代理论证）。
用户指令：「HYPERDRIVE ON fix all your findings」— F1–F9 全部纳入本 feature 范围。

Threat model：半信任 agent（可能被注入/有 bug）经 MCP 表面发起 adversarial propose/apply 时序；存储位于 operator 控制的 FS/SQLite。不假设 OS 级恶意用户。

---

## F1 [MEDIUM] apply-delete 跳过依赖重验（DEPENDENCY_REQUIRED TOCTOU）— PoC 已证
- Target: `src/mcp_skills/service.py` `_do_apply()` ACTION_DELETE 分支（L735–747）；对照 `_propose_delete()` L461–471。依赖检查只在 propose 时做，apply 只验 base_sha256。`force` 旗标未存入 proposal extra。
- Trigger: propose delete b-skill（当时无 dependents）→ pending 期间 apply create c-skill(depends_on:[b-skill]) → apply delete → ok=True、零警告、c-skill 挂 dangling 依赖。
- Blast radius: 违反 constitution Principle VI 无条件措辞；用户从未同意切断依赖；删除保护不可信（有 archive 可 restore，无永久数据损失）。
- Remediation: `_do_apply` DELETE 分支在 lock+transaction 内重跑 `_dependents_of(scope, skill_id)`；非空且 proposal 未记录 force → raise DEPENDENCY_REQUIRED。propose(force=true) 时把 `force: true` 写入 proposal extra，apply 端据此放行（并确认 dependent_updates 已生成）。

## F2 [MEDIUM] depends_on 条目不验存在性 — PoC 已证
- Target: `src/mcp_skills/store/skill.py::parse_depends_on_value` L144–167 只验 slug 格式；service 各 propose 路径无 existence check。
- Trigger: create g-skill with depends_on:["typo-ed-nonexistent-id"] → accepted+applied。此后删除真实目标时 `_dependents_of` 匹配不到 typo，保护静默漏报。
- Blast radius: 依赖图沦为建议性注释；与 F1 叠加使删除保护端到端失效。
- Remediation: propose(create/update) 时对每个 dep id 验存在（不存在 → VALIDATION_ERROR，或显式 `allow_dangling` + warning）；apply 时复验（防 TOCTOU）。

## F3 [MEDIUM] 过期 pending proposals 永不 GC + proposal 数无上限 — 代理论证（两 backend 同病）
- Target: `store/local.py::gc_expired_proposals` L510 无条件跳过 status=pending；`store/sqlite.py` L497–501 只删非 pending。GC 唯一触发点是 apply 成功后的 `_gc_best_effort()`（service.py L676）。
- Trigger: client 连续 propose（每笔 ≤50KB content + diff）从不 apply → 存储单调膨胀；lazy expiry 不改 storage status，abandoned pending 永生。
- Blast radius: 慢速 disk-exhaustion DoS；list_proposals/index 生成随量变慢。
- Remediation: GC 增加「pending AND expires < now − grace(TTL+7d)」→ 标记 expired 并纳入 keep_days 淘汰；新增 pending-per-scope 上限 knob（撞顶回 CAP_REACHED 同类错误）。

## F4 [MEDIUM] audit/proposal 保留策略与 constitution「永久保留」矛盾 + GC 丢行窗口 — 代理论证
- Target: `config.py` L110 audit_keep_days 默认 30 → 两 backend gc_expired_audit 默认剪 audit；proposal_keep_days=14 剪终态提案。矛盾方：service.py L33/L96 注释自称 "never pruned"；constitution Principle II「permanently retained proposal reason + diff … fully recorded」。另 local gc rewrite 窗口内无锁并发 append_audit 丢行（docstring 自认）。
- Blast radius: 默认部署 14/30 天后审计证据蒸发；合规抽查能力静默萎缩；文档信任破产。
- Remediation（HYPERDRIVE ON 自动采纳建议项：代码对齐 constitution，不动 constitution 文本）: `audit_keep_days` 与 `proposal_keep_days` 默认改 0（unlimited，GC knob 保留给 operator 显式选择）；service.py/local.py 相关注释同步修正为「受 retention knob 控制」；gc_expired_audit 丢行窗口在 docstring + design docs 明示 accepted loss（或让 append 路径在 gc 期间取 scope lock——实现时评估 deadlock 风险后择一）。

## F5 [MEDIUM] local backend 无事务语义：apply 失败仍摧毁 sibling proposals — PoC 已证
- Target: `service.py::apply` L666–674 `_invalidate_siblings()` 在 `_do_apply()` 之前立即落盘；local transaction() 为 no-op，异常零回滚（sqlite 靠 BEGIN IMMEDIATE roll back ✓）。
- Trigger: 同 skill 两笔 pending update（u1,u2）→ base sha 失效 → apply(u1) raise PROPOSAL_STALE → u1 仍 pending 但 u2 已被标 invalidated（用户另一份待审提案蒸发）。
- Blast radius: local（默认 backend）任何 apply 失败误伤同 skill 其他 pending；跨 backend parity 破损。
- Remediation: sibling invalidation 延后到 `_do_apply` 成功后、与 set_proposal_status(applied) 同批提交（进程内两阶段：缓冲 status 变更，全部成功再落盘）；对 sqlite 行为不变（txn 内原子）。

## F6 [LOW] restore 信任 archive fm.name + 不写 history 行 — PoC 已证（需带外篡改前提）
- Target: `store/local.py::restore_skill` L439–443 skill_id 取自 fm.name 而非 key slug；L482+ 无存在性重验直接覆盖写入；restore 后不 append 新版本 history 行（sqlite L457–462 有写）→ local rollback ver_map 缺刚 restore 的版本（VERSION_NOT_FOUND vs versions/vN.md 实际存在的矛盾）。
- Trigger: archive 内 name 被改为 f-skill → propose(restore,"e-skill") → apply 后 f-skill v1 被 e 旧内容静默覆盖；返回值 skill_id='f-skill' 与 proposal 身份不一致。
- Blast radius: 篡改前提下任意 active skill 覆盖；正常路径下 rollback 索引不一致困惑；backend parity 破损。MCP API 表面不可直达（archive 由 server canonical 写入）。
- Remediation: restore_skill 断言 fm.name == key.split("__")[0]（不符 → raise）；lock/txn 内重验目标存在性；local 补写 restored-version history 行对齐 sqlite；_meta.json 加 content sha256 并在 restore 时验证。

## F7 [LOW] secret scanning 覆盖缺口 — 代理论证
- Target: `store/skill.py` SECRET_RE L29–46：无 JWT（eyJ…）、无 AWS Secret Access Key（40-char，仅有 AKIA id）、无泛型 token/secret/credential 赋值。另 split_markdown YAML 解析失败时 fm={} 静默降级（L97–98），该块文本脱离扫描面（目前被 name-required 验证挡住，属纵深防御缺口）。
- Blast radius: 常见泄露格式零 warning 入库；两段式人工 review 成唯一防线。
- Remediation: SECRET_RE 补 `eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}`（JWT）、AWS secret 上下文配对、泛型 `(?:token|secret|credential)[a-z_]*\s*[=:]\s*['\"]?[A-Za-z0-9/+=]{16,}`；YAML parse 失败时把原始 frontmatter 块文本一并喂 scan_secrets。注意误报控制：新 pattern 需配 negative fixtures 测试。

## F8 [LOW] HTTP 部署面：默认 bind 0.0.0.0 + 单一共享 token、apply 同意纯 client 端约定 — 架构级
- Target: `web.py::run_http` L163 host 默认 "0.0.0.0"（main() 未暴露参数）；audit session/reason 全 caller 自报可伪造；server 无法区分「用户同意后的 apply」与直接调用（constitution Principle II 自认 enforcement 在 client side）。
- Blast radius: HTTP 多 agent 场景下治理核心假设不可验证。
- Remediation（HYPERDRIVE ON 自动采纳最小一致范围）: run_http/main 默认 bind 127.0.0.1，显式 `MCP_SKILLS_HTTP_HOST` 才对外；per-proposal apply token 属大改造不入本批——在 README/design docs 明示「apply 同意为 client 端约定 + token 共享无 per-client 归因」限制。

## F9 [LOW] required-param sentinel `...` 泄漏进 service + INTERNAL_ERROR 带内部细节 — 代理论证
- Target: `server.py::_register_tool/_register_write_tool`：param_spec `(...)` 必填哨兵经 defaults.get(k) 把 Ellipsis 当值传入（漏传/显式 null → `INVALID_SCOPE: unknown scope Ellipsis` 类困惑错误）；_wrap L87 回传 `type(e).__name__: e`。
- Blast radius: 错误质量 + 轻微信息泄露，无直接安全后果。
- Remediation: dynamic() 对 required 缺参 raise VALIDATION_ERROR("missing required parameter: X")（Ellipsis 不进 service）；INTERNAL_ERROR 保留简短类型名但截断/泛化消息细节，完整 traceback 进 server log。

---

## 已验证 defenses（回归保护，勿破坏）
_safe_child 路径守卫；index/history `_cell` escaping；HTTP fail-closed auth + compare_digest；sqlite BEGIN IMMEDIATE 单事务 apply + WAL/busy_timeout；proposal id uuid4；metadata 2KB caps；py3.14 difflib shim。

## 验收门槛（constitution Principle I）
容器测试门：`make test`（build image + 容器内 pytest，含真实 uvicorn + /mcp + /sse e2e）全绿 = 交付判定。新增行为须配 tests/（unit/integration/e2e 按现状分层）。
