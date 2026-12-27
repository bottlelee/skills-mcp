# Hyperdrive State — 003-boxer-hardening

- mode: HYPERDRIVE ON（全自动；三振出局与 boxer-accept 终验仍停请用户）
- branch: 003-boxer-hardening（自 master@3d08a5f+33b5a85 切出）
- current_stage: **⏸ FEATURE COMPLETE — boxer-accept GATE: PASS（r080），收尾三件已做——等待用户 acceptance verdict / merge decision**
- 62/62 tasks `[x]`；137 commits（f31bddd~1..HEAD）；src ＋1730/−150 ×8 files；最终 gate＝`make test` exit 0＋summary-form **640P/0F/7S** @ 2bf8914（双重独立确认）。
- boxer-accept（r080）：零 blocking；F1–F9 shipped-bytes 闭包＋fresh container spot re-run 62P/0F；M5/MO1/UV3 clean、三振未触发；constitution sweep clean；follow-up queue 十项全部 accepted-as-registered（无 hidden blocker）。
- record_skill_run(success) 已记（global/speckit-hyperdrive）；runs.jsonl 80 行零 running 残留；open-questions 12 行全 resolved；triage-log 97.7KB。
- **新登记 follow-up ⑩**：dead-code `_dependents_of`（service.py L892–918）M5-shaped 容错语义＋错误 doc pointer——下一批删除或修引用＋考虑 guard test。
- **Follow-up backlog 已落盘**：`specs/FOLLOWUP-BACKLOG.md`（①–⑩＋process observations×3＋unverified×2，逐项 boxer r080 判決快照；用户指示只整理不开管道，启动时 HYPERDRIVE ON）。
- **Follow-up queue 增补**：⑨spec.md L245 SC-001 header tag "[F1–F7]" vs 正文 "ALL 9" 不一致（T057 routed，cosmetic、boxer-accept 前 adjudication）。
- **Follow-up batch carry-overs 新增**：⑦`docs/project-intro.html:610` 残留「端点 `0.0.0.0:9527`」旧声称（T053 routed，超边界未动）；⑧`make run` HOST-forwarding 有意不做（空值陷阱，record+注释已给 workaround——采纳现状即可）。
- **Skill v10**：用户中途 reword 规则 9（「通俗易懂大白话」，e00bd8d）——纯文风修订，编排行为零变化；本报告口径已按新版执行。
- **Skill v11＝規則 12 完成判定契約（2026-12-27 reload）**：(a) 證據契約——報告附命令原文＋關鍵輸出行＋行號錨點，RED-first 必附改動前失敗證據；(b) orchestrator 逐任務機械核驗（grep/md5），不合格重派 round+1；(c) **批次級獨立復跑**——implement 每批 commit 前 dispatch verifier subagent 實跑全部相關測試，綠了才寫 status=ok＋落 commit，紅了不 commit 帶 findings 重派；「自報完成但復驗失敗」按批次向 triage 登録指紋、第三次三振。
- **Per-task flow v11（T053 起生效）**：task agent 實作＋record 但**不 commit**（留工作樹）→ orchestrator 機械核驗 → verifier subagent 容器實跑 scoped＋全量對賬，綠⇒verifier 落 commit（stage only task paths、post-commit rebuild 核驗）⇒r 行 close ok；紅⇒不 commit、findings 重派 round+1。**追溯口徑**：T050–T052 驗證基礎＝task-agent 容器證據＋orchestrator commit 核驗（v11 前 dispatched）；首次 v11 全流程獨立復跑隨 T053 verifier 落地（全量對賬即覆蓋三棒的 HEAD lineage）。
- **T053 running agent 已發規則 12 增補指令**（禁 commit、證據契約追加）；若其增補前已 commit，回報 hash 並轉人工裁決。
- **Skill v9 reload（2026-12-27）**：规则 11 工作目录纪律生效——scratch 一律 `<workdir>/.tmp`（已 gitignore），T052 起 prompt 内置；T051 以增补指令追认合规。
- **Metrics 回填异常**：r057+r058 批量查询双双 `session_not_found`（subagent 会话不在本地 opencode.db）→ 按规则 5 记 null＋notes，不阻塞；后续批次回填若同样失败沿用此处置，收尾前统一核销。

## Parallel Policy 变更记录
- **v2（并行度 3）已被用户回调**：W1（T032∥T038∥T046）按 v2 规则完成并 close-gate 后，**恢复串行 queue depth 1**——后续 task 逐一派发直至 T062。
- 串行恢复后的简化：tasks.md 回归 agent 直改直commit（checkbox+record sub-bullet，单写者天然成立）；容器 tag/全量对賬回归标准 per-task 模板（agent scoped＋收尾全量）。v2 期间产生的三份 record（/tmp/opencode/t03{2,8}-record.md、t046-record.md）仍由 orchestrator close-gate 时机械转录（W1 agents 未触 tasks.md）。
- 依赖序不变：close-gate 后 T034 解锁（T031✓+T032✓）先行；后续按 hard-deps/RED-first 链线性排程。

## Parallel Policy v2 原文（存档——W1 适用规则）
1. **测试类 task**：≤3 并行；批内 pairwise-disjoint 新文件；仅 scoped 容器验证（unique tag `mcp-skills-tXXX`、禁 `make` target——IMAGE 名硬编码会撞 tag＋context）、禁全量跑；orchestrator wave-close 统一对賬归因。
2. **Src-modifying task**：独占串行（shared worktree＋build context 会把 in-flight src 编辑泄漏进并发 agent 的镜像证据——mid-edit 污染不可接受）。solo slot 排程按依赖链插入。
3. **tasks.md 单写者**：并行批内禁 edit/commit（读改写竞态互 clobber）；agent record → `/tmp/opencode/tXXX-record.md`＋回报附逐字文本，orchestrator wave-close 串行机械转录入 tasks.md（内容作者仍为 agent）。
4. Git：只 stage own paths、index.lock 重试、禁 `git add -A`/commit -a；tests/conftest.py 及既有共享测试档批内禁改（fixture 需自置模块内）；src 本 wave 全禁改——需要则 HALT route。
5. Wave 排程草图：W1=T032∥T038∥T046 → close-gate → solo T034（T031✓+T032 解锁）→ W2 种子波（T033/T039/T047 或按解锁收益调序）→ …；US5 五种子→T043→T044→T045、US6 T048→T049、US7 T052→T053（flips T051）、US8 T055→T056 全部 solo；polish（T057/T059/T060 audits＋T037 after T036）按序；T058 probe 轮＝绝对 solo（mutation never committed）；T062 final gate 收尾。

## 暂停点状态（等待用户指示）
- **checkbox**：31/62 [x]。近期 per-task commits：4a092b5(T027)→7a441b1(T028)→01ca4a3(T029, US3 checkpoint gate 全绿)→909539f(T030 pin)→0deab68(T031)。
- **gate 中间态**：in-container 全量＝385P/**8F**(T031 designed-reds ×両 backend，归因 T034 未实作——HEAD 无 cap logic)/4S；基线轨迹 …→385(T029 US3 checkpoint 全绿)→+8F。
- **open follow-ups**：①image COPY-set gap（T022）留 batch；②T029 comment-drift ×2（base.py L206–211／service.py L979–985）route docs-sweep slot；③**新（T031 routed）**：expired-marked-unpruned quota-release levers asymmetry——discard 拒 non-pending＋GC 仅 positive keep_days ⇒ default retention 0 下占额度 expired records 无 release lever；Edge L150 framing may cover by design→US4 batch/T033–T035 adjudication。
- **未变**：boxer-accept 终验强制停点＋`GATE:` 末行格式要求（规则 6）；三振线无触发；strike 台账不变。
- rounds: {specify: 3, boxer-check-specify: 3, clarify: 0, plan: 2, boxer-check-plan: 2, tasks: 2, boxer-check-tasks: 2, implement: 43, boxer-accept: 0}

## 暂停点状态（等待用户指示）
- **checkbox**：T001–T026 ＝ 26/62 [x]。per-task commits：a95c96b→…→ffa6fef(T021)→c4e39fe(T022)→4b7df23(T023)→30edca9+8d18a2a(T024+addendum)→a7e36ec(T025)→548c1ee(T026)。
- **gate 中间态**：in-container 全量＝374P/**3F**(designed-reds ×local legs，归因 T028/T029)/4S——零回归；基线轨迹 249→271→355→365(T024 全绿)→369(T025)→374+3F。
- **open follow-ups**：①image COPY-set gap（docs/ 不在镜像，T022 routed）留 follow-up batch；②T028 dispatch 时注入 WIP stash `/tmp/opencode/wip-r021/full-wip.patch`（被取消 agent 的 service.py/local.py US3 部分实作参考）。
- **未变**：boxer-accept 终验仍是强制停点；三振线无触发；strike 台账不变。

## Implement per-task policy（r021 cancelled 后的新纪律）
- r021（单体 agent）cancelled：T001–T020 三段 commits 保留（a95c96b/89e6d47/8f37e07，含容器门证据）；US3 WIP 存 /tmp/opencode/wip-r021/{full-wip.patch,tasks.md,两测试檔}——**仅参考、非权威**。
- 每 task dispatch：runs.jsonl 一行（r0NN=Txxx）、独立 subagent、fresh context＋constitution＋该 task acceptance 全文＋边界规则；完成回报→编排器回填→下一个。顺序严格 T021→T062。
- 首棒 r022（T021）附加职责：容器基线验证 `make test`（US1 commit 未经 in-container 验证记录——红则 HALT）。

## Gate 記錄（續）
- boxer-check-tasks r2 (r020): ✅ **gate PASS**。**FP-T1/FP-T2 closure**（P1–P4/P5–P6 byte-verbatim 落地、r1 exploits 全死——T032 zero-overlap FAILS 正面封殺順序腿）；**转义还原裁決＝正確非 drift**（五段证据链：台账 `\`` 12处全 confined r6 節＋正規化 containment 全綠零損独立证明＋FP-R2L2 判例链＋反事实照录反而引入 artifact）；**U-B exhaustive audit**：Ledger A(25)/B(14)/C(15)/D/Trigger Map(9) 63 cells rows 逐 cell 对賬——零 orphan 零虚锚（唯一 OBS-R2-1＝r1 legacy pointer typo "§4.1" 記録級、勿修）；M5/MO1/UV3 tasks 层零复活。Observations R2-1~R2-4 記録不阻塞移交台账。Strike：FP-T1/T2=1 closure 不升賬、無三振。容器工具链实測＝podman build+run（Makefile L16–18）。
- tasks r2 (r019): ✅ commit `641261d`（仅 tasks.md，15+/13−）。P1–P7 逐 patch 落地、台账行号零漂移；独立验证脚本 23/23 PASS（byte-level 从台账提取 supplied text 比对）；験収六条全过。演繹#1＝台账 code-span `\`` 转义还原为 plain backtick（依据 FP-R2L2 判例＋eb237f0 先例＋FP-T1/T2 strike=2 fragmentation 风险规避——语义零損、provenance tag 全在）。
- triage r6 (r018): verdict=**rework:tasks round2，NO THREE-STRIKE**。F1＝新指紋 FP-T1 strike=1（vs UV-a/R2-H1/MO1 皆 Target 不相交、不判同類缺口）、F2＝FP-T2 strike=1（MO1/FP-R2L2 家族近亲但根因异；probe(e)＝DR-R3F01 唯一可焼死承載→R3-F01 family flag 聯動記録）；両条 fix_now@tasks-r2、非 register amendment（acceptance 収緊/enforcement semantics）。**FP-R2L1/L2 本輪封账 CLOSED@r5-micro-pass**。Patches P1–P7＋験収六条逐字入台账（T037/T032/T025 efficacy clauses＋Standing rules #7＋evidence 表六列化×三区＋T058 acceptance 替換＋Obs② note@implement with corrected anchor L165–182）。spec/plan gate CLOSED 维持。append-only 87+/0− PREFIX-OK。
- boxer-check-tasks r1 (r017): **FAIL**——2×MEDIUM：**F1**（T037/T032 并发/故障注入验收无 efficacy 判定标准→vacuous-green：零注入下「KeyError 不再現」平凡成立、race leg 是 D-01 atomicity 唯一实证却可调度运气过；remediation＝in-test contention-occurrence assertion＋anti-skip＋T025 State-A 扩展 clause）、**F2**（T058 removal-probe evidence block 可 hand-wave：瞬时 mutation restore 后零 trace→「實跑一輪」事后不可证伪；remediation＝diff+pytest failure 摘录+git status 三件 artifact＋re-executable reviewer contract）。承载对賬 C-0~C-12/U/P 全完整零降级零虚锚（SC-001 trigger map 9/9 正文核過）；~25 源码锚点抽查全中 zero anchor rot；M5/MO1/UV3 tasks 层零复活。Observations×4、unverified×4 recorded → triage r6。
- tasks r1 (r016): ✅ commit `66a2673`——tasks.md 616 行 T001–T062；C-0~C-12＋U-items＋MO3×5 全承载；Coverage Ledger A–D 双向对賬零缺口；OQ-011（footprint 口徑★自動採納）；halt/候選項皆無、演繹 5條 tasks 層裁量。编排器独立核對：62 checkbox ✓、OQ JSONL 11 行 valid、禁改檔案零觸碰。
- triage r5 (r015): verdict=**proceed → tasks，NO THREE-STRIKE**。FP-P1~P8 **封账 CLOSED@plan-r2-gate**（implement 期再報→strike=2）。R2-L1＝新指紋 FP-R2L1 strike=1（text scoping vs lock-discipline 相異縫）、R2-L2＝FP-R2L2 strike=1（upstream-owner＝r4 ledger text，revise 奉命逐字无错）；两条均路由 RQ quick touch-up@plan pre-dispatch。**Tasks dispatch 输入冻结版 v2.0**（A 处置表＋B r4 delta U-1/2/4+P-A~F＋C deliverables C-0~C-12＋Coverage reconciliation duty）入台账。append-only 139+/0− PREFIX md5 同。
- RQ micro-pass (orchestrator 执行): RQ-1 lifecycle §5 L47 追加 FR-009 marking qualification；RQ-2a/b 去 `\"` 伪影 ×3——验收全过（grep 零命中、三檔各 1+/1−）→ commit `eb237f0`。
- boxer-check-plan r2 (r014): ✅ **gate PASS**。**FP-P1~P8 全 CLOSED、零 recurrence/零 strike 升级**；M5/MO1/UV3 零復活；禁改清單零觸碰（DR-R3F01 md5 `9f02b8…` 两 commit 相同）；r1「守住 15 面」＋本輪新復認 10 面明記。新 LOW×2：**R2-L1**（lifecycle §5 L47 defaults row 殘句 vs Patch E marking-always——default config 下 GC 永不 mark→FR-009 不合规縫；remediation＝一行限定語）、**R2-L2**（`\"` 轉義偽影 ×2 處 dep-validation L55/catalog L11 byte-unfaithful vs local.py L477–478 plain quotes；根因在台账上游 r4 production-ready 文字、revise 奉命逐字正確——一行正規化）。UV-R2a/b/c routed。→ triage r5 轻量登録（指纹登记＋tasks doc-absorb register delta）后进 tasks。
- plan r2 (r013): ✅ commit `5317a5e`（5 檔 23+/13−）。patches A–H 逐字落地（台账錨點全數命中）；三處钉死零改寫（status-batch-then-audit ×3 一致、RESTORE_REJECTED 家族＋PROPOSAL_STALE re-home note、VALIDATION_ERROR non-discretionary）；DR-R3F01 blockquote md5 相同（只以 context line 出现）；A9 identifier 計數全數只增不減零改名。演繹 6 條已記錄——重点：②台账 production-ready 文字内 `\"` 轉義偽影照錄（字节忠誠 vs 源码字形，一行 follow-up 可正規化）；③C(iii) 駁回備忘落 dep-validation §3 L38。
- triage r4 (r012): verdict=**rework:plan round2，NO THREE-STRIKE**。8/8 findings＝新指紋 FP-P1~P8 起賬 strike=1、全數 fix_now@plan-r2（LOW×4 同輪收編理由＝皆 contract/normative text，defer 迫使 tasks 自起草未裁決規範）。三處 either/or 钉死：**status-batch-then-audit**（crash window 單邊安全）、**RESTORE_REJECTED**（A9 item8 零撤回＋七步 fault-precedence first-failure-wins）、**VALIDATION_ERROR** for rollback propose-time structural defect（A8 frozen）。F-P3 特别裁決＝contract qualification 足夠、**不需 register amendment**（与 OQ-009 一致；frozen 所禁為 silent 擴充）。Patch A–H 逐字 production-ready＋錨點＋自檢清單入台账「plan-round2 必修範圍」節。Unverified：U-1→implement fault test、U-2→tasks pin 口徑、U-3 absorb→Patch B(iii)、U-4→tasks verification（container-gate loud red）。append-only PREFIX-OK 115+/0−。
- boxer-check-plan r1 (r011): **FAIL**——4×MEDIUM：F-P1（D-02 hoisted audit write vs staged status batch 次序未钉死→fault-injection 下両 backend observable-divergent＋audit chain 記録未发生的 commit）、F-P2（FR-013 validator re-run+target-state recheck naming-without-operationalization；RESTORE_REJECTED vs HEAD PROPOSAL_STALE 矛盾；local build_canonical coercion 無聲修復破損欄位）、F-P3（FR-023 absolutism 對 MOVE carryover 零限定——service.py L573–601 move 携 depends_on 零验证落地目标 scope，contract/coverage map 以閉環語氣沉默）、F-P4（R9「no supporting clause anywhere」可證偽——FR-009 首句+US4-s2 字面支持 double-counted reading；false-evidence-claim 與 MO1 同性格）。4×LOW：F-P5（local GC write-discipline 未指定→race parity diverge＋set_proposal_status KeyError abort 縫）、F-P6（surface 對 unparseable base 沉默 vs D-14 self-consistency）、F-P7（rollback propose-time structural parse failure code 分類未定）、F-P8（PENDING_CAP_REACHED mirror CAP_REACHED dict 会搬運錯誤家族 guidance）。**M5/MO1/UV3 plan 層零復活→NO THREE-STRIKE**。Spec polish 三 fragment in-scope 零漂移。攻撃過但守住 15 面明記。全部修復＝文字層 patch，不需設計重做 → triage r4。
- plan r1 (r010): ✅ commit `5e87a4f`。产出 plan/research/data-model/quickstart/contracts×3；spec.md 仅 #13/#14 三 fragment polish（编排器 git diff 独立核对＝报告一致，named surface 定为 `search_skills.unresolved_legacy_dependencies` conditional presence）。register {plan} 项全消化（UV-a/b/O2b/A9 8 行定名/MO3 矩陣 missing=4→5 tasks/H1 legacy 恰 1 條/#11 NOT reachable→R3-F01 full-strength LOW/UV5 D-15）；OQ-006~010 自動採納；Constitution Check PASS 全 Principle。
- triage r3 (r009): verdict=**proceed → plan，NO THREE-STRIKE**。F-R3-01＝新指紋 strike=1（Target 與 M5/UV3 不相交；end-state 異——掃描側吞 vs ingestion 側丢宣告；boxer non-blocking 判定維持）＋family flag「fail-silent on corrupted input」立帳（R3-F01 再報→strike=2）。F-R3-02/03 O-class no-fp → #13/#14 plan-stage polish。**Frozen register v1.0（15 項）**為 plan dispatch 注入輸入。append-only PREFIX-OK（cmp -n 29364；73+/0−）。
- specify r3 (r007): ✅ commit `0a55ea3`（僅 spec.md，21+/14−）。triage 七項必修全落地：FR-001 無条件 fail-closed+SC-011、FR-002 identical-semantics 綁定句（同輪）、restore apply-time refusal@FR-013 option(i)+SC-014（A6「digest presence 无关」洗白路徑封死）、FR-023 驗收閉環 US1-s6+SC-012（可紅性條款）、MO1 收口＝撤回 L223 虛声称→SC-013 錨定 disappearance refusal、O1/O2a/O3a absorbs（proposal-status vocabulary：代碼核実 pending/applied/discarded/invalidated/expired，pruned=event）、UV-c display out-of-scope honest note。演繹 5 條已記錄（含反向抓出 FR-010×US4S2 既有矛盾做最小修訂）。
- ⚠️ boxer r3 复烧重點＝strike=2 三指紋收口自證是否成立（M5/MO1/UV3 再報任一即三振→停請用戶）。
- boxer-check-specify r3 (r008): ✅ **gate PASS**。**strike=2 三指紋全 CLOSED、無 recurrence → 不觸發三振**：M5＝FR-001 L164 無条件 fail-closed+grep 零残留+SC-011；MO1＝L225 虛声称撤回+SC-013 編號錨定+可紅性條款；UV3＝FR-013 L188 option(i) 逐字+A6 洗白路徑三重钉死（L94/L188/L258）+absolutism L210 明文覆盖 restore seam。R2-H1→SC-012 CLOSED、R2-M1→FR-002 L165 綁定句 character-level 逐字 CLOSED；O1/O2a/O3a 如實落地。攻撃過但守住：B.1 可紅性條款無 text-level 走私縫（removal-probe 可抓 vacuous pass）、B.2 zero-write refusal 在現有代碼形状内可实作、B.3 vocabulary 与全 src/ status literal 四方精确一致、B.7 r3 diff 零 drift。新 LOW×3：F-R3-01（restore ingestion silent-drop unparseable depends_on；local L469–474 defensive code 即誘餌；depend-on-unseen 可達性；boxer 指紋建議＝**新指紋候選、明確不判 recurrence**，matching 裁決權在 ledger）、F-R3-02（surface 措辭三处不一致 polish）、F-R3-03（out-of-scope note 未点名 NFR-003 cross-ref）。→ triage r3 轻量登録裁決後进 plan。

## Gate 記錄（續）
- triage r2 (r006): verdict=**rework:specify round3**。7 項必修：①FR-001 删選択支→無条件 fail-closed+doc duty 附着+測試義務；②FR-002 identical-semantics 綁定句（與①不可拆同輪）；③restore apply-time refusal option(i) hook FR-013+US5 scenario+A6 note；④FR-023 驗收閉環（US1 preservation scenario+新編號 SC 両 backend+可紅性條款+Independent Test 擴充+traceability F2 改指）；⑤MO1 收口＝撤回 L223 虛声称→編號 SC 錨定 US1 scenario5 disappearance refusal（與④協調但兩指紋不得合併表述）；⑥minor absorbs O1(L145 cap count)/O2a(surface 钉死措詞)/O3a(terminal-states definitional sentence)；⑦UV-c display 半 out-of-scope honest note。
- ⚠️ **Strike 警戒**：M5(R2-M2)=2、MO1=2、UV3(R2-M3)=2 —— boxer r3 gate 再報任一指紋即三振→停請用戶裁決。R2-H1 判與 H2 不同指紋（strike=1）但帶 downstream-of-H2 復發升請示旗標。
- UV-c 裁決=split：security 半入本批（option i）、display 半（restore full-diff-at-propose）→ follow-up batch+out-of-scope note。
- plan register 增補：UV-a（sqlite cap+insert 事務邊界）、UV-b（_invalidate_siblings 逐路徑触發性；seed evidence：現行 apply() L667–668 每 action 無条件触發先於 _do_apply——FR-011 ordering fix MUST 保持該不变量）、UV-O2b（byte-identical entry-level 钉死）。

## Gate 記錄（續）
- boxer-check-specify r2 (r005): **FAIL**。closure：H1/H2( mandate)/M1/M2(mandate)/M3/M4/MO2 CLOSED；M5 PARTIAL（逃生門被原樣抄入無測試）；MO1 NOT FIXED→誤修升級為虛假交叉引用（traceability F2 列声称 SC-001 covers scenario 5，實際 SC-001 錨定 findings 9 triggers 不含 disappearance）。新 findings：R2-H1（FR-023 grandfathering 三項義務零驗收覆蓋——回歸可全綠過門）、R2-M1（FR-002 重算未綁定 FR-001 fail-closed→silent-skip 半 reopening）、R2-M2（FR-001「或顯式文件化排除」選択支＝合規掏空通道；provenance：triage r1 mandate 自帶文字，自我修正旗標）、R2-M3（FR-023 "by any path" 被 restore 入庫縫证伪＋post-restore grandfathering 両難；UV3 escalation）。Observations O1–O4、UV-a~d（UV-c＝既存 restore placeholder-diff vs Principle II，boxer 提請裁決是否入本批）。Strike 建議：MO1=2；R2-H1/R2-M3 根因 matching 交 triage。→ speckit-triage r006。

## Gate 記錄（續）
- specify r2 (r004): ✅ commit `7f5514f` — triage 8 項修訂全落地（FR-023 grandfathering L206–208、SC-002 L244、FR-010 L178、FR-002 L166+SC3 mid-flight variant、FR-007 deviation L172、IPv6/A7/SC-008 L199/L276/L250、FR-001 fail-closed L164 + FR-013 L187、MO-1/MO2 traceability+code family）；自檢 grep 無殘留舊措辭、編號無断層。演繹 4 條已記錄（FR-023 位置/SC3 附掛式/digest 句入正文/Q1 台賬對齊）。

## Gate 記錄（續）
- triage (r003): verdict=**rework:specify round2**。7/7 findings 必修@specify-r2（H1/H2/M1–M5，boxer remediation 文字直接採納）、MO-1/MO-2 吸收進 r2、6 項記錄不阻塞路由 plan/implement（NFR-002 coverage 矩陣、restore 入庫縫、IPv6 CI、cap×size 負載）。dismissed=0。指紋台賬 `triage-log.md` 初始化：13 個正規化指纹，全部 strike=1，無三振。UV-2 已由 triage 源碼取證解決（現行 delete apply 零 companion 檢查）。OQ-001 裁決回填 → OQ-005。

## Gate 記錄
- boxer-check-specify (r002): **FAIL** — 2 HIGH（SC-002×FR-003 驗收矛盾；strict-reject 反轉 002 L67 缺遷移/兼容/update-path 條款）+ 5 MEDIUM（FR-010 cap 口徑/companion-set 原子性、FR-002 companion exist 語義懸空、F4 opt-in deviation 未誠實宣告、F8 ::1/upgrade note 缺失、FR-001 in-lock recomputation 有損解析）。覆蓋矩陣：F1–F9 零遺漏、範圍無溢出。裁決意見：補 FR-023（文字已給）+ SC-002 修辭修訂；MEDIUM#4/#7 建議本批收編。→ 送 speckit-triage。

## 阶段日志
- specify ✅ r001 commit f31bddd（spec.md + checklists/requirements.md + boxer-findings.md 纳入）；OQ-001~004 已记 open-questions.jsonl，ON 模式全部采纳建议项★A。
- ⚠️ 焦点移交 boxer-check-specify：OQ-001 strict-reject 与 specs/002-delete-dependency/spec.md L67（dangling allowed at create time）契约冲突——需裁决 spec 是否要迁移/兼容条款，以及 update 路径对存量 dangling-dep skill 的影响。

## precheck（carry-over，本 session 已执行）
✅ git=true；✅ README.md+AGENTS.md 存在；✅ .specify 结构完备（mtime ⚠️>15d 已由 commit 33b5a85 Spec Kit 1.4.4→1.5.2 升级解除）；✅ constitution.md 非空含 Core Principles。
证据：本 session precheck subagent ses_d5b4b7f51ffeHRFOP9C6OffVEn 报告 + record_skill_run(success)。不重复 dispatch。

## 需求源
specs/003-boxer-hardening/boxer-findings.md（F1–F9，PoC /tmp/opencode/boxer-poc.py）；用户指令「HYPERDRIVE ON fix all your findings」。

## HYPERDRIVE-ON 自动采纳记录（详见 open-questions.jsonl）
- F4 remediation：代码对齐 constitution（audit/proposal keep_days 默认 0），不改 constitution 文本。
- F8 remediation：最小一致范围（默认 bind 127.0.0.1 + docs 明示限制），per-proposal apply token 不入本批。

## 台账
- runs.jsonl：每次 dispatch 前 append running 骨架，完成后回填 ended_at/status/tokens（append-only）。
- open-questions.jsonl：任何 OQ 立即记录，prompt_fix_candidate 必填；ON 模式 resolution.by=hyperdrive-auto。

## Pause point（user directive 2026-12-26）
- T049 complete → **paused**：用户指令「当前 subagent 完成后暂停」，r056 close-out 后 queue frozen——下一任务＝**T050**（Phase 9 US7），未 dispatch、等用户指令。
- State：进度 **49/62 [x]**；gate **577P/0F/4S ALL-GREEN @ 4d891b1 lineage**（feature 自 US3 checkpoint 后首次回到零 F）；**US6 Checkpoint 达成**（T046–T049 全 [x]、independently testable via spec-US6 Independent Test＋quickstart §2 F7 row）。
- Follow-up batch carry-overs（boxer-accept 前 adjudication 队列）：①replay asymmetry（r052 裁決 NOT-closed-here）；②local get_skill row.version fm-derived vs sqlite column derivation split；③option C lock-primitive scaffold investigation（OQ-012 候選）；④T029 comment-drift ×2（store/base.py L206–211＋service.py apply() comment）；⑤expired-marked-unpruned quota-release levers asymmetry adjudication；⑥image COPY-set docs/ gap（T022 routed）。
- Mandatory stop points ahead：T058 probe round＝absolute solo（mutations never committed）→ T061 floor check → T062 final `make test` gate → **boxer-accept 最终裁決（GATE: PASS/FAIL）→ 用户 acceptance verdict＋merge decision**。
