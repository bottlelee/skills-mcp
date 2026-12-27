# 覆盘审计报告 — 003-boxer-hardening（重生成版，含真实 metrics）

> **本文件取代 `retrospective.html` 的效率分析口径。** HTML 版生成于 2026-12-27、tokens 覆盖率 0/80，其 §2 以「轮次＋取消数」代偿；本版基于 metrics 根因修复（opencode-session-metrics v2）后的台账回填（commit `be3339e`，75/80 行有真实 tokens）重算。HTML 保留不改写（历史产物）。
> 数据窗口：2026-12-23 → 2026-12-27 · 台账来源：runs.jsonl(80) / open-questions.jsonl(12) / triage-log.md / hyperdrive-state.md · 口径＝speckit-summary v2 七节。
> 诚实披露：backlog process-obs #1 的根因修复与回填是**用户指示的独立 bookkeeping 操作**（先于本覆盤、单独 commit），本覆盤本身对其产出物只读。

## ① Executive Summary

- **结果**：GATE: PASS——boxer-accept 终验零 blocking，F1–F9 shipped-bytes 闭包；`make test` exit 0（640P/0F/7S，双重独立确认）。
- **规模**：139 commits、src ＋1730/−150（8 files）、62/62 tasks、80 runs（ok 74 / cancelled 5 / halted 1）。
- **真实消耗（本次新增）**：74 unique sessions 计费——input **6.75M** / output **1.20M** / reasoning **2.50M** / cache_read **214.7M**；tokens 覆盖 75/80（5 条未覆盖全部是 cancelled run，session 不落库＝源限制）。
- **返工**：8 个主产物 gate 里 5 次 rework（specify×2、plan×1、tasks×1 ＋终验一次过），全部由 triage 指纹台账消化；全程零三振（峰值 M5/MO1/UV3 各停在 strike=2 后闭环）。
- **OQ**：12 条全自动采纳关闭，零悬置。
- **结论**：设计方向准、执行纪律硬；损耗集中在「语义没钉死」的文字级返工与两次并行策略回退。新增量化视角：implement 占全批 input 的 77%，其中单任务 r032/T031 一个就吃掉 12.5%（见⑥-6）。

## ② 执行效率

### per-stage 聚合（tokens 按 unique session 去重）

| stage | runs | cancel/halt | duration_s（覆盖） | input | output | reasoning | cache_read |
|---|---|---|---|---|---|---|---|
| specify | 3 | 0/0 | 2,901（2） | 103,821 | 36,438 | 48,478 | 2,623,377 |
| boxer-check-specify | 3 | 0/0 | 4,197（3） | 155,341 | 20,588 | 70,410 | 976,243 |
| triage | 6 | 0/0 | 8,347（6） | 398,184 | 70,575 | 136,951 | 4,655,464 |
| plan | 2 | 0/0 | 6,956（2） | 220,821 | 65,418 | 98,786 | 7,194,703 |
| boxer-check-plan | 2 | 0/0 | 4,099（2） | 183,704 | 23,922 | 81,393 | 2,718,813 |
| tasks | 2 | 0/0 | 6,314（2） | 196,879 | 49,592 | 100,777 | 3,842,077 |
| boxer-check-tasks | 2 | 0/0 | 3,862（2） | 167,392 | 23,743 | 73,232 | 1,930,385 |
| implement | 59 | 5/1 | 15,923（6） | 5,225,538 | 897,639 | 1,865,268 | 188,362,647 |
| boxer-accept | 1 | 0/0 | 0（0） | 99,391 | 15,789 | 27,135 | 2,385,786 |
| **TOTAL** | **80** | 5/1 | **52,599（25/80）** | **6,751,071** | **1,203,704** | **2,502,430** | **214,689,495** |

**覆盖率声明**：tokens 75/80 行（94%；未覆盖＝cancelled×5，session 不落库，token 损耗不可回收——wall-clock 损耗见状态列）。duration_s 仅 25/80（编排器实收口径），时长分析继续以轮次/取消数为准。r050/r051 共享一个 session（halt→ok 续跑），全表只计费一次。

### 最长板分析（implement，77% input）

- **占比**：59 runs / input 5.23M——是第二大户 triage(398K) 的 13 倍。
- **可避免损耗×2**：①r021 单体 agent 模式取消后重建 per-task 纪律（换来后续零失败串行链）；②W1「并行度 3」被用户回调、三棒 cancelled——两次回退教训均已固化进 state 台账 Parallel Policy 节。
- **新发现的 token 异常点**：r032/T031 单任务 input 841,669＝全批 12.5%（byte-fidelity fixture 校验收割）；次高 r072/T059 257K、r050/051(T044) 258K。详见⑥-6。
- **v11 verifier 开销量化**：10 个 `-verify` run 平均 ~28K in+out/run ≈ 典型 task run（~130K）的两成——「任务不 commit＋独立复跑落账」的流程税可接受且有据可查。

### implement per-task 明细

| run | task | round | status | duration_s | input | output | 备注 |
|---|---|---|---|---|---|---|---|
| r021 | — | r1 | cancelled | — | null | null | session 未落库（源限制） |
| r022 | T021 | r1 | ok | — | 67,582 | 12,495 |  |
| r023 | T022 | r1 | ok | — | 122,967 | 29,880 |  |
| r024 | T023 | r1 | ok | — | 71,509 | 7,004 |  |
| r025 | T024 | r1 | ok | — | 99,655 | 14,388 |  |
| r026 | T025 | r1 | ok | — | 72,847 | 28,596 |  |
| r027 | T026 | r1 | ok | — | 90,086 | 12,682 |  |
| r028 | T027 | r1 | ok | 4,981 | 107,324 | 16,652 |  |
| r029 | T028 | r1 | ok | 2,094 | 92,720 | 10,576 |  |
| r030 | T029 | r1 | ok | 2,212 | 61,549 | 19,966 |  |
| r031 | T030 | r1 | ok | 700 | 30,814 | 4,934 |  |
| r032 | T031 | r1 | ok | — | 841,669 | 41,459 |  |
| r033 | T032 | r1 | cancelled | — | null | null | session 未落库（源限制）；该 task 第 2 次派发 |
| r034 | T038 | r1 | cancelled | — | null | null | session 未落库（源限制）；该 task 第 2 次派发 |
| r035 | T046 | r1 | cancelled | — | null | null | session 未落库（源限制）；该 task 第 2 次派发 |
| r036 | T032 | r2 | ok | — | 115,550 | 34,969 | 该 task 第 2 次派发 |
| r037 | T034 | r1 | ok | 4,576 | 163,903 | 19,435 | 该 task 第 2 次派发 |
| r038 | T034+routed-fix | r1 | ok | 1,360 | 51,793 | 5,391 | 该 task 第 2 次派发 |
| r039 | T033 | r1 | ok | — | 90,323 | 28,849 |  |
| r040 | T035 | r1 | ok | — | 85,991 | 14,322 |  |
| r041 | T036 | r1 | ok | — | 46,031 | 10,771 |  |
| r042 | T037 | r1 | ok | — | 145,238 | 33,889 |  |
| r043 | T038 | r2 | ok | — | 104,889 | 23,765 | 该 task 第 2 次派发 |
| r044 | T039 | r1 | ok | — | 125,758 | 31,040 |  |
| r045 | T040 | r1 | ok | — | 129,269 | 33,909 |  |
| r046 | T041 | r1 | cancelled | — | null | null | session 未落库（源限制）；该 task 第 2 次派发 |
| r047 | T041 | r2 | ok | — | 171,893 | 42,682 | 该 task 第 2 次派发 |
| r048 | T042 | r1 | ok | — | 138,352 | 34,637 |  |
| r049 | T043 | r1 | ok | — | 100,813 | 21,058 |  |
| r050 | T044 | r1 | halted | — | 258,519 | 32,157 | 该 task 第 2 次派发 |
| r051 | T044+OQ-012 | r1 | ok | — | 258,519 | 32,157 | 该 task 第 2 次派发；与 r050 共享 session，聚合只计一次 |
| r052 | T045 | r1 | ok | — | 98,776 | 16,911 |  |
| r053 | T046 | r2 | ok | — | 127,883 | 29,361 | 该 task 第 2 次派发 |
| r054 | T047 | r1 | ok | — | 81,239 | 19,446 |  |
| r055 | T048 | r1 | ok | — | 99,296 | 13,151 |  |
| r056 | T049 | r1 | ok | — | 110,417 | 13,921 |  |
| r057 | T050 | r1 | ok | — | 85,939 | 23,227 |  |
| r058 | T051 | r1 | ok | — | 118,672 | 17,562 |  |
| r059 | T052 | r1 | ok | — | 54,195 | 14,101 |  |
| r060 | T053 | r1 | ok | — | 106,145 | 15,158 | 该 task 第 2 次派发 |
| r061 | T053-verify | r1 | ok | — | 36,529 | 3,266 | 该 task 第 2 次派发 |
| r062 | T054 | r1 | ok | — | 67,690 | 22,709 | 该 task 第 2 次派发 |
| r063 | T054-verify | r1 | ok | — | 18,071 | 4,198 | 该 task 第 2 次派发 |
| r064 | T055 | r1 | ok | — | 58,433 | 15,538 | 该 task 第 2 次派发 |
| r065 | T055-verify | r1 | ok | — | 19,064 | 3,007 | 该 task 第 2 次派发 |
| r066 | T056 | r1 | ok | — | 42,661 | 9,740 | 该 task 第 2 次派发 |
| r067 | T056-verify | r1 | ok | — | 20,116 | 3,484 | 该 task 第 2 次派发 |
| r068 | T057 | r1 | ok | — | 67,195 | 10,486 | 该 task 第 2 次派发 |
| r069 | T057-verify | r1 | ok | — | 19,966 | 2,581 | 该 task 第 2 次派发 |
| r070 | T058 | r1 | ok | — | 82,809 | 22,436 | 该 task 第 2 次派发 |
| r071 | T058-verify | r1 | ok | — | 25,755 | 4,036 | 该 task 第 2 次派发 |
| r072 | T059 | r1 | ok | — | 257,100 | 17,738 | 该 task 第 2 次派发 |
| r073 | T059-verify | r1 | ok | — | 26,711 | 2,920 | 该 task 第 2 次派发 |
| r074 | T060 | r1 | ok | — | 65,450 | 14,304 | 该 task 第 2 次派发 |
| r075 | T060-verify | r1 | ok | — | 32,260 | 7,386 | 该 task 第 2 次派发 |
| r076 | T061 | r1 | ok | — | 38,180 | 12,447 | 该 task 第 2 次派发 |
| r077 | T061-verify | r1 | ok | — | 18,321 | 3,951 | 该 task 第 2 次派发 |
| r078 | T062 | r1 | ok | — | 29,685 | 6,722 | 该 task 第 2 次派发 |
| r079 | T062-verify | r1 | ok | — | 29,936 | 2,346 | 该 task 第 2 次派发 |

## ③ Open Questions 分析

样本量 12≥3，聚类断言成立；关闭方式 12/12 hyperdrive-auto、全部带 provenance、零悬置。

| category | 条数 | OQ | 根因模式 → prompt 改进（可直接粘用） |
|---|---|---|---|
| tech-choice | 5 | OQ-003/004/006/009/010 | specify 输入给了「做什么」但没给「边界语义钉死到什么程度」。改进落点＝hyperdrive 技能层补充条款（官方命令文件只读）：orchestrator 派发 specify 时注入默认契约——「每条 FR 必须同时给出：拒绝类错误码、双 backend 行为、以及至少一个负样本；缺一项即在 Assumptions 显式声明缺失并转为 OQ」。 |
| requirement-gap | 4 | OQ-001/005/007/008 | 同上契约覆盖（拒绝路径与迁移语义在 specify 期就钉死）。 |
| missing-default | 2 | OQ-002/011 | 新旋钮/量测口径无缺省约定。改进：plan 模板加「每个新增 env knob 必须带默认值＋=0/=off 的精确语义」检查行。 |
| acceptance-adjustment | 1 | OQ-012（T044 HALT 裁决） | 规则 10 委派通道按设计工作，无需改 prompt——记录为正面样本。 |

上述改进文本已推送 ontology（⑦，lesson ×2 promoted），供跨 feature 复用。

## ④ Plan 设计准确度

**结论：方向准、精度欠**（证据均可在 triage-log 溯源）：

- plan r1 的 boxer FAIL 8 条 finding（FP-P1~P8，4M+4L）被 triage r4 定性为「全部修復＝文字層 patch，不需設計重做」——patches A–H 逐字落地、D-决策骨架零推翻、r2 gate 8/8 CLOSED 零 recurrence。「设计准确度高、语义钉死度中」的最硬证据。
- 返工来源分布（六轮 triage 可数）：specify 层≈9+ 项、plan 层 8 条、tasks 层 2 条——过半损耗在「上游文字没把下游语义写死」的缝上，而非架构判断错误。
- tasks 溯源链零缺口：Coverage Ledger C-0~C-12 双向对賬 tasks-r1 即清零；r2 63-cell 逐 cell「零 orphan 零虚锚」。追溯链不是损耗源。

## ⑤ 质量与遗留

- **Strike 史**：全程零三振。M5/MO1/UV3 三条指纹各 strike=2、于 specify-r3 gate CLOSED（复烧自证成立）；R3-F01 新指纹挂「fail-silent on corrupted input」家族旗标后闭环未复发。
- **验收结论**：boxer-accept GATE: PASS——F1–F9 shipped-bytes 闭包＋fresh container spot re-run 62P/0F；SC 映射抽查无幻影；probe round 零残留有结构性证明；constitution 六条清扫通过。
- **遗留状态更新（相对 HTML 版）**：backlog process-obs #1（metrics 缺口）已 **RESOLVED 2026-12-28**——根因＝OpenCode session→session_v2 存储迁移，skill v1 查废表全批 not_found；修复＝opencode-session-metrics v2（schema 自发现＋自诊断输出）＋台账回填 75/80。其余 backlog 项（①–⑩ 中未动者、process-obs #2/#3）维持 registered-as-open，无 hidden blocker。
- **已知数据债（更新）**：镜像 COPY set 缺 docs/ 的恒定 skip（backlog ⑥）；duration_s 覆盖 25/80（编排器口径固有）。

## ⑥ Action Items

路由规则不变（用户裁定 2026-12-27）：prompt/流程改进一律落技能层（MCP propose→consent→apply），官方 speckit 文件只读。

| # | 建议 | owner | 预期效果 | 可验证判据 | 状态 |
|---|---|---|---|---|---|
| 1 | 修复 metrics 回填链路 | opencode-session-metrics skill（已 v2）＋ hyperdrive 规则 5 | 覆盖率回升、缺口有名 | 修复后第一次批量回填成功 **且** state/backlog 有根因记录 | ✅ **DONE 2026-12-28**：75/80 回填（be3339e）；根因＋处置入 backlog obs#1 RESOLVED；cancelled×5 定性为源限制 |
| 2 | `make test` 去掉一层 `-q`（或加 `-ra`），gate 永远打印 summary 行 | 本仓 Makefile（backlog process-obs #2） | gate verdict 不再依赖进度字符普查兜底 | make test 输出尾部含 "N passed, M skipped" | open |
| 3 | specify 派发注入「FR 三件套」契约（③改写文本） | global/speckit-hyperdrive dispatch 条款（propose→apply；改进文本已存 ontology l1b） | tech-choice＋requirement-gap OQ 占比下降 | 下一 feature 同类 OQ ≤ 本批一半，或缺口在 Assumptions 显式声明 | open |
| 4 | SC-002 standing-rule-1 范围澄清（acceptance-reversal vs collateral repairs） | 下批 tasks/contract 措辞（backlog process-obs #3） | 台账口径与实践一致 | 新 register 文本＋grep 无越界登记 | open |
| 5 | 并行纪律固化为默认：src-modifying 一律串行独占；测试类仅 disjoint＋unique tag 时可并行 | global/speckit-hyperdrive（规则补充；教训已存 ontology l2b） | W1 式整批 cancelled 不重演 | 下批 state Parallel Policy 无「回调/回退」记录，或仅用户明示时启用 | open |
| 6 | **（新）** token 黑洞防御：byte-fidelity fixture 校验收割类 task 的 dispatch prompt 带上下文预算（分片读、禁止全文件反复重读）；r032/T031 input 841K＝全批 12.5% 为实证基线 | global/speckit-hyperdrive dispatch 条款 | implement 长尾削峰 | 下一 feature 台账无单 implement run input >500K，或有显式预算声明记录其超限 | open |
| 7 | **（新）** speckit-summary 自身文档漂移微修：陷阱节仍引用旧脚本名「stage-1」（已更名「查询会话指标」）；§4 可补记本次实测的 ontology-mcp 服务端语义（一 batchId 一记录、tag 须用可解析 IRI——prefLabel 为空时裸标签会被 label-resolution gate 拒绝） | global/speckit-summary（propose→apply） | 下次覆盤不再踩同样的 gate 拒绝与命名困惑 | skill 版本 +1，两处文本落地 | ✅ **DONE 2026-12-28**：v3 applied（prop-20261227-182603-0e263e59e50f；首版含单字漂移已作废重发，逆变换证明零非计划变更），repo 镜像同步 @ 37e8fc2 |

## ⑦ Ontology 推送记录

**已执行**（batchId=`hyperdrive-003-retro-20261228-*`，sourceRefs 仅 feature-dir 相对路径）：5 条 queued → `review_promote` **全部 succeeded**——lesson×4（FR 三件套契约 l1b / 并行纪律 l2b / schema-drift 自发现模式 l3 / patch-vs-redesign 归因 l4b）＋ task_trace×1（效率数据点 t1）。

诚实历史链（immutable，留档不改写）：
- `hyperdrive-003-boxer-hardening-retro-20261228`：batch_id_conflict——该 id 在凭据命名空间下已绑定不同内容，未写入任何记录；
- `…-r2` / `…-l1` / `…-l2` / `…-l4`：被 `label-resolution` gate **rejected**——自造标签（prompt-engineering 等）与裸连字符标签均无法解析（目录 prefLabel 为空，须传完整 IRI）；同批 `observability` 可解析故 l3/t1 一次通过；
- 终版 `-l1b/-l2b/-l4b` 以 practice-areas 完整 IRI 作 tag 后全部 queued→promoted。此过程已作为「服务端语义未文档化」教训记入⑥-7。

---
报告生成：2026-12-28 · 生成流程＝speckit-summary v2 七节口径（只读分析；本文件为唯一新增产物）· metrics 数据源＝session_v2（opencode-session-metrics v2，source_table 可溯）。
