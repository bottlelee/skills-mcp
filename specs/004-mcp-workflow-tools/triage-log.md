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
