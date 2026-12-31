# Triage Log — 004-mcp-workflow-tools

> 依 `speckit-triage` skill v3 維護。Append-only：歷史行不得改寫或刪減；每輪裁決逐條追加。
> 行格式（skill v3 五欄）：`日期 | stage | fingerprint | verdict | category`。
> Strike 計數 ＝ 台賬中同指紋列出的次數；達 3 → 三振出局（停止自動推進、請示用戶）。
> 指紋＝stage + Target（正規化到路徑/符號級，**不含行號**）+ 根因關鍵詞。同義改寫視作同一指紋。
> 本台賬為 feature 004 首立——本輪全部指紋均為首次出現。

## Round: boxer-check-specify r1 → triage（2026-12-31，run r005；HYPERDRIVE ON）

> 取證基點（全部實讀複核）：
> spec.md 全文 @ working tree（171 條）——13 條 findings 的 target 全部在 spec 文本層逐一核對屬實：
> SC-002「ledger identical to the uninterrupted run」字面判据 vs FR-003 服务器 assigned envelope（`at`＝append 时刻墙钟、`event_id`＝append 时分配）＋US1-AS10（caller 值不 authoritative）＋SC-007（server-only lifecycle）——字节级 identical 对任何忠实实现不可达，F1 矛盾成立；
> FR-004 幂等键清单（dispatch/session/backfill/commit）与 FR-008/Edge-Case 并发条款——序列化 append 各自成立但「查重→append」未绑定同一临界区，同键并发双 append 缝隙成立（F2）；
> FR-002 校验清单含「trigger values」，而 skills/speckit-hyperdrive-ledger.md L33–55 七类事件 payload 契约**全文无 trigger 合法枚举定义**（仅示例值 session-bound/gate-pass 等散见）——F3 成立，server 自造枚举必然漂移；
> FR-003/FR-010/A9 计数器条款无重启持久化/推导规则与格式位宽溢出行为——F4 成立；
> A4（unset→进程 cwd 默认，OQ-008 已 resolved）与 Edge-Case「Workflow root unset…refuse」语义缠绕（unset 在 A4 是可解析默认、在 Edge Case 被写成不可用拒绝场景）——F5 成立；
> FR-005 无 caller `from` vs 服务器推导态不一致的裁决条款——F6 成立；
> A6（OQ-005 已 resolved：未知**字段**容忍＋警告）理由句只覆盖新增字段、未覆盖新增**枚举值**——F7 成立；
> FR-013 parser 输入无体积界限、US2-AS8 raw fragment 无截断规则、FR-012「reason」覆盖范围含糊——F8 成立；
> FR-004「repeat registration returns the existing record」对幂等命中但 payload 分歧零字——F9 成立；
> FR-004 键清单不含 ledger_migrated、Edge-Case 将其列为 unkeyed 且无内容规则——F10 成立（ledger 契约 L43：迁移＝「首次建立事件时」，一次性）；
> FR-025 文档义务仅覆盖 tool table＋env-var table，shared-token HTTP 下台账写 surface 的完整性暴露未纳入——F11 成立；
> FR-009 无 root canonicalize 要求、A15 temp+rename 无同目录约束——F12 成立；
> FR-012 无数值锚点——F13 成立；修复锚点存在：src/mcp_skills/service.py L49 `META_MAX_BYTES = 2 * 1024`＋store/local.py L871–873「each record <= 2 KB」。
> boxer 主干对齐结论采信：七类事件、六条转换、gate-json 规则集与 skill 契约无正面矛盾——本批全部为 spec 文本层缺口/含糊/自相矛盾，返工＝文字修補，非重写级。
> 既有 OQ 约束：OQ-005（A6 字段容忍）与 OQ-008（A4 unset→cwd）均 resolved——F5/F7 修复**不得重开**该两项决定，只补文字与风险声明。

### 指紋方案（r1；首立，13 条全部 strike=1）

| ID | 指紋描述符（正規化 Target＋根因關鍵詞） | boxer finding |
|----|-----------------------------------------|---------------|
| T1 | `spec.md#SC-002 × spec.md#FR-003 + spec.md#US1-AS2/AS10` — unsatisfiable-acceptance：SC-002 字面「ledger identical」replay 判据 vs 服务器信封所有权（墙钟 `at`＋append 时 `event_id`）——忠实实现必红 → 验收放宽诱导 | F1 (HIGH) |
| T2 | `spec.md#FR-004 × spec.md#FR-008 + spec.md#edge-case-concurrent-writers` — atomicity-gap：幂等查重与 append 未绑定同一临界区 → 同键并发注册双 append | F2 (MEDIUM) |
| T3 | `spec.md#FR-002 × ledger-contract#state_transition.trigger` — undefined-vocabulary：校验「trigger values」但任何契约层无合法 trigger 枚举 → server 自造枚举漂移 | F3 (MEDIUM) |
| T4 | `spec.md#FR-003 + spec.md#FR-010 + spec.md#A9` — counter-lifecycle-unspecified：event_id/run_id 计数器跨重启推导/持久化与格式位宽溢出行为未定义 → monotonic 承诺不可验 | F4 (MEDIUM) |
| T5 | `spec.md#A4 × spec.md#edge-case-workflow-root-unset` — semantics-entanglement：unset root 默认 cwd（OQ-008 resolved）与「unset→拒绝」语义缠绕；默认 root 写入边界风险未声明 | F5 (MEDIUM) |
| T6 | `spec.md#FR-005` — adjudication-undefined：payload `from` 与服务器推导态不一致时无裁决条款 | F6 (LOW) |
| T7 | `spec.md#A6 × spec.md#FR-013` — evolution-coverage-gap：前向兼容只覆盖新增字段不覆盖新增枚举值 → validator 契约演进致系统性 FAIL-equivalent halt | F7 (LOW) |
| T8 | `spec.md#FR-013 × spec.md#FR-012 + spec.md#US2-AS8` — bounds-gap：parser 输入体积与 malformed raw fragment 无界限；FR-012「reason」覆盖含糊 | F8 (LOW) |
| T9 | `spec.md#FR-004` — divergence-silent：幂等命中但 payload 分歧时静默返回旧记录，无分歧告警 | F9 (LOW) |
| T10 | `spec.md#FR-001 + spec.md#FR-004 + spec.md#edge-case-crash-resume-replay` — unkeyed-type-rule-gap：ledger_migrated 无键无内容规则 → 重复迁移 append 污染台账 | F10 (LOW) |
| T11 | `spec.md#FR-023 × spec.md#FR-025` — doc-coverage-gap：shared-token HTTP 下台账写 surface 完整性暴露未入文档义务 | F11 (LOW) |
| T12 | `spec.md#FR-009 + spec.md#A15` — path-discipline-gap：root canonicalize 未要求；temp+rename 无同目录约束 | F12 (LOW) |
| T13 | `spec.md#FR-012` — unanchored-bound：metadata 限值未锚定具体数值（既有纪律＝META_MAX_BYTES 2KB）→ oversized 判据不可唯一断言 | F13 (LOW) |

**家族旗標（知識轉移，非 strike 計數）**：T1 屬「unsatisfiable-acceptance」家族——003-boxer-hardening 的 H1 已因同族缺陷烧過一輪（其 SC-002 vs FR-003）。本輪 SC-002 修復落地時，rework run 須自檢「每條驗收判据均可被忠實實現 satisfiable」；任何引用不可实现字面量（如要求服务器生成数据的字节级一致）的新判据在下一轮 gate 前即应自查拦截。参照 003 R2-H1 先例：同族缺口再发按系统性复发处理、不因 nominal strike 低而放行。

### 裁決行（v3 五欄；category 全為 spec-gap——target 均在 spec.md 文本層，參照物＝用戶原始訴求＋ledger 契約＋spec.md 自身）

```
日期        | stage                  | fingerprint | verdict | category
2026-12-31 | boxer-check-specify-r1 | T1          | strike=1 必修 fix_now@specify-round2 — F1 矛盾實證成立（見取證基點）：忠实实现必红、诱导验收放宽。修 SC-002 第二句为信封感知语义等价判据（fold state＋幂等键＋payload 逐行一致，modulo 服务器 assigned envelope 字段）；第一句零重复条款不动。护栏：不得削弱 SC-007/幂等保证；若修复无法在保全保证下落地→停下升级（见「范围边界裁决」节）。 | spec-gap
2026-12-31 | boxer-check-specify-r1 | T2          | strike=1 必修 fix_now@specify-round2 — FR-004 补原子性绑定句：查重与 append 同一序列化临界区；同键并发注册恰一条 append。Edge-Case concurrent-writers 同步补同键子句；优先扩展现有 Edge-Case/US1-AS8 文字，不新增 SC（范围纪律）。 | spec-gap
2026-12-31 | boxer-check-specify-r1 | T3          | strike=1 必修 fix_now@specify-round2 — FR-002 去掉无锚点的 trigger 枚举校验暗示：trigger 校验为 required 非空字符串（shape-only）；trigger 合法性由 FR-005 状态机检查语义承载。加 note：ledger 契约 v3 未定义 trigger 枚举、server 不得自造；引入枚举属契约变更（Principle II 两阶段，A11d 范围外）→ 留 follow-up register。 | spec-gap
2026-12-31 | boxer-check-specify-r1 | T4          | strike=1 必修 fix_now@specify-round2 — FR-003＋FR-010 补计数器生命周期条款：(a) event_id 分配自权威台账推导（重启不得复用/回退 id）；(b) run_id 自动分配同规则（扫描既有 id）；(c) 溢出（e9999/r999 次一位超出契约格式位宽）→ fail-closed typed error，不 wrap、不扩格式。 | spec-gap
2026-12-31 | boxer-check-specify-r1 | T5          | strike=1 必修 fix_now@specify-round2 — A4 默认值不动（OQ-008 resolved，不得重开）；重写 Edge-Case「Workflow root unset」消除与 A4 的缠绕：unset→以进程 cwd 为有效 root 运行，拒绝仅适用于有效 root 下不可解析/不可容纳的路径；显式声明默认 root 写入边界风险（中心部署 cwd 不可控时台账可写于其下）并把「非 stdio 部署应显式配置 root」并入 FR-025 文档义务（与 T11 同一编辑点）。 | spec-gap
2026-12-31 | boxer-check-specify-r1 | T6          | strike=1 fix_now@specify-round2（absorb minor）— FR-005 补裁决条款：服务器推导态（台账 fold）为权威；caller `from` 与推导态不一致 → typed error 拒绝（fail-closed，与 FR-003 信封所有权哲学一致；stale caller/损坏 replay 的信号）。替代案（忽略 caller from、仅验 to against 推导态）可接受但须明文写死，不得留白。 | spec-gap
2026-12-31 | boxer-check-specify-r1 | T7          | strike=1 fix_now@specify-round2（absorb minor）— A6 补枚举演进后果声明（不重开 OQ-005 字段容忍）：未知枚举值（severity/gate/stage 越出契约集）维持 fail-closed 是**有意为之**；validator 契约演进新增枚举值需协调更新 parser/契约，期间此类输入路由为 FAIL-equivalent，且 FR-014 的 machine-readable reason 须区分「unknown enum value」与结构性 malformed（orchestrator 可辨识契约漂移 vs 真违规）。 | spec-gap
2026-12-31 | boxer-check-specify-r1 | T8          | strike=1 fix_now@specify-round2（absorb minor）— FR-013 补界限条款：parser 输入（报告文本）有界＋超限 typed error；malformed raw fragment 嵌入 reason/response 时截断＋显式截断标记＋界限；FR-012 明示其「reason」覆盖范围（server 生成的 reason 受截断规则约束与否写死）。输入/截断的具体数值可交 plan 定值（沿用既有纪律），但 spec 须写死界限存在性与行为。 | spec-gap
2026-12-31 | boxer-check-specify-r1 | T9          | strike=1 fix_now@specify-round2（absorb minor）— FR-004 补分歧可见性：幂等命中但 payload 与存量记录分歧 → typed divergence warning（点名键与分歧字段）仍返回既有记录、零 append（append-only 下不可改存量；fail-visible 诚实）。替代案（拒绝分歧重复注册）可接受但须明文二选一写死。 | spec-gap
2026-12-31 | boxer-check-specify-r1 | T10         | strike=1 fix_now@specify-round2（absorb minor）— ledger_migrated 一次性规则：对已迁移台账的第二次 ledger_migrated → typed error 拒绝（ledger 契约 L43「首次建立事件时」）；Edge-Case 的 unkeyed 列举（state_transition/recovery_scan/ledger_migrated）同步更新——recovery_scan 维持 unkeyed（合法可重复），ledger_migrated 移出或加规则。 | spec-gap
2026-12-31 | boxer-check-specify-r1 | T11         | strike=1 fix_now@specify-round2（absorb minor）— FR-025 文档义务扩展：operator-facing docs 须注明 shared-token HTTP 下任何 token 持有者可对 workflow root 下任意 feature 台账执行注册（写 surface）——完整性暴露声明＋按部署收窄 root 的建议。与 T5 的 root 风险声明同一编辑点落地。 | spec-gap
2026-12-31 | boxer-check-specify-r1 | T12         | strike=1 fix_now@specify-round2（absorb minor）— FR-009 补 root canonicalize 条款：containment 检查前解析 root 符号链接、台账路径对 canonical root 比较（防 symlink 绕过）；A15 补 temp+rename 约束：temp 文件建于目标同目录（同文件系统、temp 本身位于 canonical root 内）。 | spec-gap
2026-12-31 | boxer-check-specify-r1 | T13         | strike=1 fix_now@specify-round2（absorb minor）— FR-012 锚定具体限值：引用既有 metadata 纪律的 2 KB per field（`META_MAX_BYTES`，service.py 既有常量——零发明）；oversized 判据自此可唯一断言。 | spec-gap
```

### 本輪裁決匯總

- **Action**: `rework:specify`（round 2）。13/13 findings category=spec-gap、target 全在 spec.md 文本層——無 plan/tasks/implement 回退需求。**5 項必修**（F1–F5，含 1 HIGH blocking）＋**8 項 absorb minor**（F6–F13 隨同一輪修補）。
- **LOW 項處置裁決理由**：F6–F13 雖為 LOW，全數採 fix-in-rework（absorb）而非「記錄不阻塞」——(1) rework 本輪必然發生，修補成本≈一行文字/條；(2) 003 教訓（MO1 記錄未修→下輪 gate 復報→strike=2）；(3) 不修則下一輪 boxer gate 大概率復報同條，strike 積累徒增。無任何 finding 被駁回（Dismissed: 0）——13 條經逐條實讀核對全部屬實。
- **三振狀態**：全部指紋 strike=1（首立台賬），**無出局項**，無 known-issues 升級。
- **範圍邊界裁決（F1/T1，高風險審視記錄）**：dispatch 契約將「增刪 FR/SC 或驗收條件調整」列為 high 風險須請示。本輪裁決：SC-002 修復屬**判据矛盾修正而非驗收放寬**——(a) 不增刪任何 FR/SC；(b) 驗收實質（crash-resume 下零重複行、冪等 100%、server-only lifecycle）全部保全，僅把不可達的字面判据（字节 identical）改為忠實可驗的語義等價判据並顯式 carve-out 服务器信封字段；(c) 先例：003-boxer-hardening H1 同族缺陷（SC-002 vs FR-003 unsatisfiable-acceptance）即以文字修補在 HYPERDRIVE 下收口、未請示用戶。**升級觸發器**：若 rework run 發現保全 guarantees 無法在語義等價判据下成立（例如需要刪除 identity 子句或削弱 SC-007），立即停止並升級請示——不得靜默放寬。SC-002 改寫理由須在 spec 內留痕（一行 note 或 OQ 條目），使修正可審計。
- **攻擊過但未推翻任何 finding**：無。boxer 主干對齊結論（七類事件/六條轉換/gate-json 規則集無正面矛盾）與 triage 實讀一致。

### specify-round2 必修範圍（production-ready 修復指引，供 orchestrator dispatch rework run；逐條＝上方裁決行展开）

1. **T1/F1（blocking，最優先）**：SC-002 第二句改為信封感知語義等價——「replay 后台账与 uninterrupted run 在 fold state 与逐事件规范身份（幂等键＋type-specific payload）上一致，modulo FR-003 服务器 assigned 信封字段（`event_id`/`at`）」；第一句（零重複行、冪等 100%）不動；US1-AS2 文字核對一致即可；改寫理由留痕（note/OQ）。**護欄見範圍邊界裁決**：不削弱 SC-007、不接受 caller 信封值（US1-AS10 不動）、無法保全保證則停下升級。
2. **T2/F2**：FR-004 尾補「The duplicate lookup and the append for an identity-keyed registration MUST be performed within a single serialization boundary; two concurrent registrations of the same key MUST resolve to exactly one appended line.」；Edge-Case「Concurrent writers」補同鍵子句（優先擴展现有文字，不新增 SC）。
3. **T3/F3**：FR-002 校驗清單中「trigger values」改為 shape-only（required non-empty string）；trigger 合法性由 FR-005 狀態機承載；加 note「契約未定義 trigger 枚舉、server 不得自造；引入枚举属契约变更（A11d 两阶段，范围外）」→ 同步入下方 follow-up register。
4. **T4/F4**：FR-003 補 event_id 推導自權威台賬（重啟安全、monotonic 跨重啟成立）＋溢出 fail-closed typed error（不 wrap/不擴格式）；FR-010 run_id 自動分配同規則（掃描既有 id）。
5. **T5/F5**：A4 默認值不動（OQ-008）；Edge-Case「Workflow root unset」重寫消除纏繞（unset→有效 root＝進程 cwd；拒絕僅限不可解析/不可容納路徑）；默認 root 写入邊界風險顯式聲明，「非 stdio 部署應顯式配置 root」入 FR-025（與 T11 同一編輯點）。
6. **T6/F6**：FR-005 補「server 推導態為權威；caller `from` 不一致 → typed error 拒絕」（替代案明文二擇一寫死，不留白）。
7. **T7/F7**：A6 補枚举演進後果聲明（不重開 OQ-005）；FR-014 machine-readable reason 區分「unknown enum value」vs 結構性 malformed。
8. **T8/F8**：FR-013 補 parser 輸入界限＋超限 typed error；raw fragment 截斷＋標記＋界限；FR-012「reason」覆蓋範圍寫死。數值可交 plan 定，spec 寫死界限存在性與行為。
9. **T9/F9**：FR-004 補分歧可見性——建議 typed divergence warning（點名鍵與分歧字段、零 append）；或明文改拒絕。二擇一寫死。
10. **T10/F10**：ledger_migrated 一次性規則（第二次→typed error）；Edge-Case unkeyed 列舉同步更新（recovery_scan 維持 unkeyed）。
11. **T11/F11**：FR-025 補 shared-token 寫 surface 完整性暴露聲明＋按部署收縮 root 建議（與 T5 同一編輯點）。
12. **T12/F12**：FR-009 補 root canonicalize；A15 補 temp 同目錄約束。
13. **T13/F13**：FR-012 錨定 2 KB per field（`META_MAX_BYTES` 既有常量，零發明）。

**rework run 自檢清單**：(a) 13 條逐條對銷——每條 finding 在修訂後 spec 中有可指認的落點；(b) 範圍紀律——不增刪 FR/SC、不動 OQ-005/OQ-008 已裁決定、T1 護欄生效；(c) T1 家族自檢——新寫的任何驗收判据問一遍「忠實實現可 satisfiable 嗎」；(d) 修訂後全文一致性掃一遍（交叉引用、列舉同步——T2/T10 的 Edge-Case 列舉、T5/T11 的 FR-025 編輯點）。

### Follow-up / routed items register（r1 首立）

| 項目 | 去向 | 內容 |
|------|------|------|
| trigger 枚舉契約化 | follow-up（A11d 兩階段） | 若未來需要 trigger 枚举强制：先在 ledger skill 契約定义枚举（Principle II propose→apply），server parser 再跟进——本 feature 不做（T3 裁決） |
| parser 輸入/截断具体数值 | plan | T8 界限存在性入 spec 後，具體數值沿用既有紀律由 plan 定值 |
| FR-012 限值與既有常量的對齊核驗 | plan | T13 錨定 2KB 後，plan 階段確認 workflow 工具的字符串字段全部落入 META_MAX_BYTES 約束面 |
| T1 家族旗標 | 下輪 gate | 「unsatisfiable-acceptance」同族缺口再發（任何 SC 引用不可实现字面量）→ 按系统性復發處理、升請用戶（003 R2-H1 先例） |

---

## Round: boxer-check-plan r1 → triage（2026-12-31，run r012；HYPERDRIVE ON）

> 取證基點（全部實讀複核，非轉述 boxer）：
> **F1**：`tests/unit/test_tool_boundary_errors.py` 表面凍結實測屬實——L109 `REGISTERED_TOOL_NAMES = frozenset(REQUIRED_PARAMS)`（6 工具硬編碼）＋L275 `assert set(tools) == set(REGISTERED_TOOL_NAMES)`；其失敗訊息本身開出協議：「registered tool surface drifted: … — update REQUIRED_PARAMS/TOOL_METHOD」。FR-022/A14（unconditional exposure）要求 build_server 註冊 3 新工具 ⇒ set-equality 必紅；spec.md SC-005 字面「every pre-feature test passes without modification」對任何忠實實現不可滿足，而 plan §Testing-strategy regression 行宣稱「existing suites UNMODIFIED」零裁決 → implement 階段 gate-cheating 誘因屬實。全倉掃描確認**唯一** set-equality 凍結在此一檔：e2e 側 `tests/e2e/test_streamable_http.py` 為 subset 斷言（`{…} <= names`），additive 安全；SC-002 修復閉環屬實（spec.md L147–149 新判据＋audit-trail note 在案）。
> **F2**：OQ-001（precheck 階段提出、HYPERDRIVE-auto 採納：「擴展枚舉：加 precheck | metrics | retro」；rationale 明載「期間按新值先行使用」，skill 契約文本留 feature 收尾後兩階段落地）；live ledger 實測 55 行中 precheck=5＋metrics=9＝**14 行**使用新值（boxer 報 14/50——分子精確、分母為稍早快照）；plan（data-model §1／ledger-contract §2／A13）釘 11 值且 §Observations follow-ups 1–6 無 server-enum 對齊追蹤 → 新工具上線即拒工作流自身的機械 run，屬實。
> **F3**：data-model §1.1/A8 允許 contract-legal 記錄 `duration_s` 非 null＋`tokens` null＋notes 非空；surface §2.2 同時釘「Degraded runs contribute NO data to token/duration sums」與「Sum-consistency: aggregates sum to the per-run fold values exactly (SC-004/US3-AS4)」——兩句對該記錄類不相容（per-run fold 有 duration、aggregates 排除）；SC-004 明文涵蓋 degraded backfills 之 golden fixtures → 必紅。矛盾屬實。
> **F4**：ledger-contract §6 表頭「all refusal paths: zero writes」vs §7 順序——flock 取得（lock file O_CREAT，含父 feature dir 创建）先於 ledger 存在性檢查；WORKFLOW_NOT_FOUND 拒絕路徑必然产生 dir＋lock file 寫入，違反 FR-011 创建紀律（僅 run_dispatched 可创建）。屬實。
> **F5**：data-model §3「round = max(existing rounds for that task) + 1」對無既有 runs 之 task（首輪 dispatch）max(∅) 未定義；ledger-contract §6 同句。屬實。
> **F6**：data-model §7／surface §2.1.6「failure_rate (failed / terminal-state runs — denominator reported)」對 terminal_runs=0（早期工作流常態：首 dispatch、無終態 run）未釘 → 天真實現 ZeroDivisionError → `_wrap` blanket → INTERNAL_ERROR（常態被誤路由為內部錯誤）。屬實。
> **F7**：data-model §6 表「PROCEED (corrupt line carries no extractable key)」＋plan §N2「it can neither match nor hide a duplicate」為假絕對：key 字段自身 well-formed 而 envelope 其他字段 type-check 失敗之 corrupt 行會 hide 其 key → 冪等 lookup 在 corrupt ledger 下可能 append 同 effective-key 第二行。PROCEED 裁決本身可辯（over-refusal 替代案不健全；強制 CORRUPT warning fail-visible），但理由句必須修正＋殘留風險顯式化。屬實。
> **F8**：surface §2.2 per-run example 缺 data-model §7 表釘之 `constitution_hash`/`skill_version`/`anchor`/`blocked_by` 四字段（另多出 §7 表所無之 `notes`）——§2.2 為 machine-matchable surface，兩份 shape 文件 disagrees → 實現歧義、SC-004 fold-fidelity 斷言面不清。屬實。
> **F9**：data-model §6 corrupt 定義僅釘「JSON parse fails OR line-schema type check（non-object／missing envelope keys／wrong-typed envelope）」；envelope **契約格式**違規（`e12345` 五位 id、out-of-enum stage/type、不合法 run_id 格式）type-check 全過 → 既非 corrupt 亦無條款管其 fold/id-derivation 行為 → 分類真空。屬實。**協調風險實測**：live ledger 55 行 id 格式全部 well-formed（實測零違規），stage 全部 ∈ OQ-001 後 14 值集 → T22 枚舉檢查若用 11 值集，本 feature 自身台賬（14 行 precheck/metrics）將自我 corrupt——**T15 必須與 T22 同輪落地且枚舉集取 14 值**。
> boxer 攻擊過但未推翻（下輪勿復報，引用其原清單）：D-04 flock 語義、D-06 race-free、P1–P12 無假裝定案、八錯誤碼無碰撞、ledger v3 逐字段對齊、N1 閉合屬實、N3 自洽。**注意**：T17 之拒絕路徑创建縫與 D-04 屬不同 seam——boxer 守住 D-04 語義不覆盖 T17，下輪兩者在場且不可混同。

### 指紋方案（plan 階段首報；T14–T22 續接台賬序列避免跨 stage 撞號；9 條全部 strike=1）

| ID | 指紋描述符（正規化 Target＋根因關鍵詞） | boxer finding |
|----|-----------------------------------------|---------------|
| T14 | `plan.md#Testing-strategy × spec.md#SC-005 × spec.md#FR-022 + tests/unit/test_tool_boundary_errors.py::REGISTERED_TOOL_NAMES-surface-freeze` — unsatisfiable-acceptance：SC-005「passes without modification」字面 vs unconditional additive 註冊（FR-022/A14）vs 守衛硬編碼 set-equality → 忠實實現必紅 → gate-cheating 誘發 | F1 (HIGH, blocking) |
| T15 | `data-model.md#§1-stage-enum × contracts/ledger-contract.md#§2-enums + open-questions.jsonl#OQ-001` — adopted-decision-unconsumed：OQ-001 已採納擴展（precheck\|metrics\|retro）＋live ledger 14/55 行用新值；server enum 釘 11 值且無 follow-up 追蹤對齊 → 工具上線即拒工作流自身機械 run | F2 (MEDIUM) |
| T16 | `data-model.md#§7-aggregates × contracts/workflow-surface-contracts.md#§2.2-semantics-pins + spec.md#SC-004` — self-contradiction：degraded-sum-exclusion vs sum-consistency，對 contract-legal（duration 非 null＋tokens null）記錄不相容 → SC-004 golden fixture 必紅 | F3 (MEDIUM) |
| T17 | `contracts/ledger-contract.md#§7-serialization × contracts/ledger-contract.md#§6-zero-writes-header` — ordering-defect：flock/lock-file 创建先於 ledger 存在性檢查 → WORKFLOW_NOT_FOUND 拒絕路徑产生 writes | F4 (LOW) |
| T18 | `data-model.md#§3-round-discipline × contracts/ledger-contract.md#§6-round-row` — undefined-boundary：無既有 runs 之 task 的 max(∅) 未定義 → 首輪 round 語義漂移 | F5 (LOW) |
| T19 | `data-model.md#§7-failure_rate × contracts/workflow-surface-contracts.md#§2.1-item6` — division-boundary-gap：terminal_runs=0 未釘 → ZeroDivisionError→INTERNAL_ERROR 誤路由 | F6 (LOW) |
| T20 | `data-model.md#§6-identity-level-rationale × plan.md#§N2` — false-invariant：「can neither match nor hide a duplicate」窄例為假（corrupt 行內 well-formed key 字段 hide 其 key） | F7 (LOW) |
| T21 | `contracts/workflow-surface-contracts.md#§2.2-result-shape-example × data-model.md#§7-per-run-table` — shape-disagreement：example 缺 constitution_hash/skill_version/anchor/blocked_by（＋notes 分歧）→ 兩 shape 文件不一致 | F8 (LOW) |
| T22 | `data-model.md#§6-corrupt-line-definition` — classification-vacuum：envelope 契約格式違規（id regex／enum membership）落在 corrupt 定義之外 → fold/id-derivation 行為未定義 | F9 (LOW) |

### 家族歸屬裁決（T14 vs T1——dispatch 授权裁決點）

**裁決：T14 為新指紋（strike=1），非 T1 家族復發。** 理由（依 SOP 指紋規則＋本台賬既有判例文化）：

1. **指紋規則（SOP 步驟 1）**：指紋＝stage＋Target（路徑/符號級）＋根因關鍵詞。T1＝`boxer-check-specify-r1 × spec.md#SC-002 × FR-003/US1-AS`；T14＝`boxer-check-plan-r1 × plan.md#Testing-strategy/SC-005 × guard-test surface-freeze`——stage 不同、Target 不相交（不同 SC、不同產物、不同機制：T1 為墙钟信封 vs 字面 identical；T14 為 additive 註冊 vs 守衛 set-equality）。同義改寫才視作同一 finding；本條非 SC-002 的同義改寫，是另一條 SC 上的另一處不可滿足字面。
2. **「復發」之定義（003 R3-F01 判例，003 台賬 L141）**：復發＝**已閉合指紋所承載之缺陷再報**；同族新instance＝新指紋＋旗標承接。T1 已修復閉合（spec L147–149 audit-trail 實測在案）且其缺陷未再報；SC-005 缺陷此前从未被報告——屬家族第 3 個 instance 的首報，非 T1 復發。若判 T1 復發 → strike=2，再發即三振 halt——但該判決將推翻 T1 已閉合之實證，無强理由不為（R3-F01 判例同旨）。
3. **旗標目的保全**：家族旗標防的是「同族缺口無聲復發而 nominal strike 低放行」。本裁決不放松該防線：旗標繼續承接＋tripwire 明文化（見下），且**家族模式如實呈報**（見匯總節「家族模式觀察」）——003-H1／004-SC-002／004-SC-005 跨兩 feature 三例，系統性信號屬實，用戶能見性由 orchestrator 報告承載，不以 halt 代碼。
4. **003 先例一致性**：003 R2-H1（同族語境）即以「新指紋 strike=1＋必修＋旗標承接＋明確升級觸發器」收口，未 halt；本裁決同構。

**Tripwire（升級觸發器，任一命中 → 立即停止自動推進、halt、請示用戶）**：
(i) 本 feature 出現第 4 個 unsatisfiable-acceptance instance（任何 SC/測試判据引用不可實現字面量，tasks/implement gate 或下輪 plan gate 再報）；
(ii) T14 修復失敗——守衛矩陣無法以 additive-only 方式擴展（例如 stub 機制要求重寫既有 legs）；
(iii) T1（SC-002）或 T14（SC-005）任一已修復缺陷再報。
命中即按系统性復發處理，呈報完整復現史＋建議裁決（接受風險／按案回修／終止任務），等待用戶——與三振出局同程序。

### 裁決行（v3 五欄；F1=spec-gap——根因在 spec.md 文本層（SC-005 字面 vs FR-022），與 T1 同族同類；F2–F9=plan-drift——target 全在 plan 階段產物層，參照物＝spec.md＋已採納 OQ＋契約自洽）

```
日期        | stage               | fingerprint | verdict | category
2026-12-31 | boxer-check-plan-r1 | T14         | strike=1 必修 fix_now@plan-round2 — F1 實證成立（見取證基點）：SC-005 字面 vs FR-022/A14 additive 註冊 vs 守衛 set-equality 三方矛盾，忠實實現必紅；plan 零裁決 → gate-cheating 誘因。修＝boxer 四點全部採信：(1) 核准守衛矩陣更新明文入 plan（按測試自身失敗訊息協議：新增三工具條目＋WorkflowService stub 擴展；僅增不刪、既有六工具斷言 byte-verbatim）；(2) 明文禁止弱化 set-equality 斷言／移除或置換 surface-freeze 測試／將新工具排除於枚舉（規則 10 對銷點——implement 階段違背＝halt 級）；(3) SC-005 合規措辭修正——spec 單行 audit-trail note（SC-002 L149 風格；本裁決明文授权 rework run 做此有界 spec delta）：守衛矩陣更新＝核准例外、既有工具 wire 行為零 delta、判据矛盾修正而非放寬留痕；(4) Project Structure tests/ 補列 test_tool_boundary_errors.py（modify）。護欄：additive-only 不成立→停下升級（tripwire ii）。路由偏離：spec-gap 默認 rework:specify，併入本 rework:plan 輪（理由見匯總節）。 | spec-gap
2026-12-31 | boxer-check-plan-r1 | T15         | strike=1 必修 fix_now@plan-round2 — F2 實證成立：OQ-001 已採納（precheck|metrics|retro；「期間按新值先行使用」）＋live ledger 14/55 行用新值；plan 釘 11 值、無 follow-up → 工具上線即拒工作流自身機械 run，違背 feature 存在理由。修：data-model §1＋ledger-contract §2 validation enum 11→14 值（消耗 OQ-001 已採納決定，非新範圍決定；A13 規範內容「validation 跟隨 ledger 契約集合、其他名屬契約變更」不動）＋follow-up register 條目（feature 收尾後兩階段 propose 更新 ledger skill 契約枚舉——Principle II、OQ-001 prompt_fix_candidate、需用戶同意）。實測背書：55 行 stage 全部 ∈ 14 值集且 id 全部 well-formed → 修後 live ledger 全數合规。不得重開 OQ-001 已裁決定。 | plan-drift
2026-12-31 | boxer-check-plan-r1 | T16         | strike=1 必修 fix_now@plan-round2 — F3 實證成立：degraded-sum-exclusion 與 sum-consistency 對 contract-legal 記錄（duration_s 非 null＋tokens null＋notes 非空）不相容 → SC-004 golden fixture 必紅。修：participation rule 三句釘死——(a) token sums 取各字段全部 non-null 值（degraded 無 token 數據→貢獻為零，係自動結果非排除規則）；(b) duration sums 含全部 non-null duration_s（degraded 與否——已報告之真實數據，排除即破壞 sum-consistency）；(c) top-N ranking metric（token_sum_reported）需四字段齐备→degraded 自然缺席，明文 stated。sum-consistency 定義＝aggregates＝per-run fold 值之和、null 跳過。data-model §7「degraded runs contribute no data and are excluded from sums」句改寫；SC-004 fixture 設計須涵蓋觸發矛盾之記錄類。 | plan-drift
2026-12-31 | boxer-check-plan-r1 | T17         | strike=1 必修 fix_now@plan-round2 — F4 實證成立：flock 取得先於存在性檢查 → WORKFLOW_NOT_FOUND 拒絕路徑创建 dir＋lock file，違反 §6 zero-writes 表頭與 FR-011 創建紀律。修：§7 釘 pre-lock 純序列——(1) containment 解析（純、無 writes，FR-009 紀律不動）；(2) 非 run_dispatched 型先 stat ledger 存在性，absent ⇒ WORKFLOW_NOT_FOUND、零创建（無 dir、無 lock file）；(3) 僅決定繼續時才取得 lock 並走完整 in-boundary 序列。TOCTOU 註明：stat 與 lock 之間 ledger 被並发创建→in-boundary 重檢发现即正常繼續（拒絕以決策點之 absence 為条件，race-safe）。§6 表 WORKFLOW_NOT_FOUND 行加「(stat pre-lock; zero creation)」。注意與 D-04 之別：boxer 守住 D-04 flock 語義不覆盖本 seam，下輪不可混同。 | plan-drift
2026-12-31 | boxer-check-plan-r1 | T18         | strike=1 必修 fix_now@plan-round2 — F5 實證成立：max(∅) 未定義 → 首輪 round 語義漂移。修：data-model §3＋ledger-contract §6 round 行補釘「task 無既有 rounds ⇒ round MUST = 1（max(∅) := 0 約定）；其他首輪值 ⇒ WORKFLOW_ROUND_VIOLATION（cause：round≠max+1）」；cap ≤3 不動。 | plan-drift
2026-12-31 | boxer-check-plan-r1 | T19         | strike=1 必修 fix_now@plan-round2 — F6 實證成立：terminal_runs=0（早期工作流常態）未釘 → ZeroDivisionError→INTERNAL_ERROR 誤路由。修：data-model §7＋surface §2.1.6 補釘「terminal_runs = 0 ⇒ failure_rate = 0.0（denominator 0 alongside；不執行除法）」——確定性、無 INTERNAL_ERROR 縫。 | plan-drift
2026-12-31 | boxer-check-plan-r1 | T20         | strike=1 必修 fix_now@plan-round2 — F7 實證成立：「corrupt line carries no extractable key — it can neither match nor hide a duplicate」為假絕對（key 字段 well-formed 之 corrupt 行 hide 其 key）。PROCEED 裁決維持（over-refusal 替代案不健全；強制 WORKFLOW_LEDGER_CORRUPT warning 使後果 fail-visible）。修：data-model §6 表＋plan §N2 理由句改寫為誠實版——窄例顯式承認（corrupt ledger 下冪等可能 append 同 effective-key 第二行）、後果＋warning 可見性＋residual risk until manual repair (A12) 明文。 | plan-drift
2026-12-31 | boxer-check-plan-r1 | T21         | strike=1 必修 fix_now@plan-round2 — F8 實證成立：§2.2 example 缺 §7 表釘四字段（constitution_hash/skill_version/anchor/blocked_by）＋notes 分歧 → 兩 shape 文件 disagrees。修：example 與 §7 表 byte 對齊（補四字段；notes 分歧二選一寫死——建議 §7 表補 notes 行，degraded notes 之 per-run 歸宿；或 example 標 non-normative 指針 §7，建議前者——example 為 machine-matchable surface）。 | plan-drift
2026-12-31 | boxer-check-plan-r1 | T22         | strike=1 必修 fix_now@plan-round2（**與 T15 同輪協調落地**）— F9 實證成立：corrupt 定義僅釘 parse＋type-check，envelope 契約格式違規（id regex／enum membership）落分類真空 → fold/id-derivation 行為未定義。修：corrupt 定義扩展為「JSON parse fails OR type-check fails OR envelope 契約格式違規（event_id ^e\\d{4}$、run_id ^r\\d{3}$、type ∈ 7 值集、stage ∈ **T15 後 14 值集**）」；格式違規行按 corrupt 處理，N2 分類表原樣適用（fold-dependent fail-closed／identity-level proceed＋warning）。**協調硬约束**：枚舉檢查必须用 14 值集——用 11 值集則本 feature 自身台賬（14 行 precheck/metrics）自我 corrupt（實測背書：55 行全部 well-formed 且 ∈ 14 值集，兩修同落則 live ledger 清洁）。替代案（可接受但須明文）：維持窄 corrupt 定義＋第三類「well-formed-but-nonconforming」之 fold 行為釘死（確定性 bucket＋warning）；但扩展為與 FR-020/N2 fail-closed 姿態一致之紀律讀法，建議案。 | plan-drift
```

### 範圍邊界裁決（HYPERDRIVE 高風險審視記錄）

1. **SC-005 措辭修正（T14）＝判据矛盾修正，非驗收放寬**——dispatch 契約將「增刪 FR/SC 或驗收條件調整」列 high 風險須請示；本裁決判定**不構成**調整、自動推進授权成立：(a) 不增刪任何 FR/SC；(b) 驗收實質（既有表面零回退＋全部 pre-feature 測試綠）全部保全且**增强**——三新工具進入同一凍結矩陣（守衛更強非更弱），既有六工具斷言 byte-verbatim、wire 行為零 delta；(c) 不可滿足字面（「without modification」與 FR-022/A14 unconditional 註冊不相容）改為可滿足措辭＋明文核准例外＋明文 anti-gate-cheating 禁止（規則 10 對銷）——與 T1 處理同構；(d) 先例：T1（本 feature specify 階段，裁決見上節範圍邊界裁決）與 003-H1（同族）均以文字修補在 HYPERDRIVE 下收口、未請示用戶。**升級觸發器**：additive-only 扩展不成立（守衛 stub 機制要求重寫既有 legs）→ 立即停止並升級請示，不得靜默放寬或繞過守衛。
2. **T15 枚舉扩展（11→14）＝消耗已採納決定，非新範圍決定**——OQ-001 為 precheck 階段已_resolution（HYPERDRIVE-auto 採納）；plan 階段漏消耗屬 plan-drift，修補＝把已採納決定落地到 plan 產物；A13 規範內容不動、skill 契約文本不改（收尾後兩階段 propose，OQ-001 自身條款）。不涉及 FR/SC 增刪 → 不需請示。
3. **其餘 7 條（T16–T22）均為契約單行補釘**——無 FR/SC 增刪、無已裁決定重開、無驗收條件變動。
4. **本輪裁決零範圍變更**：無 FR/SC 增刪、無 OQ 已裁決定重開（OQ-005/OQ-008/OQ-001 皆僅消耗）、唯一 spec 層 delta＝T14 之單行 audit-trail note（本裁決明文授权，SC-002 note 同風格，可審計）。**無 high 風險停等項。**

### 本輪裁決匯總

- **Action**: `rework:plan`（round 2）。**9/9 必修**（1 blocking HIGH T14＋8 absorb）；記錄不阻塞 0；駁回 0（Dismissed: 0）——9 條經逐條實讀核對全部屬實。
- **LOW 項處置裁決理由**（與 specify-r1 同一裁決邏輯，第 4 次適用）：F4–F9 雖 LOW，全數 fix-in-rework 而非記錄不阻塞——(1) rework 本輪必然發生（T14 blocking），修補成本≈一行文字/條；(2) 003 MO1 教訓（記錄未修→下輪 gate 復報→strike 升级）；(3) 不修則下輪 boxer gate 大概率復報，strike 積累徒增。
- **三振狀態**：T14–T22 全部 strike=1（plan 階段指紋首立），**無出局項**，無 known-issues 升級。既有台賬：specify 階段 T1–T13 行不動；T1 修復閉合屬實（spec L147–149 實測）。
- **路由偏離記錄（T14，SOP 要求明文化）**：category=spec-gap，默認映射 rework:specify；本輪裁決併入 rework:plan 單輪。理由：(i) 修復實質點全在 plan 產物（守衛裁決／Testing-strategy／Project Structure）；(ii) spec delta 僅單行 audit-trail note（SC-002 note 先例）；(iii) 拆 rework:specify→rework:plan 為單行 note 燒一個 gate 週期、無額外安全收益；(iv) 參照物鏈保全——note 是**更新**較早階段產物（spec），非 plan 覆蓋 spec。授權範圍：rework run 僅可做該單行 note，不得做其他 spec 編輯；note 無法保全驗收實質→停下升級。
- **攻擊過但未推翻**：boxer 主干清單（D-04/D-06/P1–P12/錯誤碼零碰撞/ledger v3 對齊/N1/N3）與 triage 實讀一致，下輪 gate 勿復報；唯 T17 之拒絕路徑创建縫不在 D-04 閉合範圍內（不同 seam），下輪兩者在場。
- **家族模式觀察（呈報 orchestrator → 用戶能見性，非 halt 理由）**：unsatisfiable-acceptance 家族跨兩 feature 已三例——003-H1（closed）、004-SC-002/T1（closed）、004-SC-005/T14（本輪修）。系統性信號屬實：spec 撰寫管線反覆产生「忠實實現不可滿足」之驗收字面。建議：(a) orchestrator 向用戶之 run 報告中如實呈報本觀察；(b) tripwire 已上膛（見家族歸屬裁決節）——第 4 例即 halt；(c) tasks/implement 階段 rework run 與 implement run 須執行「每條驗收判据忠實可 satisfiable」自檢（T1 旗標之延伸義務，本輪再次生效）。

### rework:plan 必修範圍（production-ready 修復指引，供 orchestrator dispatch rework run；逐條＝上方裁決行展開；T14 最優先）

1. **T14/F1（blocking，最優先）**：
   - plan.md §Testing-strategy regression 行：「existing suites UNMODIFIED」改為裁決後措辭——既有 wire 表面零 delta＋全部 pre-feature 測試通過，唯一核准例外＝test_tool_boundary_errors.py 守衛矩陣之 additive 扩展（按該測試自身失敗訊息協議）。
   - plan.md 新增裁決小節（或 D-01 扩展）：(a) 核准守衛矩陣更新——REQUIRED_PARAMS＋TOOL_METHOD 新增三工具條目、stub 機制扩展至 WorkflowService 構建；**僅增不刪**：既有六條目斷言 byte-verbatim、set-equality 不弱化、surface-freeze 測試不移除不置換、新工具不排除於枚舉；(b) 明文禁止清單（規則 10 對銷點）：弱化等值斷言／移除或置換守衛測試／envelope shape 漂移——implement 階段違背＝halt 級 gate-cheating；(c) 實測背書入文：全倉唯一 set-equality 凍結＝test_tool_boundary_errors.py；e2e 側為 subset 斷言（test_streamable_http.py），additive 安全。
   - spec.md SC-005：單行 audit-trail note（SC-002 L149 風格）——合規條款重述（全部 pre-feature 測試通過；唯一核准例外＝守衛矩陣 additive 扩展、既有斷言 verbatim、禁止弱化/移除）＋矛盾來源（FR-022/A14 vs without-modification 字面）＋「判据矛盾修正而非放寬」留痕＋出處（本台賬 T14 裁決）。**本裁決明文授权此唯一 spec delta。**
   - plan.md Project Structure tests/ 塊：補列 `test_tool_boundary_errors.py  # MODIFY（T14 核准之 additive 守衛矩陣扩展）`。
   - tasks.md 下游（note 給 orchestrator）：守衛矩陣更新為獨立任務，按 003 H1 附帶先例在 tasks deliverables 列明被修改 legacy 測試之反轉理由。
2. **T15/F2**：data-model §1 stage 行＋ledger-contract §2 stage enum：11→14 值（＋precheck|metrics|retro），引 OQ-001 已採納 resolution（「期間按新值先行使用」）為據；A13 規範內容不動；plan §Observations 補 follow-up 條目：feature 收尾後經 Principle II 兩階段 propose 更新 ledger skill 契約枚舉（需用戶同意；OQ-001 prompt_fix_candidate）。不得重開 OQ-001。
3. **T16/F3**：data-model §7 aggregates 句＋surface §2.2 semantics-pins 改寫為 T16 裁決行 a/b/c 三句 participation rule；sum-consistency 定義＝per-run fold 值之和、null 跳過；SC-004 fixture 設計備註涵蓋「duration 非 null＋tokens null」記錄類。
4. **T17/F4**：ledger-contract §7 補 pre-lock 純序列（containment→stat→決定繼續才取 lock）＋TOCTOU 註明；§6 表 WORKFLOW_NOT_FOUND 行加「(stat pre-lock; zero creation)」。
5. **T18/F5**：data-model §3＋ledger-contract §6 round 行補「無既有 rounds ⇒ round MUST = 1（max(∅) := 0）；其他首輪值 ⇒ WORKFLOW_ROUND_VIOLATION」。
6. **T19/F6**：data-model §7＋surface §2.1.6 補「terminal_runs = 0 ⇒ failure_rate = 0.0（denominator 0 alongside；不執行除法）」。
7. **T20/F7**：data-model §6 表＋plan §N2 理由句改寫誠實版（窄例承認＋後果＋warning 可見性＋residual risk A12）；PROCEED 裁決不動。
8. **T21/F8**：surface §2.2 example 與 data-model §7 表 byte 對齊——補 constitution_hash/skill_version/anchor/blocked_by；notes 分歧二選一寫死（建議 §7 補 notes 行）。
9. **T22/F9**：data-model §6 corrupt 定義扩展（parse OR type-check OR envelope 契約格式違規：id regex＋type 7 值集＋stage **14 值集**）；N2 分類表原樣適用。**與 T15 同輪落地、枚舉集取 14**（否則 live ledger 自我 corrupt——實測背書已入取證基點）。替代案可接受但須明文（見裁決行）。

**rework run 自檢清單**：(a) 9/9 逐條對銷——每條 finding 在修訂後產物中有可指認落點（specify-r2 同紀律）；(b) 範圍紀律——不增刪 FR/SC、不重開 OQ-001/OQ-005/OQ-008、T14 護欄生效（additive-only 不成立→停下升級）、唯一 spec delta＝SC-005 note；(c) 交叉一致性——stage enum 三處（data-model §1／ledger-contract §2／T22 corrupt 檢查）同值 14；§2.2 example ≡ §7 表；round/failure_rate 規則 data-model 與契約逐字一致；zero-write 順序 §6/§7 一致；(d) T14 家族自檢——修訂後 plan 每條驗收/測試宣稱問一遍「忠實實現可 satisfiable 嗎」（本家族已烧兩輪，第三次即 halt）；(e) live-ledger sanity——修後 enum＋格式規則對本 feature 自身 events.jsonl（55 行）核驗零自我 corrupt。

### Follow-up register 增補（r012 新增；既有 register 行不動）

| 項目 | 去向 | 內容 |
|------|------|------|
| OQ-001 server-enum 對齊 | feature 收尾後兩階段 propose | ledger skill 契約 stage 枚舉 11→14（Principle II propose→apply、用戶同意；OQ-001 prompt_fix_candidate）——T15 裁決 |
| T14 家族 tripwire | tasks/implement gate | unsatisfiable-acceptance 第 4 例／T14 additive-only 失败／T1・T14 缺陷再報 → halt＋請示用戶（見家族歸屬裁決節） |
| 守衛矩陣任務理由 | tasks | test_tool_boundary_errors.py 修改之反轉理由列 tasks deliverables（003 H1 附帶先例） |
| T22↔T15 協調 | rework:plan 同輪 | corrupt 定義之枚舉檢查必須取 14 值集——同輪落地、自檢清單 (c)/(e) 覆蓋 |

### 裁決報告（machine-readable，交 orchestrator）

```json
{"action": "rework:plan", "round": 2, "findings": [
  {"id": "F1", "category": "spec-gap", "fingerprint": "T14", "verdict": "fix-in-rework", "deviation_reason": "spec-gap 默認 rework:specify；併入 rework:plan 單輪＋有界單行 SC-005 audit-trail note（SC-002 先例；裁決明文授权）——修復實質點全在 plan 產物"},
  {"id": "F2", "category": "plan-drift", "fingerprint": "T15", "verdict": "fix-in-rework"},
  {"id": "F3", "category": "plan-drift", "fingerprint": "T16", "verdict": "fix-in-rework"},
  {"id": "F4", "category": "plan-drift", "fingerprint": "T17", "verdict": "fix-in-rework"},
  {"id": "F5", "category": "plan-drift", "fingerprint": "T18", "verdict": "fix-in-rework"},
  {"id": "F6", "category": "plan-drift", "fingerprint": "T19", "verdict": "fix-in-rework"},
  {"id": "F7", "category": "plan-drift", "fingerprint": "T20", "verdict": "fix-in-rework"},
  {"id": "F8", "category": "plan-drift", "fingerprint": "T21", "verdict": "fix-in-rework"},
  {"id": "F9", "category": "plan-drift", "fingerprint": "T22", "verdict": "fix-in-rework", "note": "與 T15 同輪協調——corrupt 枚舉檢查取 14 值集"}
], "strikes": {"T14": 1, "T15": 1, "T16": 1, "T17": 1, "T18": 1, "T19": 1, "T20": 1, "T21": 1, "T22": 1},
"three_strike_out": false, "scope_changes": false, "user_escalation_required": false,
"family_flag": "unsatisfiable-acceptance：tripwire 上膛（第 4 例／additive-only 失败／已修缺陷再報 → halt）；家族模式觀察已呈報 orchestrator"}
```

---

## Corrections（orchestrator 側偏差、subagent 糾偏記錄）

### C1（Wave D／r038）— dispatch 摘要的 import 路徑誤導
- **偏差**：r038（T008）dispatch prompt 的驗證節示例紅寫 `No module named 'mcp_skills.workflow.ledger'`；但 tasks.md T010（L87）原文钉 service.py「Green-flips T007/T008」——same-key race 的 `appended:false`/`duplicate` 返回形是 registration-response 層契約（ledger-contract §5、data-model §1.2），只能由 WorkflowService 驅動断言；且契約文檔未钉 LedgerIO 的 Python API，凭空钉签名会令 T009 無法不改測試翻綠。
- **糾偏**：r038 run 钉 `mcp_skills.workflow.service`（子模組層級 intended red 不变）并在報告中如实揭露偏離＋三条依据——裁決采納（任務原文為準、dispatch 摘要僅為指引）。
- **learned**：orchestrator dispatch 摘要中的技術示例（import 路徑、錯誤碼等）必須要與 tasks.md/契約原文核對後才寫入 prompt；subagent 的「以你钉的 import 路徑為準」授权范围包含忠於任務原文的偏離——如实揭露即合规。

## T23 — OQ-016 absorb edits gap（T029 verification finding、r079、2026-12-31）

- **finding**：T029 験証（r079）——implement-side landings 6/6 PASS（F1-a ledger.py no-rollback docstring L73–82／F1-b lifecycle 測試 observation point L1197–1235／F2-a tasks.md §Absorb record／F3-a fold 単元 exact-key-set L1022–1059／F3-b metrics exact-shape L1132–1188），但 **OQ-016 bounded frozen-file edits 0/3 執行**：ledger-contract §6 clarification／data-model §7/§8 carrier lines／plan.md L62 comment——没有任何 batch（r037–r073）承载過它们；三重証拠（内容缺失＋`git log` 三檔仅 `e18cb77`（plan 階段）＋工作區乾淨）。OQ-016 裁決的「implement run 執行」条款从未被 fulfill。
- **ruling**：dispatch 承載 run（r080）執行三処 §Absorb 明文 specified 的 edits——**OQ-016 已授權 envelope 内**（line-level、additive-only、feature-directory-scoped、無結構重写）；属执行缺口填補、非 scope change、不触 HYPERDRIVE ON 停等条件（無需用戶停等）。r079 不自行修補＝正確（唯讀 mandate、路由属 orchestrator）。
- **behavioral impact**：none——no-rollback 規則与 exact-key-set pins 已 normatively 承載於 code/tests（F1/F3 legs PASS）；缺口属 frozen-artifact 文档对齐（correction-of-record 側）。
- **loop-close**：r080 落地 → T029 re-verification（OQ-016 的 boxer re-check 条款）→ T029 checkbox → T030 解阻（dep T029）。

### T23 補丁（scope note、r080 回報、2026-12-31）

- **note**：§Absorb L45 的 intended landing 提及「data-model §7 rule (c) **+ surface-contracts §2.2 semantics pins**」；但 OQ-016 授权明文挙挙的 bounded edits 仅三処（ledger-contract §6／data-model §7/§8／plan.md）——r080 正確未触 surface-contracts（授权 envelope 外、如実回報）。
- **ruling**：OQ-016 授权清單為 operative envelope（用戶裁決優先）；該处語义**已承載**——F3-a/F3-b 测试的 exact-key-set 断言以 §2.2-derived `CONTRACT_KEY_UNIVERSE` 構建（r070 報告：`_collect_keys(res) - CONTRACT_KEY_UNIVERSE == set()`——invented field structurally impossible）。surface-contracts §2.2 pin 不属 OQ-016 envelope；T029 re-verification/boxer-accept 若判必要、另行裁決（不阻斷 T030）。
- **r080 落地**：`265332b`（+6/−1、三檔、四処 edits 均 §Absorb wording 忠実承接、envelope 自查全 PASS、無 §Absorb 張力）。

## T24 — boxer-accept findings 記録与处置（r086、ACCEPT、2026-12-31）

- **verdict**：ACCEPT（gate-json PASS、blocking 0、無 confirmed CRITICAL/HIGH）。AP-2/3/4/5＋hermeticity 独立復核 CONFIRMED SAFE；FR/SC 閉環無 gap；容器 gate 独立重跑 GREEN（1223＋7 設計内 skip＝1230）。
- **findings（全部 recorded、non-blocking——boxer 判定无一構成 rework 理由）**：
  - **F1 MEDIUM**：ledger.py `_classify_line` 用 `.match()` vs fold.py `.fullmatch()`——尾随換行 event_id 登録侧 silent well-formed、fold 侧 corrupt、后续 id 重分配撞号無警告（触発面＝手工篡改、工具自身永不產生）。Remediation：fullmatch 或 `\Z` 錨定（単行修復候選）。
  - **F2 MEDIUM**：recovery_scan unknown-run 豁免（ledger.py L656-661）与 ledger-contract §6 run-existence 行張力、無裁決記録、測試両面皆未钉。Remediation：裁決＋補钉。
  - **F3 MEDIUM**：caller-controlled list 字段（findings/blocked_by/artifacts 元素）無界——単次多 MB 行入 ledger；spec L89 disk-exhaustion 理由句張力（但三方文檔一致排除、e9999 総数約束）。Remediation：裁決（META 辺界延伸与否）或明文豁免記録。
  - **F4 MEDIUM**：gate.py `_discover_blocks` off-by-one（L169-174）——相隣 block 誤分類 NON_TERMINAL_BLOCK（路由安全不破、全 fail-closed；破的是 reason-code 精確）。Remediation：単行修復（`continue`）。
  - **F5 MEDIUM**：duplicate-hit 路徑之 corrupt warning 無測試钉（mutant 存活、行為現狀正確）。Remediation：補一条測試。
  - **F6 MEDIUM**：`model:str` 験証拒 100% live orchestrator 実践（77/77 run_dispatched model:null）——工具上線後首次機械 dispatch 即撞拒。data-model §1.1 钉 model(str)、実現忠実；skill 鏡像 model 類型未钉（A11(d) defer 在案）。Remediation：裁決（接受 null 与否）或 skill follow-up 钉 payload 形態。
  - **F7 LOW**：路徑解析 raw exception（null-byte/symlink-loop/ENAMETOOLONG）落 _wrap blanket（無洩漏、FR-021 合規、但 untyped）。Remediation（可選）：OS 異常映射 typed 碼。
  - **F8 LOW**：空字串 feature 解析到 root 本身（containment 内、語义 odd）。Remediation：拒絶空/`.` feature（建議）。
  - **F9 設計記録**：fold 僅 envelope 級験証（data-model §6 corrupt 模型即 envelope 級、登録侧験証補位）——非缺陷。
- **処置**：全部 recorded non-blocking。**修復路由属 scope 問題**（交付判定已対 f66e737 作出、post-delivery code change 需用戶指示）——F1/F4/F5 為修復候選（単行級＋補钉）、F2/F3/F6 為裁決項（可併入 post-feature skill follow-up：F6 与 A11(d) 的 model 類型钉同一処）、F7/F8/F9 記録在案。用戶指示即可开修復 batch（修復後需容器 gate 重跑維持交付完整性）。

## T25 — r087 記賬 stage 漂移：依 A12 修復（orchestrator、2026-12-31）

- **finding**：e0420–e0424（r087 retrospective 記賬、5 行）使用 `stage="retrospective"`——不在 14 值枚舉（正確值 `retro`，OQ-001/T15）。根因：orchestrator 手寫記賬（manual shell append 路徑、無 server 驗證）；當時的 append 後驗證紀律僅查 parse＋唯一性、未查枚舉一致性。
- **impact**：若進入 committed history，任何 fold／查詢（workflow_query_metrics／fold-dependent 註冊）會將該 5 行判為 class-3 corrupt 而 fail-closed——feature 自身台賬自我 corrupt（與 PF-1 警告場景同構）。
- **adjudication**：依 ledger-contract §6 A12（「repair is manual/orchestrator decision」）原地修復為 `stage="retro"`；修復時該 5 行處 working-tree 狀態（503aa83 以來未 commit）——修復後首次進入 git history、無 committed history 改寫；記錄事件 e0425（recovery_scan）已於修復後 append。
- **follow-up**：ledger skill「append 後驗證」條款（P_L 提案 v3）延伸涵蓋枚舉一致性（stage／type 在枚舉集內）——本事件暴露的 guardrail 缺口同批閉合。

## T26 — Token budget 完全取消（用戶裁決、2026-12-31）

- **ruling**：用戶指示「cancel the tokens budget」——hyperdrive 工作流的 token budget 機制完全取消：無預算值（run／stage／feature 三級）、無超預算 halt、無累計消耗呈報。取代 2026-12-30「降為參考值、不強制」裁決。
- **scope**：tokens 仍記錄於台賬 metrics_backfilled（audit 數據；fold／metrics schema 不變——004 已交付 server 契約不受影響）。取消的是預算框架、非 metrics 記錄。heartbeat-governor skill（cron 預算暫停）為另一事項、不在本裁決範圍。
- **codification**：hyperdrive 規則 16 → 取消注記（P-H `prop-20261231-131916-bf6aad6bfad4`、v20→v21；內容 20476 B——刪除縮小 body 回落 20480 上限內、餘量僅 4 B，P2-09 拆分議題仍 open）＋summary 自動分析「預算消耗核對」移除（P-S `prop-20261231-131916-37b9ba7d415c`、v7→v8）——両案用戶同意已 apply（2026-12-31）：hyperdrive v21＋summary v8、mirror 同步入庫。
- **歷史存檔**：004 累計 burn 5,418,022（覆蓋 59/86）存檔於 retrospective.md §②；原提議值 run 40k／stage 150k／feature 600k 作廢。


## T28 — Ledger 格式修復：74 條 class-3 committed 行正規化（A12/N2、orchestrator、2026-12-31）

- **finding**：events.jsonl lines 153–390（r031–r082 會話綁定腳本、37 對 session_bound／state_transition）使用五位 event_id（e00153–e00390）——違 `^e\d{4}$`（contract.py L126；data-model §6 class-3 corrupt、T22 裁決）。根因：manual append 腳本計數器格式錯（`e{eid:05d}`）、繞過 server 驗證——與 T25 同族（manual 路徑無驗證）。**實證**：`fold_ledger` 對真實台賬 fail-closed（ServiceError、line 153 起）——feature 自身 `workflow_query_metrics` 自 r082 起全失效（交付的 server 契約行為正確、是台賬 corrupt）。
- **adjudication**：依 A12/N2（fold 錯誤路徑自身指定「repair is a manual/orchestrator decision」；HYPERDRIVE ON 自動採納建議項）——正規化 74 id（e00XYZ→e0XYZ）。依據：零撞號（4 位對應 id 不存在於台賬、實測確認）、零語義變更（440 事件全保留、順序不変、payload 不引用 event_id）、修復路徑為契約指定。全維度審計（event_id／run_id／type／stage）——唯一違規類、無其他項。
- **record**：e0437（recovery_scan）＋修復 commit；e0440 補記 4135d98 commit_landed。**guardrail 延伸候選**：append 後驗證須含 event_id 格式檢查（現僅 parse＋唯一性＋stage／type 枚舉）——ledger skill 下一次提案同批處理；根因教訓＝驗證紀律須覆蓋「manual append 路徑繞過 server 驗證」的全部 envelope 維度。


## T27 — A5 修復 batch 裁決与落地記録（orchestrator、2026-12-31）

- **mandate**：用戶指示 2026-12-31「from 1 to 3, go」——post-close Hold 項全執行。本節記録 A5（T24 findings 修復 batch）。
- **batch 構成**：r088（孫悟空、`52f71b4`：F1/F3/F4/F6/F7/F8 修復＋F2 契約明文＋F5 钉、mutant killed）＋r090（豬八戒、`ac973b9`：F7 addendum——ENAMETOOLONG 三表面收口、只包該 errno）；verifier r091（沙悟淨、唯読）；merge `b61010f`。
- **裁決（triage、HYPERDRIVE ON 自動採納）**：
  - **F2＝裁決＋契約明文、零行為改動**：recovery_scan unknown-run 豁免屬設計（recovery-time 事件職責；加 `_require_run` 破坏恢復語義）。契約 §6 clarification 行＋測試钉（ghost fold documented expected）。correction-of-record。
  - **F3＝META 2KB 邊界延伸到 list 元素**：findings/blocked_by/artifacts 毎元素 ≤2KB＋拒絕消息 echo 截斷（≤200 字元、explicit marker）＋契約 §3.7 行。honoring spec L89 disk-exhaustion 理由。**残留未裁項（記録在案、属新裁決）**：list 長度（元素個数）無界；泛用型別拒絶消息大体积回顯；ROOT_ESCAPE 消息 `feature!r` echo 延伸。
  - **F7＝included（含 r090 addendum）**：resolve 邊界 typed 映射（r088：WorkflowPathError、null-byte/symlink-loop）＋r090 実測収口三表面（register mkdir＋ledger step-0 stat＋query_metrics presence stat、後両者 ≤3.12 形态）。**只包 errno.ENAMETOOLONG**；其他 OSError（EACCES/ENOSPC/EROFS/ENOTDIR）verbatim 重抛（mask 系統錯誤代價大於收益、ENOTDIR 測試钉）。
  - **F9＝無動作**（fold envelope 級験証即 data-model §6 模型、設計記録）。
- **verification（r091）**：VERIFIER PASS——F1–F8＋addendum 全 CONFIRMED（52 攻撃腿：51 直接 PASS＋1 探測阈値誤報復核為非缺陷）；host suite 1268 passed；守衛矩陣零 diff＋41 passed；契約 strictly bounded（L36/L75 原文核験）；commit identity 核験（僅両 commit、无私货）。
- **容器 gate（Constitution I）**：
  - batch 树：**GREEN**——1261 passed＋7 by-design skipped＝1268、0 failed、exit 0、鏡像 `d26cea0691f8`（--no-cache）。**陳舊鏡像事故**：首跑 `make test` 鏡像树 predates r088（false-green [100%] 風険）——内容標記核験 verdict 前抓获；OQ-018＋backlog P3-09。
  - 合并树（`b61010f`、含並行 actor 48a861d store 変更）：**GREEN**——1267 passed＋7 skipped＝1274、0 failed、exit 0、鏡像 `95d1dc6ca45c`（--no-cache）。整合態交付完整性維持。
- **並行 actor 記録**：run 期間並行会话推進 master（630e7da mirror v23、48a861d store body-size limit 功能、c9dc315 mirror v24＋parallel-exec v2）——非本会话産物；merge 干净整合（与 A5 檔零交集）；合并树 gate 覆蓋整合態。
- **残留事項（如実）**：上述 F3 三項；README「Project layout」樹未列 workflow 套件（T026 既存 carry-over）；gate 運行紀律：pytest 9.2 `-qq` 抑制摘要行——gate 証拠用 `-o addopts=""`；鏡像新鮮度紀律（OQ-018）修复前維持「判定前核験鏡像内容」。
- **交付完整性**：修復後容器 gate 重跑＝交付判定継続有效；master 未 push。
