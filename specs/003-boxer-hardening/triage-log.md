# Triage Log — 003-boxer-hardening

> 依 `speckit-triage` skill v2 維護。Append-only：歷史行不得改寫或刪減；每輪裁決逐條追加。
> 行格式（skill 規定四欄）：`日期 | stage | fingerprint | verdict`。
> Strike 計數 ＝ 台賬中同指紋列出的次數；達 3 → 三振出局（停止自動推進、請示用戶）。
> 指紋＝stage + Target（正規化到路徑/符號級，**不含行號**）+ 根因關鍵詞。同義改寫視作同一指紋。

## 指紋方案（fingerprint scheme — matching key）

| ID | 指紋描述符（正規化 target + 根因） |
|----|-----------------------------------|
| H1 | `spec.md#SC-002 × spec.md#FR-003 + tests/integration/test_dependency_guard.py::test_dependencies_are_scope_local` — unsatisfiable-acceptance: dangling-seed 正當 create 路徑 vs same-scope strict-reject |
| H2 | `spec.md#FR-003+FR-004+A1 × specs/002-delete-dependency/spec.md#edge-case-dangling-dep` — reversal-without-migration: 反轉已交付 dangling-allowance 契約而無兼容/update-path 條款 → 存量軟死鎖 |
| M1 | `spec.md#FR-010 × spec.md#edge-case-cap-accounting + src/mcp_skills/service.py::_propose_delete-companion-loop` — cap-count ambiguity: unresolved 口徑未定 + 錯誤碼未定 + forced companion-set fail-before-store 缺失 |
| M2 | `spec.md#FR-002 × spec.md#US1-SC3-force-delete` — companion-exist semantics undefined: discard/expire mid-flight → 無人負責的存量 dangling edge |
| M3 | `spec.md#FR-005+FR-006+FR-007 × constitution#Principle-II-permanent-retention` — undeclared-deviation: operator opt-in 正數 keep-days vs 「permanently retained」無條件措辭，無 deviation 宣告條款 |
| M4 | `spec.md#FR-019+A7+SC-008` — ipv6-loopback-gap + missing upgrade note: loopback default 僅 IPv4 字面、雙棧 CI flaky、升級部署無 migration/release-note 要求 |
| M5 | `spec.md#FR-001 × src/mcp_skills/service.py::_dependents_of + store/skill.py::split_markdown` — lossy-recomputation: unparseable stored skill 被 silent-skip → delete protection 對其不可見（Principle VI/SC-001 絕對化承諾建立在會吞 skill 的計算器上） |
| MO1 | `spec.md#US1-local-SC5 × traceability-matrix-F2` — unnumbered apply-time-dependency-disappearance coverage |
| MO2 | `spec.md#FR-004 × A8-machine-matchable` — apply-time dependency error code family unspecified |
| MO3 | `spec.md#NFR-002-seven-defenses × tests/` — regression-guard coverage unverified（= boxer UV-1，合併追蹤） |
| UV3 | `src/mcp_skills/service.py::_propose_restore(ingestion-seam)` — restore 是否為繞過 depends_on validation 的唯一入庫縫 |
| UV4 | `tests/e2e(CI)#SC-008-dual-stack` — IPv6/雙棧 CI 穩定性實跑驗證 |
| UV5 | `spec.md#A3-cap×size-disk-bound` — F3 上界數字未經真實部署負載驗證 |

（UV2 未立指紋：triage 階段已以源碼證據自行 resolutions——見下方裁決行。）

## Round: boxer-check-specify r1 → triage（2026-12-24）

```
日期        | stage                  | fingerprint      | verdict
2026-12-24 | boxer-check-specify-r1 | H1               | strike=1 必修 fix_now@specify-round2 — SC-002 與 FR-003 驗收矛盾實證成立（_seed L19–27 走 propose+apply 正當路徑且 assert p["ok"]；L139 跨 scope dangling seed 必被拒）。採 boxer remediation：SC-002 改 happy-path+named-except 措辭、Edge Case L147 補 scope-locality seeding 改法、legacy 測試按名列舉與反轉理由入 tasks deliverables。
2026-12-24 | boxer-check-specify-r1 | H2               | strike=1 必修 fix_now@specify-round2 — 002 L67/L115 dangling-allowance 為已交付書面契約；反轉無遷移/兼容條款 → body-only update 亦被 VALIDATION_ERROR 拒、存量 skill 軟死鎖（OQ-001 明文移交本 gate）。採 boxer 全文插入 FR-023（base-version grandfathering + non-blocking warning 列舉 unresolved legacy ids + index/list surface 存量 edges；新建 dangling 仍 hard reject），並同步修訂 A1/L15/L27/Key Entities 措辭一致性。無需數據遷移腳本。
2026-12-24 | boxer-check-specify-r1 | M1               | strike=1 必修 fix_now@specify-round2（部分移交 plan） — (a) unresolved＝非終態、明含 expired-marked-unpruned；(c) cap 計算＝existing-unresolved＋本次將建立、单次 propose 為計數與 fail-before-store 原子單位（含 force-delete companion set，摧毀 half-set 即拒整組）。(b) 錯誤碼定名依 A9 先例移交 plan，但 FR-010/A8-A9 需明記其為新 machine-matchable 契約以消除 active-cap vs pending-cap 歧義。
2026-12-24 | boxer-check-specify-r1 | M2               | strike=1 必修 fix_now@specify-round2 — triage 證據確認現行 delete apply（service.py ACTION_DELETE 路徑）僅驗 base_sha、完全不檢查 companion，故 FR-002「confirm exist」確為新語義且必須寫死：apply-time 序列化邊界內重算 dependents，每個 currently-active dependent 須有已 applied 或 live-pending companion 覆蓋，否則 DEPENDENCY_REQUIRED 點名 uncovered；US1 SC3 補 mid-flight discard Given/When/Then。boxer 建議本批收編——採納（Principle VI 閉環宣稱真實性）。
2026-12-24 | boxer-check-specify-r1 | M3               | strike=1 必修 fix_now@specify-round2 — FR-005/006 正數 opt-in 與 constitution II「permanently retained」衝突而 spec 無 deviation 宣告（Out-of-Scope L257 禁改 constitution）→ F4 文檔信任破產重演風險。採納：FR-007 擴充或新 FR，要求 operator-facing retention docs 誠實宣告正數保留＝顯式 operator consent 偏離永久保留保證、隨 knob 文檔同 ships。不動 constitution、不動默認。
2026-12-24 | boxer-check-specify-r1 | M4               | strike=1 必修 fix_now@specify-round2 — FR-019/A7「127.0.0.1」字面排除 ::1、SC-008「loopback unaffected」於雙棧 CI flaky/false-green、無 upgrade note。採納：loopback default 涵蓋 127.0.0.1+::1（dual-stack where available）、override MAY bind either family、upgrade docs MUST note 舊 network-exposed 部署需顯式配置；SC-008 補 IPv6 loopback connectivity trial。
2026-12-24 | boxer-check-specify-r1 | M5               | strike=1 必修 fix_now@specify-round2 — 證據成立：service.py::_dependents_of `except ValueError: continue` ＋ store/skill.py split_markdown fm={} 靜默降級 → frontmatter 損壞之 active skill 對 dependents 計算不可見、其刪除目標照樣放行。採納 boxer remediation（depend-on-unseen 但 fail-closed 條款無辯論空間）：FR-001 補「recomputation MUST treat unparseable stored skills as potentially dependent — fail closed naming them，或顯式文件化排除；silent skip 不相容」；FR-013 扩為 presence + validator re-run。
2026-12-24 | boxer-check-specify-r1 | MO1              | strike=1 記錄並吸收 fix_now@specify-round2(minor) — US1 local SC5（apply-time dependency 消失）無編號 SC、traceability F2 列僅指 SC-001；一行修訂（補編號 SC 或明示涵蓋）隨 r2 順手收編，避免下輪 gate 復報累積 strike。
2026-12-24 | boxer-check-specify-r1 | MO2              | strike=1 記錄並吸收 fix_now@specify-round2(minor) — FR-004 apply-time 錯誤碼未指定 vs A8 machine-matchable；補「actionable dependency-family code，定名依 A9 移交 plan」一行。
2026-12-24 | boxer-check-specify-r1 | MO3              | strike=1 記錄不阻塞 route@plan/tasks — NFR-002 七項 defenses guard 覆蓋面逐項核對＝plan 階段產出覆蓋矩陣；缺口補 guard test（tasks deliverables）或降格 NFR-002 措辭。triage seed evidence：tests/ 中有明確測試對應者僅 path-traversal（test_review_regressions.py）與 HTTP fail-closed auth（test_boxer_fixes.py, e2e/test_sse.py）；constant-time comparison、uuid4 proposal id、metadata 2KB cap、difflib shim、BEGIN IMMEDIATE/WAL apply 語義未見命名 guard（grep 為 provisional，plan 階段為準）。合併 UV-1。
2026-12-24 | boxer-check-specify-r1 | UV2(no-fp)       | resolved-by-triage-evidence — 實讀 service.py ACTION_DELETE apply 路徑：僅驗 base_sha256、無任何 companion 檢查，且現有測試只走 companions-first 順序 → 002 現行允許 delete apply 先於/獨立於 companion。此結論直接供 M2 的 FR-002 修訂起草；無需另行 follow-up。
2026-12-24 | boxer-check-specify-r1 | UV3              | strike=1 記錄不阻塞 route@plan — restore path 是否為繞過 depends_on validation 的唯一入庫縫：plan 階段確認；M5 修訂（FR-001 fail-closed + FR-013 validator re-run）落地後此縫的爆破半径已收斂，plan 僅需驗證 sufficiency。
2026-12-24 | boxer-check-specify-r1 | UV4              | strike=1 記錄不阻塞 route@implement — IPv6/雙棧 CI 上 SC-008 穩定性：SC-008 文字修訂已入 r2（M4），實測由 implement 阶段 container gate（Principle I）覆蓋；容器實跑發現 flaky 再另行路由。
2026-12-24 | boxer-check-specify-r1 | UV5              | strike=1 記錄不阻塞 route@plan — F3 cap(500)×~100KB 上界為推算值未經真實部署驗證：boxer 標 non-blocking；plan 加負載 sanity check（或於 implement e2e 以縮小 cap 模擬溢出）即可。
```

### 本輪裁決匯總

- **Action**: `rework:specify`（round 2）。7/7 findings（2 HIGH + 5 MEDIUM）全數必修且皆為 spec 產物級缺陷——無設計層（plan）、拆解層（tasks）或代碼層（implement）回退需求；不另開 clarify 輪（boxer remediation 已給 production-ready binding text，HYPERDRIVE ON 下無用戶澄清可用，亦不需要）。
- **Dismissed**: 0（全部 findings 經 triage 取證屬實，含 H-1 機制級驗證與 M-2 現行代碼前提確認）。
- **三振狀態**：所有指紋均為首次出現（strike=1），無出局項。

## Follow-up / routed items register（非本輪必修，供 orchestrator 追蹤）

| 項目 | 去向 | 內容 |
|------|------|------|
| MO3/UV-1 | plan + tasks | NFR-002 七項 defenses guard 覆蓋矩陣；缺口補 guard test 或降格措辭（seed evidence 見上） |
| UV3 | plan | 確認 restore path 為唯一繞過 depends_on validation 的入庫縫，驗證 FR-001/FR-013 修訂 sufficiency |
| UV5 | plan | F3 cap×size disk-bound 負載 sanity check |
| H1 附帶 | plan + tasks | 按名列舉encode superseded dangling-allowance 之 legacy 測試（初查半徑：test_dependency_guard.py L133–148；unit/test_skill_dependencies.py 為 invalid-value 反例、預期不受影響，plan 為準）；任何修改之 legacy 測試須在 tasks deliverables 列明反轉理由 |
| M1(b)/MO2/H2/M5 定名類 | plan | FR-010 pending-cap 錯誤碼定名（新 machine-matchable 契約）、FR-004 apply-time code family、expired-state representation、FR-023 grandfathering 之實作表徵——均依 A9 先例 plan 定名不改行為契約 |
| UV4 | implement | SC-008 IPv6/雙棧容器實測（container gate 內） |

## Round: boxer-check-specify r2 → triage（2026-12-24，round 2 裁決）

> 取證基點（全部實讀複核）：spec.md @ HEAD（7f5514f 修訂後、working tree clean）；
> service.py `_dependents_of` try/except continue（L508–513）、`_propose_restore`（L603–620，content=None＋diff＝佔位符 "(content taken from archive at apply time)"、零 depends_on validation）、ACTION_RESTORE apply 路徑（L761–772：僅存在性+cap 檢查後 `restore_skill` 直寫 archive bytes，全程零依賴驗證）、`_invalidate_siblings`（L825–832）於 apply() L667 **每 action 無條件觸發、先於 _do_apply**；
> tests/integration/test_dependency_guard.py 全文（L139 cross-scope dangling seed 註釋自認 "dangling but allowed"＝encode 002 allowance 之 legacy test——H1 closure 的 SC-002 named-except + Edge Case L147 seeding 指引與實測吻合，closed 屬實；L200–217 `test_restore_preserves_depends_on` 恰走零驗證 restore 路徑）；
> grep tests/ `depends_on`＝59 處（與 boxer 計數一致），**無任何現有測試走「update 保留 dangling entry」或 FR-023 warning/exemption/surface 路徑**；src/ 零 "dangling/grandfather" 字樣（實作尚未開始，屬預期）；
> specs/002-delete-dependency/spec.md Edge Cases＋Assumptions 原文確認 dangling-at-create allowance → 「旧 archive 携 depends_on:[ghost]＝002-era 合法产物」前提成立（R2-M3 exploit premise ✓）；
> boxer-findings.md F1–F9 各含單條 Trigger——SC-001「9/9 documented attack triggers」之錨定集合＝該 9 條，**apply-time dependency-disappearance 變體不在其中** → L223 traceability "SC-001 covers the apply-time dependency-disappearance scenario 5" 為虛聲稱（MO1 誤修判定之關鍵證據）。

### 指紋方案增補與 matching 裁決（r2；上文歷史表不改寫，本節為準）

| ID | 指紋描述符（正規化 target＋根因） | r2 matching 裁決 |
|----|-----------------------------------|------------------|
| R2-H1 | `spec.md#SC-list × spec.md#US1-independent-test + spec.md#FR-023` — acceptance-gap：grandfathering 保證（preservation＋warning＋apply-exemption＋surface）零驗收覆蓋，實作漏 exemption/warning/surface 時 delivery gate 全綠、存量軟死鎖無聲復活 | **新指紋，strike=1**。boxer 授權 triage 裁決 matching；判「與 H2 非同一指紋」——Target 不相交（H2＝FR-003/FR-004/A1 需求文本 × 002 dangling allowance；R2-H1＝驗收層 SC/US1-test/traceability/tests）、根因不同（contract-reversal-without-migration vs guarantee-shipped-without-verifiable-acceptance）。**標記 downstream-of H2**：其後任何「硬化保證無可紅測試」同類缺口再出現，按系統性復發處理、升請示用戶，不因 nominal strike 低而放行。 |
| R2-M1 | `spec.md#FR-002 × spec.md#FR-001(fail-closed) + service.py::_dependents_of` — cross-FR binding：dependent 重算語義未綁定 FR-001 fail-closed → forced-delete 可能 base 在 undercounted dependent set 上放行 | **新指紋，strike=1**。與 M5/R2-M2 相鄰但獨立：M5 是 FR-001 條款內部漏洞，本條是 FR-001↔FR-002 跨條款語義統一缺失（Target、根因皆異）。 |
| R2-M2 | （併入 **M5**）`spec.md#FR-001 × service.py::_dependents_of` — fail-closed mandate 選択支化（escape hatch），skip＋README 文檔即合規，原 exploit 照樣成立 | **M5 recurrence → strike=2**。判同指紋理由：正規化 Target 相同；end-state failure 與 M5 r1 完全同類（unparseable dependent 逃逸 delete protection）；r2 dash 條款是 M5 mandate 自身的殘餘而非獨立新缺陷——「部分合規的修復」計為復發正是指紋機制的用途。**Provenance（自我修正，誠實鏈條）**：選択支文字「— or exclude those candidates through explicitly documented behavior」源出 triage r1 裁決行本身（上方 M5 行「fail closed naming them，或顯式文件化排除」）；boxer 抓獲的是 triage 自己制造的漏洞，r2 收緊為無條件 fail-closed＋文檔義務附着＋測試義務。 |
| R2-M3 | （併入 **UV3**）`service.py::_propose_restore + service.py#ACTION_RESTORE-apply-path` — restore ingestion seam 實證可爆破：placeholder-diff consent（用戶看不到真實內容）＋全程零 depends_on validation → post-restore grandfathering 洗白/軟死鎖兩難，FR-023 "by any path" absolutism 為假 | **UV3 recurrence → strike=2**。r1 UV3 裁決「M5 修訂落地後此縫的爆破半徑已收斂」被證偽——FR-004/FR-023 語句根本不覆蓋 restore action；triage r1 誤判如實記錄。與 H2 非同一指紋（H2＝契約反轉無遷移；本條＝入庫縫無驗證）。 |
| MO1-fix | （上方 MO1 指紋）`spec.md#US1-local-SC5 × traceability-matrix-F2` — **誤修復發**：r2 traceability F2 列改稱 "SC-001 covers the apply-time dependency-disappearance scenario 5"＝虛假交叉引用；性質由 missing coverage 升級為 false claim | **MO1 recurrence → strike=2**。r3 必修且僅二擇一合法收口：新增編號 SC 錨定 US1 scenario 5，或給出不宣稱覆蓋的誠實映射；同時撤回虛聲稱。 |

### r2 裁決行

```
日期        | stage                  | fingerprint      | verdict
2026-12-24 | boxer-check-specify-r2 | R2-H1            | strike=1（新指紋）必修 fix_now@specify-round3 — FR-023 preservation 保證零驗收覆蓋實證成立（SC-001 錨定 findings 9 triggers 全属拒绝路径；US1 Independent Test L19 僅列 F1+F2 攻击序列；tests/ 59 处 depends_on 引用無一走 update-preserve-dangling/warning/exemption/surface 路徑；L139 seed 按 L147 改寫亦不產生 legacy-base preservation 覆蓋）。採 boxer remediation：US1 新增 acceptance scenario（stored base 携 pre-feature dangling [ghost]→update byte-identical preserve→propose 成功＋non-blocking warning 列 ghost→apply 經 FR-004 exemption 通過且 skill functional；index/list surface surfaced legacy edge）＋新增編號 SC（例 SC-011：両 backend shipped tests 覆蓋 propose-warning＋apply-exemption＋surface，且含可紅性條款「移除 base exemption 必使 seeded legacy-base 測試轉紅」）＋traceability F2 列改指此 SC＋US1 Independent Test 擴充 preservation path。NFR-001 L212 泛則被 boxer 正確反駁：無編號 SC／fixture 指引／可紅測試＝不構成驗收契約。
2026-12-24 | boxer-check-specify-r2 | R2-M1            | strike=1（新指紋）必修 fix_now@specify-round3 — FR-002 L163「recompute dependents」對 unparseable stored skill 處理零字、與 FR-001 fail-closed 無共用語義聲明；force-delete scope 内含 unparseable candidate 時可沿放寬版 helper（_dependents_of except ValueError: continue，實讀確認）偷懶解讀 → c 不可見→無 companion 義務→apply 放行→直接違反 FR-002 自帶的 "No apply may leave behind a dangling dependency edge that the user did not consent to"。採 boxer remediation 全文：FR-002 尾部追加「The dependent recomputation in this FR and in FR-001 MUST share identical semantics, including FR-001's fail-closed treatment of unparseable stored skills; a forced delete whose scope contains unparseable candidates MUST likewise fail closed naming them rather than proceeding on a possibly undercounted dependent set.」——與 R2-M2 修訂必須同一輪落地（R2-M2 移除選択支後本綁定才指向无条件語義；revise subagent 須一次性套用、不得只取其一）。
2026-12-24 | boxer-check-specify-r2 | M5(R2-M2)        | strike=2（recurrence，自 r1）必修 fix_now@specify-round3 — FR-001 L162 dash 條款選択支逃生門（「— or exclude those candidates through explicitly documented behavior」）使 skip＋README 一句排除声明即字母合規、M5 黑洞 live；unparseable-dependent-delete 不在 SC-001 9 triggers 內故無 gate 可抓；同句尾 "silent skipping is incompatible…" 与選択支自身矛盾。**自我修正 provenance**：此文字出自我（triage r1 verdict M5 行），本輪收緊並如實記錄——指紋機制如設計運轉。採 boxer remediation：dash 條款改寫為文檔義務附着於 fail-closed 路径而非替代項（"…MUST fail closed with an actionable error naming them. This fail-closed behavior MUST be stated in operator-facing documentation (a documentation duty, not an exemption permitting exclusion from recomputation); silent skipping is incompatible…"）＋測試義務：seeded unparseable skill declares dep on delete target→刪除被拒且點名（入 SC-001 延伸或新 SC）。**三振警戒：r3 boxer gate 若再報同条款漏洞＝strike 3 → halt＋請示用戶。**
2026-12-24 | boxer-check-specify-r2 | UV3(R2-M3)       | strike=2（recurrence，自 r1）必修 fix_now@specify-round3 — restore ingestion seam 兩重實證：_propose_restore placeholder diff＝用戶 consent 時看不到真實內容（且與 NFR-003「full-diff shown」張力，屬既存缺陷另路）；ACTION_RESTORE apply L761–772 直寫 archive bytes 零 depends_on validation；旧 archive（002-era dangling allowance 合法产物）携 [ghost] → propose restore → consent → apply → active store 带未験证 dangling edge 复活。post-restore 両難：(a) exemption 覆蓋→洗白＋"by any path hard refusal" 為假；(b) 不覆蓋→body-only update 撞硬拒、H2 軟死鎖在 restore-over 類存量精確复発。FR-023 warning/surface machinery 全挂 "update proposal" 語句、restore propose 一項都不触發。**裁決採 boxer option (i)**（堵縫＋保留 absolutism）：「Restoring an archived version whose `depends_on` declares a same-scope id that does not exist MUST be refused at apply time inside the serialization boundary with an actionable dependency-family error.」 Placement guidance（triage 調整，非语义変更）：hook 首選 FR-013（restore revalidation 家族——restore require target absent ⇒ archive 全部 entries 於再入庫時屬 newly declared，與 Key Entities「every *newly declared* edge is verified」及 FR-004 base-exemption 語義（無 stored base）自洽），FR-023 absolutism 句加交叉引用；配套 US5 scenario＋SC/traceability 覆蓋。**A6 interaction**：digest 缺失之 proceed-with-warning 路径不變，本驗證与 digest  Presence 无关一律適用；錯誤碼 identifier 依 A9 先例 plan 定名不改行為契約。Option (ii)（縮範圍删 "by any path"）被駁回——那会使 r1-HIGH 修復的 absolutism 承諾破產且放行洗白路径。**三振警戒：r3 再報同縫＝strike 3 → halt＋請示用戶。**
2026-12-24 | boxer-check-specify-r2 | MO1              | strike=2（recurrence，自 r1；誤修）必修 fix_now@specify-round3 — traceability F2 列 L223 現声稱 "SC-001 covers the apply-time dependency-disappearance scenario 5"＝虛假交叉引用：SC-001 錨定 boxer-findings.md 的 9/9 documented triggers（F1–F9 各一条），disappearance 變體不在其中；比 r1 的 missing coverage 更糟（false claim）。修法二擇一且不得再以「明示涵蓋」分支走捷徑：(a) 新增編號 SC 錨定 US1 scenario 5 apply-time dependency-disappearance refusal（建議——該分支已失敗一次）；(b) 诚实映射（不宣稱 SC-001 覆蓋，改列明其實際承載途徑）；两案皆 MUST 撤回 L223 虚聲称。**三振警戒：r3 gate 若再報＝strike 3 → halt＋請示用戶。**
2026-12-24 | boxer-check-specify-r2 | O1(no-fp)        | fix_now@specify-round3(minor，absorb) — Edge Case L145 serialization-boundary 列舉漏 FR-010 pending-cap count；補進列舉（与其 fail-before-store atomicity 一致，呼應 r1-M1 裁決），零成本。實作層 how（sqlite cap count+insert 是否同一 BEGIN IMMEDIATE 事務）→UV-a route@plan。
2026-12-24 | boxer-check-specify-r2 | O2(no-fp)        | split — (a) fix_now@specify-round3(minor)：FR-023 surface 義務「(index output or list-skills response)」英語真 Ambiguous，钉死为「in at least one machine-readable surface (named at plan stage), with equivalent information on both backends per NFR-004」；(b) route@plan（register）：byte-identical 比較語義 plan 钉死為 entry 級（boxer 攻撃過 representation-change 走私：entry 級守得住；list-serialization 級＝usability bug 非 security hole）。
2026-12-24 | boxer-check-specify-r2 | O3(no-fp)        | split — (a) fix_now@specify-round3(minor)：一句 definitional sentence 枚舉 terminal proposal states 全集（含 invalidated，service.py L830 實證存在）并定義 live-pending＝status pending——FR-010 unresolved counting 与 FR-002 companion liveness 両处受益；(b) UV-b route@plan（register）：核 `_invalidate_siblings` 是否对所有改 content 的 apply 路径触發。triage seed evidence：現行代碼於 apply() L667–668 **每 action 無条件、先於 _do_apply** 觸發、keyed on same skill_id；FR-011 ordering fix（invalidation 延后至成功 apply） MUST 保持「每次成功 apply 必触發」不变量；plan 阶段逐路徑確認後方可依賴 sibling-invalidation 堵 companion-liveness 縫。
2026-12-24 | boxer-check-specify-r2 | O4(no-fp)        | absorbed — MO1 誤修 strike=2 処理已併入上方 MO1 裁決行，無獨立動作项。
2026-12-24 | boxer-check-specify-r2 | UV-a             | route@plan（新 register 項）— sqlite pending-cap count＋insert 是否同一 BEGIN IMMEDIATE 事務内：plan 確認事务邊界；若否→tasks 補 guard（与 O1 spec 列舉修訂配对）。
2026-12-24 | boxer-check-specify-r2 | UV-c             | **裁決＝split**：security 半（restore apply-time depends_on validation）**入本批**，経 R2-M3 option (i) 落地（見上）；display 半（placeholder-diff vs Principle II FULL diff，既存缺陷、spec L264「defects outside F1–F9 → follow-up batch」规则所摄）**不入本批**→follow-up register＋r3 MUST 加 explicit out-of-scope note（ honest scoping：acknowledge restore propose 現示 archive placeholder，full-diff-at-propose route to follow-up），使 NFR-003「propose → full-diff shown → consent → apply」張力被誠實記錄而非 silence 掩埋。
```

### 本輪裁決匯總（r2）

- **Action**: `rework:specify`（round 3）。必修 6 項（R2-H1、R2-M1、R2-M2/M5 recurrence、R2-M3/UV3 recurrence、MO1 recurrence、O1+O2a+O3a minor absorb）；r1 closure 覆核：H1/M1–M4/MO2 CLOSED（H2 mandate 文本達成、其驗證缺口另立 R2-H1），與 boxer 摘要一致。Dismissed: 0。**無三振項**——但 M5=2、UV3=2、MO1=2，三者均距出局一步：r3 必修範圍逐條以「可紅測試／无条件条款」收口，boxer r3 gate 若再報任一項＝三振 → 立即 halt、請示用戶（接受風險／按案回修／终止任務），不自動降級繼續。
- **Strike 現況**（計數台賬同指紋列出行）：H1=1(closed)・H2=1(closed-mandate)・M1=1(closed)・M2=1(closed)・M3=1(closed)・M4=1(closed-text)・**M5=2⚠**・MO1=**2⚠**・MO2=1(closed)・UV3=**2⚠**・UV4=1(route@implement)・UV5=1(route@plan)・R2-H1=1(new)・R2-M1=1(new)。

### specify-round3 必修範圍（production-ready 文字邊界，供 orchestrator dispatch revise subagent）

1. **FR-001 L162 dash 條款**：删選択支、改無条件 fail-closed＋文檔義務附着＋可紅測試義務（R2-M2/M5，採 boxer 原文；provenance 自我修正已入台賬）。
2. **FR-002 L163 尾部**：追加 FR-001↔FR-002 identical-semantics 綁定句（R2-M1，boxer 原文逐字）。与第 1 條同一輪、不可拆。
3. **US5/restore**：option (i) apply-time refusal 條款入文（首選 hook FR-013＋FR-023 absolutism 句交叉引用）＋US5 scenario＋SC/traceability 覆蓋；A6 interaction note；identifier 依 A9 移交 plan（R2-M3/UV3）。
4. **FR-023 驗收閉環**：US1 新增 preservation acceptance scenario＋新編號 SC（両 backend、propose-warning＋apply-exemption＋surface、可紅性條款）＋traceability F2 列改指＋US1 Independent Test 擴充（R2-H1）。
5. **MO1 收口**：撤回 L223 "SC-001 covers…"；新增編號 SC 錨定 US1 scenario 5（建議）或誠實映射（二選一，禁止再走「明示涵蓋」捷徑）。与第 4 條的 traceability F2 列修改须協調一致但**兩個指紋不得合併表述**（R2-H1＝FR-023 preservation 覆蓋；MO1＝disappearance 覆蓋）。
6. **Minor absorbs**：L145 serialization-boundary 列舉補 FR-010 pending-cap（O1）；FR-023 surface 義務钉死 "at least one machine-readable surface (named at plan stage), equivalent information both backends per NFR-004"（O2a）；terminal-states/live-pending definitional sentence（O3a）。
7. **Out-of-scope note**：restore placeholder-diff vs Principle II FULL diff 既存缺陷 honest scoping（UV-c display 半，boxer/L264）。

### Follow-up / routed items register — r2 增補（extends 上方 r1 register；r1 行不改寫）

| 項目 | 去向 | 內容 |
|------|------|------|
| UV-a | plan | sqlite pending-cap count＋insert 事務邊界確認（同一 BEGIN IMMEDIATE？）；否→tasks 補 guard test（配 O1 spec 修訂） |
| UV-b | plan | `_invalidate_siblings` 對所有改 content apply 路径触發性逐路徑核驗（seed evidence：現行 L667–668 每 action 无条件、先於 _do_apply；FR-011 ordering fix MUST 保持每次成功 apply 必触發）——plan 確認前不得依賴 sibling-invalidation 堵 companion-liveness |
| UV-c(display) | follow-up batch（register） | restore propose placeholder-diff → full-diff-at-propose；r3 加 explicit out-of-scope note honest-scoping；不屬 F1–F9、L264 规则所摄。UV-c(security) 半已入本批＝R2-M3 option (i) |
| UV-O2b | plan | FR-023 byte-identical 比較語義钉死為 entry 級（representation-change 走私攻击已由 boxer 評估：entry 級守得住；list-serialization 級＝usability bug） |
| MO3/UV-1・UV5・H1 附帶・定名類 | （r1 register 不变，維持 plan/tasks/implement 路由） | NFR-002 guard 矩陣、F3 cap×size sanity、legacy 測試反轉理由列舉、A9 定名类——無變化；R2-M3/MO2/R2-H1 新錯誤碼一律併入既有「plan 定名」行 |
| UV4 | implement | （不变）SC-008 雙棧容器實測 |

## Round: boxer-check-specify r3 → triage（2026-12-24，round 3 轻量登録裁決 — gate PASS 後）

> 取證基點（全部實讀複核，spec.md @ HEAD `0a55ea3`、src/ working tree clean）：
> local.py `restore_skill` L469–474 實證——`depends_on = None; if "depends_on" in fm: try: extract_depends_on(parsed) except ValueError: depends_on = None`，archive depends_on 解析失敗時全部宣告邊無聲丟棄後經 build_canonical 寫入 active store；sqlite.py `restore_skill` L452 raw-copy `row["content"]` 零 parse → 両 backend diverge 屬實；
> FR-013（L188）僅覆蓋「declares a same-scope id that does not exist」之 apply-time refusal，對「声明本身破損、提不出 id」零字；SC-014（L258）同為 existence-only 錨定；Key Entities Declared dependency（L237）於 restore ingestion parse-failure 沉默——boxer F-R3-01 spec-gap 描述與 HEAD 文本吻合；
> `parse_depends_on_value`（store/skill.py L144–167）對非 list／非 str entry／invalid slug 均 raise ValueError → propose 路徑（FR-003 同一函數族驗證）確實難以注入破損值，殘餘入口＝legacy/corrupted archive——與 boxer depend-on-unseen 可達性評估一致；
> surface 措辭三變體確認：US1-s6 L28 "the index or list-skills surface is queried" × FR-023 L210 "at least one machine-readable surface (named at plan stage)" × Key Entities L237 "surfaced for operator repair in index/list output"；
> L271 out-of-scope note 僅引 Principle II's "show the FULL diff to the user"、未点名 NFR-003；NFR-003（L216）自身帶 (Principles II/IV) 引用鏈可達、substance 俱在——與 boxer F-R3-03 描述一致；
> status vocabulary ledger 獨立 grep 複核：src/ 全量 status literal 僅 {pending, applied, discarded, invalidated, expired}，無第六狀態字串（pruned=event 非 stored status）——Key Entities L236 定義句與代碼四方一致屬實。

### 指紋方案增補與 matching 裁決（r3；上文歷史表不改寫，本節為準）

| ID | 指紋描述符（正規化 Target＋根因） | r3 matching 裁決 |
|----|-----------------------------------|------------------|
| R3-F01 | `spec.md#FR-013 × src/mcp_skills/store/local.py::restore_skill(extract_depends_on-silent-drop)` — **unparseable-dependency silent-drop at restore ingestion**：archive depends_on 結構性破損 → local 提取失敗 silently 重寫為無依賴、宣告邊蒸發＋両 backend parity break；FR-013/SC-014 對「提不出 id」子路徑零覆蓋 | **新指紋，strike=1；非 M5/UV3 recurrence**（boxer 明確建議新指紋候選、matching 裁決權在 ledger——獨立核對後採納其結論但理由自證如下）。①vs **M5**：Target 不相交——M5＝`service.py::_dependents_of` 刪除側 dependents 掃描器吞 unparseable skill（end-state＝undercounted dependent set → delete 放行，dangling 逃逸）；R3-F01＝restore ingestion 寫入側在驗證面前丟棄破損声明（end-state＝宣告邊消失、歷史引用丢失），非同一掃描路徑亦非同一 end state；且 M5 r2 recurrence 的性質是 FR-001 mandate **自身條款**的選択支逃生門，R3-F01 不是該條款逃逸而是相異函數＋相異入庫子路徑的覆蓋零字。M5 收口文字（FR-001 L164 無条件 fail-closed＋SC-011）已逐字在 HEAD、boxer r3 grep 零残留——其閉環與本條互不遮蔽。②vs **UV3**：大縫同源（restore ingestion seam）但缺陷不同——UV3 exploit chain＝archive 携可提取之 dangling id [ghost] → restore 路徑零 validation → post-restore 洗白/軟死鎖；其收口＝FR-013 apply-time refusal **對可提取但未解析成功的 id**（L188 逐字＋A6 三重钉死 L94/L188/L258），boxer r3 判 CLOSED、ledger 核驗文本存在且語義完備。R3-F01 的 failure mode＝声明破損到 `extract_depends_on` raise → 邊**消失**而非 dangling **通過**——validation 縫已收口，ingestion-loss＋parity break 是未被任何既有指紋承載的獨立缺陷。若判 UV3 recurrence → strike=3 → 三振 halt，但該裁決將同時推翻 boxer r3 gate「UV3 CLOSED、無 recurrence」之 independently-verified 結論——無强理由（skill 判定標準），不推翻。③**Family flag（類 R2-H1 先例）**：R3-F01 與 M5/UV3/MO1 屬同一系統性失敗家族＝「protection-relevant seams 上對 untrusted/corrupted input fail-silent」。本指紋未來再報→strike=2；M5/UV3 核心 exploit（非本子路徑）任何再發→按系統性復發處理、升請用戶，不因 nominal strike 低而放行。 |
| F-R3-02 | （不立指紋，O-class polish）surface 措辭三處不一致 | **absorb-note → plan-naming decision**（register #13）。非 security hole：FR-023 L210 為規範條款（MUST＋named-at-plan），SC-012 surface-count-agnostic 收口歧義方向；錯配在 implement 階段 loud failure。與 boxer「無指紋」判定一致。 |
| F-R3-03 | （不立指紋，O-class one-liner）out-of-scope note 未点名 NFR-003 | **absorb-note → plan-stage pass**（register #14）。triage r2 UV-c 裁決原文要求「使 NFR-003『propose → full-diff shown → consent → apply』張力被誠實記錄」——L271 substance 已在、僅缺 "(NFR-003)" cross-ref；一行補完即閉環。與 boxer「無指紋 O-class one-liner absorb」一致。 |

### r3 裁決行（append-only；closure 以新行記錄、不改寫 strike=2 歷史行）

```
日期        | stage                  | fingerprint      | verdict
2026-12-24 | boxer-check-specify-r3 | R3-F01           | strike=1（新指紋，非 M5/UV3 recurrence——裁決理由見上表 matching 節）記錄不阻塞 route@plan→tasks — LOW/non-blocking 採信（獨立核驗無推翻强理由：殘餘入口僅 legacy/corrupted archive、新 propose 路徑經 FR-003 同源函數驗證難注入破損值）。Remediation production-ready（boxer 原文）入凍結 register #10/#11/#12：plan 階段先決 legacy-archive unparseable depends_on 可達性調查（grep 即決、定落地強度）＋tasks 直接落地 FR-013 fail-closed extension 句「If an archived version's `depends_on` field fails to parse at apply time, the apply MUST fail closed with the same dependency-family error rather than dropping or ignoring the declarations — the identical-semantics rule of FR-001/FR-002 applies to restore ingestion as well.」＋SC-014 unparseable-archive variant seed；implement 按 NFR-004 parity 收口（local silent-drop vs sqlite raw-copy diverge）。spec.md 本輪不改（gate 已 CLOSED、不 reopen）。
2026-12-24 | boxer-check-specify-r3 | M5               | CLOSED@r3-gate — strike=2 history 保留、closure 不以新 occurrence 計數。FR-001 L164 無条件 fail-closed＋文檔義務附着＋SC-011（両路徑＋可紅性條款）逐字在 HEAD；boxer r3 grep 零選択支残留、獨立驗證成立。⚠ 該指紋未來再報＝strike 3 → 三振請示用戶。
2026-12-24 | boxer-check-specify-r3 | MO1              | CLOSED@r3-gate — strike=2 history 保留。L223 虛声称已撤回、traceability F2 改指 SC-013（編號錨定 US1 scenario 5 disappearance refusal＋可紅性條款），boxer r3 character-level 複核成立。⚠ 同上警戒。
2026-12-24 | boxer-check-specify-r3 | UV3              | CLOSED@r3-gate — strike=2 history 保留。FR-013 option(i) apply-time refusal 逐字落地＋A6「digest presence 无关」三重钉死（L94/L188/L258）＋FR-023 absolutism L210 明文覆盖 restore seam；boxer r3 判「validation 全無→已收口」成立。R3-F01 為獨立新指紋、不計入本條（matching 裁決見上表）。⚠ 核心 exploit（dangling-id laundering via restore）再報＝strike 3 → 三振請示用戶。
2026-12-24 | boxer-check-specify-r3 | R2-H1            | CLOSED@r3-gate — SC-012 完整落地（両 backend preservation 序列＋propose-warning＋apply-exemption＋surface＋可紅性條款）；boxer r3 複核成立。downstream-of-H2「同類缺口再發按系統性復發升請用戶」旗標保留（R3-F01 family flag 相呼應）。
2026-12-24 | boxer-check-specify-r3 | R2-M1            | CLOSED@r3-gate — FR-002 L165 identical-semantics 綁定句 character-level 逐字落地、與 FR-001 收口同輪不可拆約束已履行。
2026-12-24 | boxer-check-specify-r3 | F-R3-02(no-fp)   | absorbed O-class → plan-naming decision absorb-note — US1-s6 L28／FR-023 L210／Key Entities L237 三變體；plan 為 machine-readable surface 定名時（register #4 同輪）把兩處非規範措辭對齊指向該 named surface。不入本輪 spec 修訂、不立指紋。
2026-12-24 | boxer-check-specify-r3 | F-R3-03(no-fp)   | absorbed O-class one-liner → plan-stage pass — L271 out-of-scope note 補 "(NFR-003)" cross-ref，完成 r2 UV-c 裁決要求的 NFR-003 張力誠實記錄鏈。不立指紋。
```

### 本輪裁決匯總（r3）

- **Action**: `proceed` → plan。boxer-check-specify round 3 verdict=PASS；三條 LOW findings 全數「記錄不阻塞／absorb」——無必修回退項、無 dismissed、**未觸發三振**。R2-H1/R2-M1 closure 確認、M5/MO1/UV3 strike=2 指紋 CLOSED@r3-gate。
- **Strike 現況終態**（快照表；歷史行不改寫，本節為準）：

| 指紋 | strike | 狀態 |
|------|--------|------|
| H1・H2(mandate)・M1–M4・MO2 | 各 1 | CLOSED（r2 gate 確認、specify gate closure；H2 downstream-of→R3-F01 family flag 保留） |
| **M5** | **2（history）** | **CLOSED@r3-gate**。⚠ 再報＝strike 3 → 三振請示用戶 |
| **MO1** | **2（history）** | **CLOSED@r3-gate**。⚠ 同上 |
| **UV3** | **2（history）** | **CLOSED@r3-gate**（R3-F01 不計入）。⚠ 核心 exploit 再報＝strike 3 → 三振請示用戶 |
| UV4・UV5 | 各 1 | route@implement／route@plan（凍結 register #8／#7） |
| R2-H1・R2-M1 | 各 1 | CLOSED@r3-gate（downstream-of-H2 旗標保留） |
| **R3-F01** | **1（new）** | stored/routed——記錄不阻塞 absorb→plan(#10/#11)+tasks(落地)；family flag 見上 |
| F-R3-02／F-R3-03 | no-fp | absorbed → plan-stage pass polish (#13/#14) |

- **三振確認行**：**NO THREE-STRIKE** —— 本輪無任何指紋達第三次出現；specify gate 維持 CLOSED、不 reopen、無需請示用戶（三振例外未觸發）。plan 階段照常推進。
- **攻撃過但未成立（closure 註記——下輪勿重複烧）**：①可紅性條款空轉：boxer B.1 攻擊未抓到 text-level 走私縫；防 vacuous pass 的 removal-probe 已立 register #15（tasks deliverables）。②refusal-vs-partial-state：zero-write refusal 在現有代碼形状内可实作——local restore parse/validate 面（L439–480）先於 write（L482+）、sqlite 全 txn 原子；此前提已驗證、下輪免復查。③vocabulary 四方精确一致：{pending, applied, discarded, invalidated, expired}＋pruned=event，ledger grep src/ status literal 複核無第六狀態（見本節取證基點）。④r3 diff 零 drift：specify r3 commit `0a55ea3`（21+/14−）僅覆蓋 triage r2 七項必修、無範圍溢出。

### Follow-up register — FROZEN v1.0（triage r3；本節為唯一注入版，取代 r1/r2 散頁 register——那些表為歷史記錄保留不改寫）

> Orchestrator dispatch plan subagent 時以下列清單原文注入；每項 {owner}＋验收/觸發條件。R3-F01 remediation 文字為 binding directive（boxer 原文逐字），plan/tasks 不得改寫語義、僅可依 A9 定名 identifier。

1. **UV-a** {owner: plan} — sqlite pending-cap count＋insert 是否同一 BEGIN IMMEDIATE 事務内；否→tasks 補 guard test（與 spec Edge Case L145 serialization-boundary 列舉配對）。驗收：plan 給出是/否結論，否則 tasks 出現配對 guard 項。
2. **UV-b** {owner: plan} — `_invalidate_siblings` 對所有改 content apply 路徑触發性逐路徑核驗；FR-011 ordering fix MUST 保持「每次成功 apply 無条件觸發 sibling invalidation、與 applied-status 同批原子落地」不变量（seed evidence：現行 service.py apply() L667–668 每 action 无条件、先於 _do_apply）。驗收：plan 列舉全部路徑＋確認結論；確認前不得依賴 sibling-invalidation 堵 companion-liveness 縫。
3. **UV-O2b** {owner: plan} — FR-023 byte-identical 比較語義钉死為 **entry 級**（representation-change 走私已由 boxer 評估：entry 級守得住；list-serialization 級＝usability bug 非 security hole）。驗收：plan 白紙黑字以 entry-level 為唯一比較口徑。
4. **A9 定名類全集** {owner: plan} — pending-cap knob＋rejection error code（FR-010/A3）、apply-time/restore dependency-family error identifier（FR-004/FR-013——R2-M3/MO2/R3-F01 三條共用同一 identifier、不得分立）、expired-state representation（Key Entities vocabulary）、FR-023 grandfathering 之實作表徵——均為新 machine-matchable 契約，**僅定名不改行為條款**。驗收：plan 逐項給名＋標注 spec 條款出處。
5. **MO3/UV-1** {owner: plan＋tasks} — NFR-002 七項 defenses（_safe_child、cell escaping、fail-closed auth constant-time、sqlite BEGIN IMMEDIATE/WAL、uuid4 proposal id、metadata 2KB caps、difflib shim）guard 覆蓋矩陣逐項核對；缺口→tasks 補 guard test 或降格 NFR-002 措辭（r1 seed evidence：僅 path-traversal 與 HTTP auth 有明確測試對應）。驗收：plan 產出矩陣表，缺口全數落 tasks。
6. **H1 附帶** {owner: plan＋tasks} — encode superseded dangling-allowance 之 legacy 測試按名列舉（初查半徑 test_dependency_guard.py L133–148 cross-scope seed；unit/test_skill_dependencies.py 為 invalid-value 反例預期不受影響）入 SC-002 named-list；任何被修改之 legacy 測試在 tasks deliverables 列明反轉理由。驗收：SC-002 清單落地、反轉理由齊備。
7. **UV5** {owner: plan} — F3 cap(500)×~100KB disk-bound 上界負載 sanity check（或 implement e2e 以縮小 cap 模擬溢出）。驗收：plan 給驗證方式或明確降格為 e2e scenario。
8. **UV4** {owner: implement} — SC-008 IPv6 `::1` loopback＋雙棧容器實測於 Principle I container gate 内（make test）；發現 flaky 另行路由。驗收：gate all-green 含 ::1 trial（平台支持時）。
9. **UV-c display 半** {owner: follow-up-batch} — restore propose placeholder-diff → full-diff-at-propose（F1–F9 外既存缺陷、spec L264/L271 out-of-scope note 已 honest-scoping；security 半已閉環＝R3-F01 收口前亦由 FR-013/SC-014 承載）。驗收：列入下一批 findings 收件清單即閉環。
10. **R3-F01 remediation 落地** {owner: plan→tasks} — FR-013 dependency-check 段尾追加 fail-closed extension（boxer 原文逐字，binding）："If an archived version's `depends_on` field fails to parse at apply time, the apply MUST fail closed with the same dependency-family error rather than dropping or ignoring the declarations — the identical-semantics rule of FR-001/FR-002 applies to restore ingestion as well."；tasks 增 SC-014 variant seed：unparseable-depends_on archive → apply-time refusal、點名、zero writes、両 backend。spec.md 本輪不改——該句由 plan 轉化為 design decision＋tasks 測試承載。驗收：tasks 含條款落地項＋variant 測試項，implement 按 NFR-004 parity 交付。
11. **Legacy-archive unparseable depends_on 可達性調查** {owner: plan} — 002-era ingest 路徑能否合法產生結構性破損 depends_on（非 list／含非 str entry／invalid slug——`parse_depends_on_value` raise 條件即判據；grep 一輪即決）。結論決定 #10 的落地強度（必修 vs 纵深防御）與 R3-F01 殘餘風險等級。驗收：plan 給可達/不可達結論＋對應處置。
12. **sqlite restore parse-behavior parity** {owner: implement} — local L469–474 silent-drop vs sqlite L452 raw-copy 之 diverge；#10 落地後両 backend 對 unparseable-depends_on archive 必須 observable-identical（序列化邊界内 refusal、零寫入）——sqlite 侧 parse check 挂 service apply 路徑的実作細節由 implement 定。驗收：NFR-004 parity test 落地於 container gate。
13. **F-R3-02 surface 措辭對齊** {owner: plan} — absorb-note 隨 #4 machine-readable surface 定名同一 pass：US1-s6 L28「the index or list-skills surface is queried」與 Key Entities L237「index/list output」兩處非規範措辭對齊指向 named surface（FR-023 L210 為規範基準、不改语义）。驗收：三處措辭指向同一 named surface。
14. **F-R3-03 NFR-003 cross-ref** {owner: plan} — spec L271 out-of-scope note 於 Principle II 引用後補 "(NFR-003)" one-liner，完成 triage r2 UV-c 裁決要求的張力誠實記錄鏈。驗收：note 同時点名 Principle II 與 NFR-003。
15. **Removal-probe** {owner: tasks} — SC-011/SC-012/SC-013/SC-014（＋#10 variant）可紅性條款之 mutation probe 列為 tasks deliverables：逐一移除 base exemption／warning obligation／surface obligation／FR-004 revalidation／FR-013 restore validation → 對應 seeded 測試必轉紅、gate 不得維持綠。驗收：probe 項入 tasks 並在 container gate 實跑一輪。

> **Frozen 聲明**：本 register v1.0 為 triage r3 凍結版；plan subagent 完成後如需增補項，须经 orchestrator 標注「register amendment」並回流 ledger 記錄，不得 silent 擴充範圍（specify gate closure 前提之一＝範圍不再溢出）。

## Round: boxer-check-plan r1 → triage-r4（2026-12-24，plan 產物裁決；HYPERDRIVE ON，向用戶提問＝0）

> 取證基點（全部實讀複核 working tree @HEAD `15bbe0c`；spec gate CLOSED 不觸碰。源碼引用沿用 plan §Technical Context 的 HEAD `1f6e679` 慣例，關鍵錨點已於現行 working tree spot-verified）：
> **F-P1**：apply() L658–676 block 結構確認——`_invalidate_siblings` → `_do_apply`（per-branch `_write_audit`）→ `set_proposal_status(applied)` 全在 lock+transaction 內；D-02 hoist 文字（plan D-02 / research R2 fix-design）僅言 audit 接收 invalidated list，**對 append 是否 participation in local staged batch 零字**；lifecycle §4 Atomic-batch 行 buffer 範圍明文限 "proposal-record mutations" ⇒ 按字面實作 audit-append 落在批次外（local 立即落盤、sqlite 隨 txn roll back）＝ fault-injection 下両 backend different end-state＋phantom commit record。與 F5（ordering-before-outcome）為相異指紋：此為 outcome-after-ordering 次生縫。
> **F-P2**：spec FR-013 L188 首句含 validator re-run + presence/state mandate 逐字在 HEAD（r1-M5 修訂文字未改寫）、US5-sc2 L91 "an unexpected state fails the apply rather than blind-writing"；HEAD `_do_apply` ACTION_RESTORE 存在性拒用 `PROPOSAL_STALE`（L762–763）；error-catalog §1.1 RESTORE_REJECTED raised_when 欄已承諾 "restore validator-rerun detecting unexpected target state"＋A9 item 8 同承諾 ⇒ **D-05/C5 enumeration 缺失＝三份產物矛盾，非單點遺漏**。local.py restore build_canonical call region 確認 description/tags 無聲 coercion（`str(fm.get("description") or "")`、`list(raw_tags) if isinstance(list) else []`）——R3-F01 silent-drop 同族鄰接欄位。grep tests/：**零**測試斷言 restore-apply presence refusal code（test_move_to_present_slug_is_stale＝propose-time move，不受影響）⇒ code re-home 無 SC-002-family legacy-test 負擔。
> **F-P3**：`_propose_move`（service.py L573–601）確認 fm 原樣携帶、僅改 scope、零 depends_on 驗證；dependency-validation §1 C1–C6 無 move 路徑；plan FR-023 coverage row 閉環語氣無 qualification；OQ-009 auto-adopted resolution＝"route to follow-up…不動程式碼、不动 spec"（open-questions.jsonl 實讀）——程序正確，缺的是 contract 層誠實限定。
> **F-P4**：research R9 "double-counted-TTL reading has no supporting clause anywhere" vs spec FR-009 L178 首句＋US4-s2 L75 字面均容 double-counted reading；SC-004 verbatim／Edge "Cap accounting under unlimited retention defaults" prompt-counting／US4-s3 GC-scoped framing 三條破 tie toward `now > expires + G`——**算術選擇站得住（OQ-008 resolution 不变），證據宣稱可證偽**。
> **F-P5**：local `gc_expired_proposals`（L494+）全程零 lock 確認；`set_proposal_status` 尾端 `raise KeyError` 確認；`_invalidate_siblings` L826–832 list→set 兩段式確有 GC-delete 交錯窗口；`_gc_best_effort` **單一 call site**（service.py L676，於 scope/skill lock release 之後）⇒「GC 取同一把 scope lock」之 deadlock-free 前提成立。
> **F-P6**：skill.py split_markdown corrupt-YAML／non-mapping → `fm={}` 靜默降級確認（L96–103）；§6 surface presence rule＝key present iff non-empty ⇒ unparseable base contributes zero entries，而 D-14 delete-side fail-closed 點名之——boundary 為真但未文件化（self-consistency gap，非 security hole）。
> **F-P7**：D-08 side-effect clause 承諾移除 `_propose_rollback` uncaught `extract_depends_on` raise（L429–456 region：split_markdown(vrow)→_canonical_from_agent 路徑確認無結構性防護），替代語義零字；§1.2 placement rules 四條不覆蓋 propose-time structural parse defect on rollback re-ingestion ⇒ implementer 三碼自由心證。
> **F-P8**：CAP_REACHED dict（service.py L260–272）確認携 `eviction_candidates`＋優先合併/删除淘汰 guidance；A9 item 2 "mirrors existing CAP_REACHED dict" 無 field-set pin ⇒ pending-cap 語境下為 wrong-family levers 洩漏（active-skill eviction 不减 unresolved proposal count；正確 levers＝discard+retention knobs，lifecycle §3 已明文）。

### 指紋方案增補與 matching 裁決（r4；上文歷史表不改寫，本節為準）

| ID | 指紋描述符（正規化 Target＋根因） | r4 matching 裁決 |
|----|-----------------------------------|------------------|
| FP-P1 | `contracts/proposal-lifecycle-contracts.md#§4-audit-coupling × plan.md#D-02 + research.md#R2-fix-design` — batch-atomicity secondary seam：hoisted audit append 與 staged status batch 的耦合/次序未定義 → local phantom-commit record under fault injection（NFR-004 diverge） | **新指紋，strike=1**。獨立核對 non-recurrence：F5＝FR-011 ordering-before-outcome（spec 層、已於 spec r2/r3 closure＋D-02 設計承接）；本條 Target＝fix-design 的 audit-coupling 縫、根因＝批次成員資格未 pin，end-state failure mode 相異（audit-only-vs-nothing vs statuses-torn）。不主張任何既有指紋 recurrence。Matcher keyword：batch-membership/secondary-seam——同族再發（其他 record class  likewise un-pinned）按同指紋計數。 |
| FP-P2 | `contracts/dependency-validation.md#C5 × plan.md#D-05-enumeration + spec.md#FR-013(validator-rerun/presence mandate) × error-catalog#§1.1-RESTORE_REJECTED-raised_when` — operationalization-gap-with-artifact-contradiction：spec 已 mandate 而 plan enumeration 缺席＋code promise（RESTORE_REJECTED 家族）vs HEAD（PROPOSAL_STALE）未收口；local silent-coercion 鄰接字段 | **新指紋，strike=1**。非 M5/UV3 recurrence（boxer 主張核對採納：closure 文字逐字未改寫——FR-013 L188 本輪實讀 intact、SC-014/SC-013 anchor untouched）。**Family flag：R3-F01 系統性家族鄰接**（protection-relevant seam × corrupted input fail-silent/repair）——description/tags coercion 為同族不同欄位；該家族任何 member 再發升請層級如 r3 family-flag 條款。 |
| FP-P3 | `contracts/dependency-validation.md#§checkpoint-matrix × spec.md#FR-023-absolutism + service.py::_propose_move` — absolutism-qualification-gap：MOVE carryover 靜默缺席於已接线路徑列舉，而同一句 absolutism 被引用為 rollback wiring 正當性（selective application） | **新指紋，strike=1**。不主張 UV3 literal recurrence（相異 action、相異路徑；UV3 core exploit＝restore-seam dangling laundering，已 CLOSED）。Matcher keyword：absolutism-qualification——未來任何 action path 的 absolutism selective-unwired-without-qualification 同類缺口按本指紋計數。 |
| FP-P4 | `research.md#R9-evidence-claim × spec.md#FR-009-first-sentence + spec.md#US4-s2` — false-evidence-claim：「Opposing reading 零條款支持」被 spec 字面反證；算術結論本身不受影響 | **新指紋，strike=1**。與 MO1 同性格（honesty/false-claim）但 Target（research R9 vs spec traceability F2）、根因（證據宣稱否認矛盾存在 vs 虛假交叉引用）皆異——非 recurrence；家族 adjacency 記檔供 matcher  awareness。 |
| FP-P5 | `contracts/proposal-lifecycle-contracts.md#§2-L20-write-discipline + §6 × store/local.py::gc_expired_proposals/set_proposal_status` — GC write-discipline gap：local marking/pruning 無 lock discipline vs sqlite BEGIN IMMEDIATE → NFR-004 race parity diverge＋KeyError×GC adjacency | **新指紋，strike=1**。與 UV-a（sqlite txn boundary，route@plan resolved by D-01）為同一系統性關注 class 的 local 側 counterpart，非 recurrence。 |
| FP-P6 | `contracts/dependency-validation.md#§6-surface × store/skill.py::split_markdown(fm={}-degradation)` — surface-visibility boundary undocumented：extractable-only surface vs fail-closed error naming 的分界無明文（self-consistency/doc-honesty） | **新指紋，strike=1**。與 M5/D-14 相鄰但 protection 本體（fail-closed scan）設計成立且未被攻擊——本條僅為 visibility-boundary 文件化缺口。 |
| FP-P7 | `plan.md#D-08-side-effect-clause × contracts/error-and-config-contracts.md#§1.2-placement-rules` — propose-time rollback structural-parse failure code unpinned（同一破損 content：restore⇒DEPENDENCY_UNRESOLVED vs rollback propose⇒无規定） | **新指紋，strike=1**。R3-F01 parse-class 鄰接但 stage/verb 皆異（propose-time pinning gap vs apply-time silent-drop）——非 recurrence。 |
| FP-P8 | `plan.md#A9-item2-mirror-clause × service.py::CAP_REACHED-dict` — pending-cap response-shape unpinned：mirror precedent dict 携 wrong-family guidance fields（eviction_candidates/skill-merge）洩漏風險 | **新指紋，strike=1**。與 M1/MO2（spec 層 cap/error-code naming，closed@r2/r3 gate）Target/根因皆異——彼為 identifier 未定名，此為 response-payload guidance family。非 recurrence。 |

### r4 裁決行（append-only；closure 以新行記錄、不改寫歷史行）

```
日期        | stage              | fingerprint      | verdict
2026-12-24 | boxer-check-plan-r1 | FP-P1           | strike=1（新指紋，matching 見上表）必修 fix_now@plan-r2 — MEDIUM。Remediation 採 boxer 原文＋triage 裁決調整一處：boxer 予 status-batch-then-audit / audit-then-status 擇一写死之自由——**triage 钉死 status-batch-then-audit**，理由：crash window 最壞情形＝apply landed 但 audit row 缺失（history/runs records 可 recovering＋OQ-006 window honest documented），而非製造 boxer 定義的 phantom-commit record；方向性單邊安全。SC-006 fault-injection test 義務随條款落地（両 backend end-state assertion 含 audit store）。
2026-12-24 | boxer-check-plan-r1 | FP-P2           | strike=1（新指紋；R3-F01 family flag 見上表）必修 fix_now@plan-r2 — MEDIUM。二擇一裁決：boxer 予「RESTORE_REJECTED 或保留 PROPOSAL_STALE 並同步改 A9 item 8」自由——**triage 钉死 RESTORE_REJECTED 家族**，理由：(a) error-catalog §1.1 raised_when＋A9 item 8 兩處已承諾該文字，此分支零撤回既有 named promise；(b) spec FR-013/US5-sc2 對 code unspecified（"fails the apply"）⇒ A9 authority 涵蓋定名；(c) PROPOSAL_STALE 分支需改寫兩份產物已出承诺＋將 restore integrity refusal family 拆成兩碼，違 catalog 自身 "clients discriminate fault families without parsing messages" 理由。HEAD apply-time presence refusal（PROPOSAL_STALE）之 re-home 為 D-05 rebuild 的一部分、**propose-time staleness codes 全部不动（A8）**；grep 證據：無 legacy test 斷言該路徑 code。多重故障優先級钉死七步枚舉（patch B）、first failure wins。Local silent coercions removal ＋ get_archive digest-read adjacency one-liner 随條款入 §5 operationalization（unverified-area #3 absorb）。
2026-12-24 | boxer-check-plan-r1 | FP-P3           | strike=1（新指紋）必修 fix_now@plan-r2 — MEDIUM。**特别裁決（qualification-vs-amendment）：contract 層 qualification 足夠、不需 register amendment 回流**——限定語收縮已出文字的範圍宣稱、零新增 binding deliverable＝零範圍擴張，與 OQ-009 auto-adopted resolution（"不動程式碼、不动 spec"）一致；frozen declaration 所禁者為 silent **擴充**，非誠實限定。一致性要求：dep-validation §3 patch＋plan FR-023 row patch 必须雙双向 cross-ref OQ-009/§Observations #2（同一故事兩產物）。Moved-edge 處置钉死 boxer 版本：**surface via §6（origin-neutral derived-on-read）＋ exempt under §2 entry-level comparison ＋ warning obligation 同样適用**；alternative「move-borne edge 之 update-preservation 一律拒」被駁回——對合法 move 的存量製造 H2-family soft-lock 且屬範圍擴張。
2026-12-24 | boxer-check-plan-r1 | FP-P4           | strike=1（新指紋）必修 fix_now@plan-r2 — MEDIUM。純 text-layer honest-tension record；`now > expires + G` binding 算術不动（OQ-008 resolution 不变）。R9 撤回 "no supporting clause anywhere" 措辭＋lifecycle §2 authority note 同步 tension sentence，禁止 future triage/implement 由 FR-009/US4-s2 wording re-litigate。
2026-12-24 | boxer-check-plan-r1 | FP-P5           | strike=1（新指紋）split — (a) lifecycle §6 GC write-discipline binding sentence 必修 fix_now@plan-r2（deadlock-free premise 本輪 independently verified：`_gc_best_effort` single call site L676 post-lock-release；sqlite 側 BEGIN IMMEDIATE covered）；(b) KeyError×GC injected-race fault-injection test → route@implement（＝unverified-area #1，tasks deliverable guard item）；(c) optional miss-tolerant invalidate loop＝non-normative implement note。Triager-added clarification（provenance 如實標注、非 boxer finding）：expired-marking 独立於 retention knob——`keep_days==0` early-return 只 gate pruning 不 suppress FR-009 marking（derived from existing contract separation，spec US4-s2 marking MUST 無 retention 前提）。
2026-12-24 | boxer-check-plan-r1 | FP-P6           | strike=1（新指紋）必修 fix_now@plan-r2 — LOW absorb。§6 surface boundary pin 一句＋error-catalog §4 item 5 doc-duty parallel clause；zero security impact（D-14 fail-closed 本體成立），純 self-consistency/doc-honesty，同輪收編避免下輪復報累積。
2026-12-24 | boxer-check-plan-r1 | FP-P7           | strike=1（新指紋）必修 fix_now@plan-r2 — LOW absorb。**代碼裁決**：boxer 予 VALIDATION_ERROR / UNRESOLVED 二選一钉死之自由——triage 钉 **VALIDATION_ERROR naming the structural defect, proposal not stored**；理由：propose-time blocking family＝VALIDATION_ERROR（FR-003 precedent、A8 frozen usage pattern），DEPENDENCY_UNRESOLVED 在 catalog 中 scoped to apply-time failures——混用將破坏 code-family semantics。§1.2 第五條 placement bullet 入文。
2026-12-24 | boxer-check-plan-r1 | FP-P8           | strike=1（新指紋）必修 fix_now@plan-r2 — LOW absorb。catalog §1.1 field-set pin ＋ prohibited-fields clause；A9 item 2 note 同步。採 boxer remediation 原文，無調整。
```

### 本輪裁決匯總（r4）

- **Action**: `rework:plan`（round 2）。8/8 confirmed findings 全數必修 fix_now@plan-r2——boxer 判定「全部修復＝文字層 patch、不需設計重做」經逐條 independently verified 採納：每條 remediation 均為 plan-stage artifacts（research.md／plan.md／contracts×3）內的句子級修補，零 spec 改动（gate CLOSED）、零代碼、零設計推翻。**F-P5 verification half split → route@implement**；unverified areas ×4 路由見下表。Dismissed: 0。
- ** LOW 四条同輪收編理由**（vs route@tasks）：四條全部為 contract/normative text patch，若 defer 至 tasks 將迫使 tasks subagent 自行起草未經 triage 裁決的規範文字——正是本台賬要防止的 drift；r2 specify-round 先例（O1/O2a/O3a minor absorbs 同輪收編）＋八條修補落在同一組檔案、一次 revise dispatch 成本最低。
- **Strike 現況**（快照表；歷史行不改寫，本節為準）：

| 指紋 | strike | 狀態 |
|------|--------|------|
| H1・H2(mandate)・M1–M4・MO2・R2-H1・R2-M1 | 各 1 | CLOSED（r2/r3 gate；不變） |
| **M5**・**MO1**・**UV3** | **2（history）** | CLOSED@r3-gate——⚠ plan 層零復活本輪 independently re-verified：FR-013 L188 option(i) closure 逐字 intact、SC-014/SC-013 anchor untouched、D-14 fail-closed 設計未被攻擊；FP-P2/FP-P6 僅触 adjacent fields，不改寫 closure 文字。再報＝strike 3 → halt＋請示用戶（警戒保留） |
| R3-F01 | 1 | stored/routed（#10/#11 absorbed by plan r1、D-05承接）——family flag 有效；FP-P2 為家族鄰接新 member |
| UV4・UV5 | 各 1 | route@implement／plan-resolved by D-15（不變） |
| **FP-P1～FP-P8** | **各 1（new）** | 全部 fix_now@plan-r2（FP-P5 verification half route@implement）；r4 起賬 |

- **三振確認行**：**NO THREE-STRIKE** —— 本輪八條全為新指紋 strike=1，無任何既有指紋達第三次出現；M5/MO1/UV3 三個 strike=2 指紋在 plan 層零復活（逐條實讀複核如上）。plan gate 自動推進照常（rework:plan round 2），無需請示用戶。
- **攻撃過但守住（boxer r1 closure 註記——下輪勿重複烧；引用 boxer 原清單）**：①UV-a D-01 atomic 設計両 backend 成立無死鎖縫；②UV-b staged batch 原子性＋OQ-006 window honest documented 不復報（FP-P1 為其次生縫、非此面復發）；③D-03 entry-level＋unparseable-base⇒empty-exemption 誠實；④A9 三 code grep 零碰撞；⑤spec polish in-scope；⑥OQ-008 算術選擇本身站得住（只烧 R9 證據宣稱＝FP-P4）；⑦D-07 bind design repo 实证；⑧D-09/D-10 seam 可行；⑨R3-F01 binding text character-level verbatim＋#11 evidence chain 抽樣成立；⑩coverage map 全數有落點（缺口僅 FP-P2/FP-P3 qualification——本輪 patch B/C 收編）；⑪Principle I no host-only/mock 縫、removal-probe 可複現 never committed；⑫Constitution III/IV/V/VI honesty spot-audit 對得上（extras channel 真實活著）；⑬H1 legacy-test 清單屬實；⑭NFR-002 matrix「Missing」判定屬實；⑮D-12 defaults flip 屬實。

### plan-round2 必修範圍（production-ready 文字邊界——orchestrator 原样注入 revise subagent）

> **Single-pass ＋ cross-artifact consistency**：八個 patch 必須同一輪一次套用，相鄰條款不得只取其一（先例＝r2 R2-M1/M5）。禁改清單：**spec.md（gate CLOSED）、quickstart.md、constitution、src/ 代碼、DR-R3F01 verbatim blockquote（binding text 語義不改寫）、A9 ledger identifier 任何改名**。Patch 間綁定：A↔§4/D-02/R2；B↔C5/§5/D-05/A9-item8/catalog-§1.1；C↔§3/FR-023-row/OQ-009 行；D↔R9/lifecycle-§2。

**Patch A（FP-P1）— contracts/proposal-lifecycle-contracts.md §4「Audit coupling」row statement cell 追加 binding sentence**：
"The hoisted apply-audit append is itself part of this atomic batch, never an independent immediate write: sqlite writes it inside the same single BEGIN IMMEDIATE transaction (a failure rolls the audit record back with everything else); LocalFS stages the audit append in the staged-commit buffer alongside the proposal-status mutations and flushes it under held locks at clean exit, in the pinned order **status-batch-then-audit**. The residual crash window between status-flush and audit-append is covered by the OQ-006 documented prefix-window disclosure (worst case: an apply landed without its audit row — recoverable from history/runs records; a recorded-but-not-landed commit can never occur). SC-006 fault-injection tests MUST assert end state including the audit store on both backends."
同步一致性句（plan §D-02 與 research.md R2 fix-design 各一處）："…the hoisted audit append participates in the D-02 atomic batch per contracts/proposal-lifecycle-contracts.md §4 (LocalFS: staged alongside proposal mutations, status-batch-then-audit; OQ-006 window disclosure extended to cover the audit row)."

**Patch B（FP-P2）— contracts/dependency-validation.md C5 rule cell ＋ §5 operationalization；plan §D-05 enumeration 同步**：
(i) C5 rule cell 追加："The prepare step additionally re-checks, inside the serialization boundary and before any write: **(i-a) target presence/state** — restore requires its target to be absent; unexpected presence or state ⇒ `RESTORE_REJECTED`, zero writes (FR-013 first sentence / US5-sc2); **(i-b) create-side validator-family re-run on the prepared canonical payload** — failure of any stored-content validation gate ⇒ `RESTORE_REJECTED`, zero writes ('a corrupted/degraded skill cannot pass as mere existence')."
(ii) §5 新增 Fault-precedence pin（normative）："**Fault precedence (pinned)**: when multiple faults coexist, D-05's enumerated order governs and the first failure wins. Enumeration (normative): 1. strict archive fetch (absent ⇒ existing PROPOSAL_NOT_FOUND path — code unchanged); 2. target presence/state re-check (§C5 i-a; unexpected state ⇒ `RESTORE_REJECTED`); 3. FR-012 in-archive `name` == storage-key slug (`RESTORE_REJECTED` on mismatch/missing/corrupt identity); 4. recorded-digest verification when present (mismatch ⇒ `RESTORE_REJECTED`; missing ⇒ A6 proceed-with-warning — never a refusal source); 5. strict structural parse of the archived `depends_on` (failure ⇒ `DEPENDENCY_UNRESOLVED` naming the structural defect — DR-R3F01 verbatim clause unchanged); 6. in-scope existence resolution of every entry (unresolvable id ⇒ `DEPENDENCY_UNRESOLVED` naming it); 7. create-side validator-family re-run on the prepared canonical payload (§C5 i-b). Every refusal: zero writes, both backends observable-identical."
(iii) §5 operationalization 追加："The shared prepared-payload write path MUST NOT silently coerce degraded archive fields: today's local restore repairs (`description=str(fm.get(\"description\") or \"\")`, `tags=list(raw_tags) if isinstance(raw_tags, list) else []` — local.py restore region at HEAD) are removed from the D-05 prepare path; a degraded value fails step 7 instead of being repaired into clean payload (R3-F01 silent-drop family, adjacent fields). The prepare step reads archive content **and its recorded digest together** inside the serialization boundary — mechanism (`get_archive` extension vs additive side-read) is implement discretion per frozen #12's reserved alternative; observable contract unchanged (HEAD `get_archive` returns `{key, scope, content}` both backends)."
(iv) HEAD re-home note（plan §D-05 一句）："The current apply-time presence refusal for restore (`PROPOSAL_STALE`, service.py ACTION_RESTORE branch) is intentionally re-homed into the prepare boundary as step 2 under family code `RESTORE_REJECTED` per error-and-config-contracts.md §1.1's already-pinned raised_when clause; propose-time staleness codes remain untouched elsewhere (A8). No legacy test asserts this path's code (grep-verified at triage r4)."
(v) plan coverage map FR-013 row 補 test anchor："＋US5-sc2 unexpected-state variant ＋ validator-rerun corrupted-payload case（tasks-consumable; no new SC — spec text already anchors US5-sc2/FR-013）." A9 item 8／catalog §1.1 RESTORE_REJECTED row **文字不改**（矛盾經 (i)(ii) enumeration 落地後消除）。

**Patch C（FP-P3）— contracts/dependency-validation.md §3 末段追加 ＋ plan FR-023 coverage row qualifier**：
(i) §3 "No data-migration script…" 段後追加："**MOVE carryover qualification (triage-r4 pin; consistent with OQ-009 follow-up routing / plan §Observations #2)**: Move is explicitly NOT wired in this batch — `_propose_move` carries frontmatter `depends_on` unchanged into the target scope (pre-existing 002-era semantics, outside F1–F9). Pinned consequences so the absolutism reading stays honest rather than silent: edges carried by a moved skill are (a) surfaced via §6's derived-on-read surface — origin-neutral by construction — and (b) exempt under §2's entry-level comparison on later preservation updates, with the same non-blocking warning obligation as legacy survivors. FR-023 absolutism, as operationalized in this feature, applies to paths that **declare or re-ingest content**: create/update(/rollback) propose+apply (C1/C2) and restore ingestion (C5). Shipped operator-facing documentation carrying the absolutism claim inherits this qualification. Real validation of move-carried edges is follow-up work under OQ-009 — no code change, no spec change in this batch."
(ii) plan FR-023 coverage row（"absolutism incl. restore/rollback wiring…"處）追加 qualifier："— absolutism wired for declare/re-ingest paths (C1/C2 ＋ C5/D-05 restore ＋ D-08 rollback); **MOVE carryover explicitly out of this batch — follow-up OQ-009**（carried edges surfaced via §6, exempt per §2）."
(iii) 駁回備忘：move-borne edge 之 update-preservation refusal alternative rejected（H2-family soft-lock＋範圍擴張）。

**Patch D（FP-P4）— research.md R9 rationale 追加 ＋ lifecycle contract §2 authority-cell row-1 同步**：
(i) R9 rationale append："**Honest-tension record (triage-r4; corrects an r1 overstatement)**: FR-009's first sentence ('expiry lies further in the past than a grace window of TTL + 7 days') and US4-s2 L75 ('expiry is older than TTL + 7 days grace') literally admit a double-counted reading (`now > expires + TTL + G`). The r1 wording 'no supporting clause anywhere' is retracted as overstated — the tension exists in the spec text. Tie-breakers that decide toward `now > expires + G`: SC-004 verbatim ('pendings older than TTL + 7 days are reported expired'); Edge 'Cap accounting under unlimited retention defaults' prompt-counting (Key Entities L236 unresolved-class truth requires marks to start promptly — double counting delays cap-accounting truth by a full TTL); US4-s3's GC-scoped framing. The chosen arithmetic remains binding for implement/tests; do not re-litigate from FR-009/US4-s2 wording."
(ii) lifecycle §2 GC expired-marking row authority cell append："（Tension honestly recorded per research.md R9 triage-r4 note: FR-009 first sentence / US4-s2 literally admit the double-counted TTL reading; SC-004 verbatim ＋ Edge cap-accounting prompt counting break the tie toward this formula — binding, not to be re-litigated.）"

**Patch E（FP-P5）— lifecycle contract §6 新 bullet ＋ implement note**：
"**GC write discipline (triage-r4 FP-P5 pin)**: LocalFSBackend GC expired-marking and pruning of proposal records MUST acquire the same `scope_write_lock(scope)` held by the D-01 propose critical section and the apply batch boundary; deadlock-free because `_gc_best_effort` runs only after those locks are released (single call site, service.py L676 verified at HEAD). SQLite marking/pruning remains covered by its existing transaction discipline (`BEGIN IMMEDIATE`). Rationale: unsynchronized local GC races D-01 count+insert (stale counts / false rejections — NFR-004 parity divergence) and can delete a record between `_invalidate_siblings`'s list and set passes ⇒ `KeyError` blows the whole apply batch. **Marking runs independently of retention knobs** — a `keep_days==0` early return gates pruning only, never FR-009 expired-marking (provenance: triage-r4 clarification derived from the existing contract separation between marking duty and positive-retention-only pruning eligibility; not a boxer finding). Implementation note (non-normative, defense-in-depth): sibling-invalidation may treat vanished records as no-ops; verification = injected-GC-race fault test routed to implement (unverified-area #1)."

**Patch F（FP-P6）— dependency-validation §6 guarantees 段追加 ＋ error-catalog §4 item 5 extension**：
(i) §6 append："Surface boundary pin: this surface lists **extractable declared ids only**. A stored skill whose content fails the strict parse probe (§4 / D-14) contributes no entry here — it is named by delete-side fail-closed errors, never surfaced as a dependency edge (surface ≠ detection boundary; this split is documented operator-facing in the same delivery)."
(ii) error-catalog §4 item 5 句尾追加："The same delivery documents the surface split: `unresolved_legacy_dependencies` lists extractable declared ids only; skills failing the strict parse probe are named by delete-side refusals, not surfaced."

**Patch G（FP-P7）— error-and-config-contracts.md §1.2 placement bullets 新增第五條**：
"- Structural dependency-parse defects at **propose time on the rollback re-ingestion path** (D-08: archived-version content whose `depends_on` fails `parse_depends_on_value` when a rollback is proposed) ⇒ `VALIDATION_ERROR` naming the structural defect; no proposal stored. Rationale: the propose-time blocking family is `VALIDATION_ERROR` throughout (FR-003 precedent; A8 frozen usage), while `DEPENDENCY_UNRESOLVED` stays scoped to apply-time failures in this catalog — the code choice for this path is pinned, not discretionary."

**Patch H（FP-P8）— error-catalog §1.1 PENDING_CAP_REACHED row guarantees cell 追加 ＋ plan A9 item 2 note 同步**：
(i) Row append："Response shape pinned to field set `{ok:false, error:\"PENDING_CAP_REACHED\", message, scope, count, cap}` with optional `next` guidance that MUST point only at real levers (discard old proposals; retention knobs per proposal-lifecycle contract §3). The active-skill `CAP_REACHED` precedent dict carries fields — notably `eviction_candidates` and skill-merge suggestions — that are **prohibited** here: active-skill eviction does not reduce the unresolved-proposal count, so mirroring those fields would be wrong-family guidance (Edge 'Cap accounting': operator levers = discard ＋ retention)."
(ii) A9 item 2 Notes cell append："Mirror of CAP_REACHED dict shape with field set pinned per error-and-config-contracts.md §1.1; wrong-family guidance fields (`eviction_candidates`, skill-merge suggestions) explicitly excluded."

**验收（revise subagent 自檢，orchestrator 轉交 r4 gate）**：(1) 八 patch 全部落地且無禁改清單觸碰；(2) Patch A 次序詞 "status-batch-then-audit" 三處一致（§4/D-02/R2）；(3) Patch B 七步枚舉與 C5 (i-a)(i-b)、D-05 enumeration、A9 item 8/catalog §1.1 無矛盾殘留；(4) Patch C 兩處 qualification 皆 cross-ref OQ-009；(5) Patch D 撤回句＋tension record 同時存在於 R9 與 lifecycle §2；(6) Patch E deadlock-free premise 引用 `_gc_best_effort` single call site；(7) Patch G/H code pin 與既有 catalog bullets 零碰撞（VALIDATION_ERROR/PENDING_CAP_REACHED usage pattern 一致）；(8) diff numstat 逐檔回報給 orchestrator。

### Unverified areas routing table（r4）

| # | Boxer unverified area | 路由裁決 | 內容／驗收 |
|---|----------------------|----------|-----------|
| U-1 | local set_proposal_status KeyError×GC 交錯窗口 | **route@implement**（tasks deliverable guard item；lock-discipline 本體＝Patch E fix_now@plan-r2） | Injected-GC-race fault test：apply batch 進行中注入 GC delete → end-state byte-identical or clean refusal，KeyError 炸批不得再現；local 側重點、sqlite 由 BEGIN IMMEDIATE covered。驗收：test 入 SC-006/D-01 guard family、container gate 實跑 |
| U-2 | D-15 footprint 量測定義 | **route@tasks**（pin，不动 plan 文字——frozen #7 disposition 已給 bound） | tasks 在寫 test 前钉死 "measured store footprint" 口徑：計數範圍＝該 scope unresolved-proposal records（proposal files/rows）、temp-file/atomic-rename intermediate 是否計入明文、analytical anchor = quickstart §4 cap×max-size。驗收：tasks 項含口徑定義＋assertion 公式 |
| U-3 | get_archive shape {key,scope,content} vs D-05 digest 接口擴充無 contract 行 | **absorb → fix_now@plan-r2**（Patch B(iii) 一句；零邊際成本因 C5/§5 正在改寫） | Prepared step reads content+digest together inside boundary；mechanism implement discretion（frozen #12 reserved-alternative 先例）；observable contract unchanged。驗收：§5 operationalization 含該句 |
| U-4 | uvicorn sockets-kwarg floor 版本區間（pyproject `uvicorn>=0.29` vs verified-on-0.54.0） | **route@tasks verification item**；container-gate 實解析為準（Principle I——host 安裝不構成證據） | e2e harness（tests/_e2eutil.py pattern、D-07 sockets path）若解析版本不支持 kwarg → gate loud red，自然捕獲；tasks 項：gate 綠即驗收通過，僅當實測證明 floor < 實際需求時 bump pyproject floor 並在 tasks notes 記錄證據。plan Technical Context "verified 0.54.0" 句不改（honest scoping 已在）。 |

### Follow-up register delta（r4；r3 FROZEN v1.0 各行不改寫，本節僅增補）

| 項目 | 去向 | 內容 |
|------|------|------|
| OQ-009（既有行） | follow-up batch（不变） | MOVE cross-scope edge validation——**新增一致性附注**：plan-r2 Patch C 已在 contracts/§3＋coverage row 写入 qualification 並双向 cross-ref 本條；follow-up intake 時以该 qualification 文字為 shipped-state 描述基準，不得引用未限定之 absolutism 句 |
| FP-P1～FP-P8 closure 追踪 | plan-r2 gate | r4 gate（boxer-check-plan round 2）若再報八條中任何一條同 Target 同根因 → 對應指紋 strike=2；M5/MO1/UV3 core exploit 任何復活＝strike 3 → halt＋請示用戶 |
| U-1／U-2／U-4 | implement／tasks | 如上路由表——三項皆入 tasks deliverables 追蹤，非 follow-up batch |

> **Frozen 聲明沿用**：r4 八 patch 全部為 triage-r4 裁決之文字層修補（限定/操作化/证据诚实記錄），無新增 binding deliverable、無範圍擴張——不构成 register amendment；frozen v1.0 十五項及其驗收條件原样有效。plan-round2 revise 完成後由 orchestrator dispatch boxer-check-plan r2 gate。

## Round: boxer-check-plan r2 → triage-r5（2026-12-24，plan gate closure 轻量登録裁決；HYPERDRIVE ON，向用戶提問＝0）

> 取證基點（全部實讀複核 working tree @HEAD `0e10feb`；本 subagent 零 git 寫操作、唯一寫作物＝本檔 append。PREFIX 基線：append 前 313 行、md5 `143990462dc87e9e51bc587efec4b52e`）：
> **F-R5a**（R2-L1 縫確認）：lifecycle contracts §5 Defaults row L47 dash-clause「GC `keep_days==0` early-return already exists both backends — no GC logic change for the default path」實讀在；§2 L15 formula 無條件（marking duty 無 retention 前提）；§6 L58 Patch E pin「**Marking runs independently of retention knobs** — a `keep_days==0` early return gates pruning only, never FR-009 expired-marking」intact → 殘句 vs marking-always 縫成立。HEAD 源碼複核：local.py `gc_expired_proposals`（def L494、L495 起 early-return）與 sqlite.py 同名函數（def L487）皆 `keep_days==0 → return 0` 且對 pending **零 expired-marking**（local 只 unlink 非 pending；sqlite 只 DELETE `status != 'pending'`）⇒ shipped defaults（0/0）下 GC 永不 mark＝exploit 前提屬實；binding hierarchy（§2 無條件公式＋§6 pin＋r4 clarification）可正確解歧 → 採 boxer LOW 不升 MEDIUM。
> **F-R5b**（R2-L2 字節實證）：`\"` 偽影精確命中 contracts 兩行——dependency-validation.md L55（``str(fm.get(\"description\") or \"\")`` 內含 4 個 `\"`）與 error-and-config-contracts.md L11（field-set pin ``error:\"PENDING_CAP_REACHED\"`` 內含 2 個 `\"`）；源碼 local.py restore region（L477–478）實字節為 plain quotes 無反斜線 ⇒ byte-unfaithful 確認。**上游歸因實證**：本台賬 L267/L291（r4 production-ready 文字）自身即含 `\"`——revise r013 奉命逐字正確（runs.jsonl r013 notes②已如实記錄「照錄轉義偽影…一行 follow-up 可正規化」），上游 owner＝triage r4 ledger text 本身。**邊界排除**：boxer-findings.md L48 `['\"]?` 為 regex character-class 的合法寫法且屬 specify-era 舊產物；hyperdrive-state.md L9/L10 之 `\"` 為對 finding 的描述性引用——均非 contract 規範文字，不入 RQ-2。
> **F-R5c**（gate 狀態核對）：hyperdrive-state.md＋runs.jsonl 交叉核對——r013 plan-revise commit `5317a5e` patches A–H 逐字落地（台账錨點全命中、DR-R3F01 blockquote md5 兩 commit 相同、A9 identifier 只增不減）；r014 boxer-check-plan round 2 verdict＝**gate PASS → tasks**。本節為 gate PASS 後之轻量登録收條：FP-P1~P8 封账、R2-L1/L2 matching＋路由、tasks dispatch 输入冻结 v2.0。plan 產物默认不 reopen（两条均 LOW、boxer 已供 production-ready remediation）。

### boxer r2 gate PASS 記録 ＋ FP-P1~P8 封账

- **Gate**：boxer-check-plan round 2（r014）verdict＝PASS。FP-P1~P8 **8/8 CLOSED、零 recurrence、零 strike 升級**——逐条 closure 经 boxer 独立验证（台账 A–H production-ready ↔ HEAD 程序化逐字比对 20 条引句全扫＋源码取证双实证）。
- **封账裁決**：FP-P1～FP-P8 全部标記 **CLOSED@plan-r2-gate**；strike=1 歷史行依 append-only 保留不改寫（Constitution III）——closure 以本節新行記録。r4 register delta「FP-P1～P8 closure 追蹤 | plan-r2 gate」行随本節結清；implement 階段若再報八條中任何一条同 Target 同根因 → 對應指紋 strike=2（警戒隨 tasks/implement  Carry-Forward）。
- **M5/MO1/UV3**：boxer r2 plan 層零復活 independently re-confirmed（FR-013 L188 closure 逐字 intact、SC-014/SC-013 anchor untouched、D-14 fail-closed 未被攻擊）；strike=2 history 狀態不变、警戒保留至 implement 終驗。
- **禁改清單零觸碰**：DR-R3F01 md5 `9f02b8…` 兩 commit 相同、A9 identifier 零改名、legacy-test「無断言」断言独立复验属實（r014 anchor）。

### 指紋方案增補與 matching 裁決（r5；上文歷史表不改寫，本節為準）

| ID | 指紋描述符（正規化 Target＋根因） | r5 matching 裁決 |
|----|-----------------------------------|------------------|
| **FP-R2L1**（boxer id R2-L1） | `contracts/proposal-lifecycle-contracts.md#§5-defaults-row-dash-clause × §6-patchE-marking-pin + §2-formula` — defaults-scoping-vs-unconditional-obligation：殘句「no GC logic change for the default path」在 shipped defaults（0/0）下誤導——偷懶实作者按 §5 字面把 FR-009 expired-marking 留在 early-return 之後 ⇒ default config 下 GC 永不 mark、FR-009 不合規且 cap-accounting 表面無感；根因＝文字層 scoping 誤述（非 lock discipline） | **新指紋，strike=1**。non-recurrence vs FP-P5：FP-P5 Target＝§2-L20/§6 write-discipline × gc/set_status 锁縫、remediation（Patch E lock pin）已逐字 closure 且 r2 gate byte-复验；本條 Target＝§5 defaults row 殘句、根因＝scoping 誤述，end-state failure mode 相異（FR-009 marking omission vs race torn/KeyError）。**Pre-exists since plan-r1 contract 撰寫**；boxer-check-plan-r2 首次登録。Matcher keyword：defaults-row-scoping-vs-binding-obligation——其他 row/clause 殘句與 binding obligation 矛盾之同類誤述再發按本指紋計數（本輪 closure 註記不计）。 |
| **FP-R2L2**（boxer id R2-L2） | `contracts/dependency-validation.md#§5-operationalization-replica × contracts/error-and-config-contracts.md#§1.1-field-set-pin` — escape-artifact-byte-unfaithfulness：規範 prose 携帯 literal `\"`、与源碼字形（local.py L477–478 plain quotes）不符 → literal grep zero-hit 誤判 removal「不存在」＋copy-paste 進 test fixture 產生與 runtime 不符期望字串；根因＝上游台账文字（r4 triage-log L267/L291），revise 奉命逐字正確、非 revise 缺陷 | **新指紋，strike=1**（採 boxer 建議）。**上游 owner 如实記録＝triage r4 ledger text 本身**——本條為該上游 defect 的首次 honest 登録；台账歷史行不改寫（Constitution III），修正只落下游 contract bytes（RQ-2）＋本節 attribution。Matcher keyword：escape-artifact-in-normative-prose——其他規範文字位点再發 byte-unfaithful 偽影按本指紋計數；**ledger 歷史行命中不計 recurrence**（origin 記録、append-only 保護）。 |

### r5 裁決行（append-only；closure 以新行記録、不改寫歷史行）

```
日期        | stage               | fingerprint      | verdict
2026-12-24 | boxer-check-plan-r2 | FP-P1~FP-P8      | 封账：8/8 CLOSED@plan-r2-gate（boxer r2 逐条独立验证、零 recurrence 零 strike 升级；strike=1 歷史行依 append-only 保留）。追蹤行随本節結清；implement 階段同指紋再報→對應 FP-Px strike=2。
2026-12-24 | boxer-check-plan-r2 | FP-R2L1          | strike=1（新指紋，matching 見上表）必修 fix_now — 路由 **plan quick touch-up RQ-1**（tasks dispatch 前、非 tasks doc-absorb；理由見路由裁決節）。採 boxer production-ready 限定句原文。LOW non-blocking gate；binding hierarchy 可解歧故不升 MEDIUM，但殘句為 tasks-drafting 期 live trap → dispatch 前即修。
2026-12-24 | boxer-check-plan-r2 | FP-R2L2          | strike=1（新指紋；上游 owner＝r4 ledger text、honest attribution）必修 fix_now — 路由 **plan quick touch-up RQ-2**（tasks dispatch 前）。两行去反斜線 byte-level 修正。LOW non-blocking gate；test fixture 消費 contract 引用字串 → byte-faithful 為 tasks 產出正確性前提，故先修後 dispatch。
```

### 路由裁決：RQ-1/RQ-2＝plan quick touch-up（pre-tasks-dispatch）——理由＋production-ready 边界

**裁決**：两條均 **quick-touch-up@plan、單一極小 revise pass、tasks dispatch 前完成**；不採 tasks doc-absorb。理由：
1. **r4「LOW 同輪收編」先例適用**：两条皆 contract/normative text patch；defer 至 tasks 將迫使 tasks subagent grep-copy/draft 未經下游清洗的規範字串——R2-L2 尤為致命：test fixture 必 copy-paste contract 內引用的源码表達式，偽影未修則任務第一步即產出與 runtime byte-不符的期望字串（boxer exploit 原文）。
2. **RQ-1＝live compliance trap**：§5 殘句正是 tasks 枚舉 FR-009 deliverable 時會引用的文字；dispatch 前修复使全部 downstream items 引用乾淨 contract text，不必携「小心 §5」caveat 入交付物。
3. **零裁決空間 patch**：两条 remediation 皆 boxer r2 自供 production-ready 原文（限定句＋去反斜線），revise pass 無設計 discretion → re-burn 風險≈0；驗收＝對 supplied 边界 byte-compare，非新一輪 adversarial review。**diff 偏離 supplied 边界＝新 finding 登録（非 recurrence）**，orchestrator 按下方驗收式核對即可。
4. **frozen declaration 一致性**（r4 F-P3 特别裁決先例）：限定句係 honest qualification（收縮範圍宣稱）、偽影正規化係 byte-fidelity correction——均零新增 binding deliverable、零範圍擴張 → 不构成 register amendment；v2.0 之增補全數有 ledger 出处，非 silent expansion。
5. **gate PASS 審計链**：micro-pass 在 gate closure 記録内显名（本節＋hyperdrive-state 由 orchestrator 更新），commit id 入 runs.jsonl；boxer 不重烧的條件＝diff 與 supplied 文本 byte-一致——該條件可機械验证，故安全。

**RQ-1 边界（FP-R2L1）— contracts/proposal-lifecycle-contracts.md §5 Defaults row（現行 L47）**：
dash-clause 句尾「…no GC logic change for the default path」之後追加 boxer 原文限定句（joint punctuation 可最小演繹；建議附 provenance tag 供 matcher 追溯）：

> "; the early return gates retention-based pruning only; the FR-009 expired-marking duty (§2/§6) applies regardless of retention knobs. (triage-r5 RQ-1 qualifier — boxer r2 R2-L1)"

**RQ-2 边界（FP-R2L2）— 兩行去反斜線、零其他 byte change**：
- **RQ-2a**：contracts/dependency-validation.md 現行 L55——inline-code replica ``str(fm.get(\"description\") or \"\")`` → 源碼字形 ``str(fm.get("description") or "")``（该处 4 個 `\"`→`"`；周围文字零改動）。
- **RQ-2b**：contracts/error-and-config-contracts.md 現行 L11——field-set pin ``{ok:false, error:\"PENDING_CAP_REACHED\", message, scope, count, cap}`` → `{ok:false, error:"PENDING_CAP_REACHED", message, scope, count, cap}`（2 個 `\"`→`"`）。
- **顯式排除**：triage-log.md L267/L291 歷史行（origin 記録，append-only 不改寫）；boxer-findings.md L48（regex character-class 合法 Escape、specify-era 旧產物）；hyperdrive-state.md L9/L10（描述性引用）。

**驗收（revise 自檢 → orchestrator git-diff 核對後随 r5 登録抽验）**：
(1) `grep -rnF '\"' specs/003-boxer-hardening/contracts/*.md` **零命中**；
(2) diff numstat 恰為三檔各一行 in-place change（lifecycle L47／dep-validation L55／catalog L11：每檔 1+/1−），無任何第二處改動、無其他檔案觸碰；
(3) RQ-1 限定句與 boxer supplied text character-identical（joint punctuation 除外）；RQ-2a/2b 除反斜線外零字元差異；
(4) §2/§6/A9 及其余条款零觸碰；spec.md/quickstart.md/constitution/src/ 零觸碰。

### UV-R2a/b/c 裁決

| # | Boxer unverified area | 裁決 | 內容／驗收 |
|---|----------------------|------|-----------|
| **UV-R2a** | Patch E marking 重构后 gc_expired_proposals 锁获取顺序 contract 未钉 statement-level → implement discretion；tasks 連同 U-1 fault test 一并验 | **採納為 in-bounds implement discretion**——Patch E 边界（同一把 `scope_write_lock(scope)`＋deadlock-free premise single call site L676 post-release）已 pin observable obligation；implementation-internal statement-level 次序不入 contract（r4 frozen declaration 先例一致：pin obligation 不 pin 实现内部序）。 | 驗證併入 U-1 fault test acceptance surface：injected-GC-race scenario 通過＝deadlock-free＋KeyError 炸批不再現両者成立。tasks 清単記錄一行：statement-level lock order＝implement discretion、驗收帰 U-1（见 C-7）。 |
| **UV-R2b** | local flush 次序 applied-status vs invalidations（r1 defended surface #2／OQ-006 prefix-window class） | **as-is documented 不 escalate**——採 boxer 自身建議。§4 Atomic-batch row 已 honest document staged-commit buffer＋held-lock flush＋OQ-006 residual window；batch 内次序為 atomic batch 内部实作細節（clean-exit all-or-nothing，observable end-state 不变）。 | 無 tasks/implement 新義務；r1 closure 註記 #2＋本註記联合防復烧。若 implement 期実証 observable diverge → **新指紋登録**（非 UV-R2b recurrence——boxer 已明示不 escalate、本輪未起賬）。 |
| **UV-R2c** | R2-L1/L2 下游吸收路徑超 gate 權限 → 移交 triage 裁決 | **本節已裁**＝quick touch-up@plan pre-dispatch（RQ-1/RQ-2），見上方路由裁決節。 | 驗收帰該節四條；closure 以 micro-pass commit＋grep hook 零命中記録於下一次登録。 |

### 攻撃過但守住 closure 註記（boxer r2 新復認 10 面＋前輪 15 面——下輪勿重複烧；引用 boxer r2 原清單）

**r2 十面**：①crash-window 單邊安全論実証（history rows 先于 status batch 落地可重建 audit、recorded-but-not-landed commit 不可能）；②七步 precedence 全序無空隙；③RESTORE_REJECTED re-home client-compat（legacy test 零断言独立复验属實）；④Patch C exemption 恒真性（`_move_skill` L800–815 僅改 scope、depends_on 原样携帶）；⑤Patch D append-only 双陳述形態合规；⑥Patch E deadlock premise single call site L676 post-release；⑦禁改清單零觸碰（DR-R3F01 md5 兩 commit 相同、A9 identifier 零改名）；⑧A9 collision post-patch zero；⑨OQ-006 extension 三方一致；⑩data-model audit 段零矛盾。
**前輪十五面**：見 r4「本輪裁決匯總」節「攻撃過但守住」①–⑮原文（append-only 保留不改寫）——両清單合计為 implement 階段 boxer 之完整 defended-surface 記録；同面再報＝新指紋 candidate、不属此類 recurrence。

### Strike 現況終態表（r5 snapshot；歷史行不改寫，本節為準）

| 指紋 | strike | 狀態 |
|------|--------|------|
| H1・H2(mandate)・M1–M4・MO2・R2-H1・R2-M1 | 各 1 | CLOSED（r2/r3 gate；不变） |
| **M5**・**MO1**・**UV3** | **2（history）** | CLOSED@r3-gate——plan 層零復活由 boxer r2 independently re-confirmed；**警戒保留至 implement 終驗**，任何復活＝strike 3 → halt＋請示用戶 |
| R3-F01 | 1 | stored/routed——DR-R3F01 verbatim blockquote md5 stable 兩 commit（r2 gate 复验）；family flag 有効 |
| UV4・UV5 | 各 1 | route@implement／plan-resolved by D-15（不变） |
| **FP-P1～FP-P8** | **各 1** | **CLOSED@plan-r2-gate——封账確認**；strike=1 歷史行依 append-only 保留；implement 期再報＝對應 strike=2 |
| **FP-R2L1・FP-R2L2** | **各 1（new）** | fix_now quick touch-up RQ-1/RQ-2 pre-tasks-dispatch；closure 以 micro-pass commit＋驗收四条記録於下一次登録 |

- **三振確認行**：**NO THREE-STRIKE**——全台账無任何指紋達第三次出現；M5/MO1/UV3 保持 strike=2 history、未升級（boxer r2 plan 層零復活実証）；本輪新起賬两条皆 strike=1。**plan gate closure、無 halt、無需請示用戶**；HYPERDRIVE 推進至 tasks 照常，前置条件＝RQ-1/RQ-2 micro-pass 完成並通過上方驗收四条。

### Tasks dispatch 输入冻结版 v2.0（triage-r5 freeze；orchestrator 原文注入 tasks subagent prompt）

> **基準**：spec gate CLOSED＋plan gate PASS@boxer-r2（commit `5317a5e`）＋RQ-1/RQ-2 micro-touch-up landed。**tasks 產出物＝tasks.md（＋checklists 按需）；不改产品代碼、不起草新規範文字——一切規範引用指向 contracts/plan/research/spec 条款出處**。Constitution I：容器門 `make test` 唯一判定；III append-only；V evidence-not-verdict。
> **禁改清單（tasks 期）**：spec.md、quickstart.md、constitution、src/、contracts/*.md、plan.md 本文、research.md、data-model.md——tasks 發現上述檔案缺陷 → halt 回報 orchestrator 立 finding/register-amendment candidate，**禁止自行修改或 silent 增補**。
> **Coverage reconciliation duty（frozenset 完整性保険）**：tasks.md 必须逐项对照 plan coverage map 与本冻结清単双向核对——coverage map 有而本清単无之项目按「消費項」补入并在 tasks notes 標注 ledger 出处（plan coverage-map row、非 silent）；本清単有而出處無法对应条款之項目 → halt 回報。

**A. Frozen register v1.0（r3 十五項）處置現況表**（原文見上方「Follow-up register — FROZEN v1.0」節，各行不改寫；此表為現行 owner/狀態）：

| # | 項目 | 現行去向／狀態 | 承載錨點 |
|---|------|----------------|----------|
| 1 | UV-a sqlite txn boundary | CLOSED——plan D-01 解决（count+insert 同一 BEGIN IMMEDIATE；local scope flock across count+writes）；guard test 義務转 tasks（見 C-1） | lifecycle §3 Atomic-unit rule＋Guard-obligation row |
| 2 | UV-b sibling-invalidation 逐路徑核驗 | CLOSED——plan r1 確認、FR-011 unconditional trigger 不变量落地 | lifecycle §4 Ordering row；plan D-02／research R2 |
| 3 | UV-O2b entry-level 比較口徑 | CLOSED——entry 級為唯一口徑钉死 | dependency-validation §2–§3（Patch C qualification 同段） |
| 4 | A9 定名類全集（8 行） | CLOSED@plan r1/r2——全部定名、identifier 只增不減零改名、collision zero（r014 复验） | plan §A9；error-catalog §1.1/§1.2 |
| 5 | MO3/UV-1 NFR-002 defense matrix | 半閉環——plan 產出矩陣、缺口 **5 項落 tasks guard tests（carry-forward：tasks.md 必須逐項 named）** | plan coverage/guard matrix；r010「missing=4→5 tasks」 |
| 6 | H1 legacy 測試列挙 | CLOSED@plan——encode-superseded dangling-allowance legacy 恰 1 條入 SC-002 named-list；「被改legacy 測試須録反転理由」為 standing rule（見 C-10） | SC-002 named-list；plan |
| 7 | UV5 cap×size 負載 sanity | CLOSED@plan r1——D-15 承接（e2e scenario＋footprint 口徑，見 B/U-2） | plan D-15 |
| 8 | UV4 IPv6 ::1 雙棧 | route@implement——SC-008 e2e 於容器門実測；flaky 另行路由（tasks 只録 note、見 C-10） | spec SC-008/A7 |
| 9 | UV-c display 半（placeholder-diff→full-diff-at-propose） | follow-up batch——列入下一批 findings 收件清単即閉環；本輪 tasks 無義務 | spec L264/L271 out-of-scope note |
| 10 | R3-F01 remediation 落地 | CLOSED@plan r1/r2——DR-R3F01 verbatim blockquote（md5 stable）；**tasks deliverable＝SC-014 variant seed（見 C-4）** | dependency-validation DR-R3F01 blockquote＋Reachability 段 |
| 11 | legacy-archive unparseable depends_on 可達性 | CLOSED@plan r1——結論 NOT reachable via legitimate ingest；殘餘＝out-of-band corruption only；条款以 full binding strength defense-in-depth 落地 | dependency-validation「Reachability context」段（frozen #11 recorded） |
| 12 | sqlite restore parse-parity | route@implement——#10 落地後両 backend observable-identical（refusal 於序列化邊界内、零寫入）；parse check 挂載実作細節＝implement discretion（tasks 録 note、見 C-10） | dependency-validation §5 operationalization＋fault-precedence step 5 |
| 13 | F-R3-02 surface 措辭對齊 | CLOSED@plan r1——三處指向 named surface `search_skills.unresolved_legacy_dependencies` conditional presence（orchestrator diff 独立核対属實） | spec US1-s6／Key Entities；plan named-surface row |
| 14 | F-R3-03 NFR-003 cross-ref | CLOSED@plan r1——spec L271 out-of-scope note 同時点名 Principle II＋(NFR-003)（三 fragment polish、已获编排器授权） | spec L271 note；r010 |
| 15 | Removal-probe mutation probes | **tasks-owned deliverable（見 C-6）**——SC-011/012/013/014＋#10 variant 逐一可紅性、容器門実跑一輪 | spec 可紅性条款；r3 register #15 |

**B. r4 delta（U items ＋ PATCH 落地後新增消費項）**——ledger 出处＝triage-log r4「Unverified areas routing table」＋「Follow-up register delta」：

| 項目 | owner | 內容／驗收 |
|------|-------|-----------|
| **U-1** injected-GC-race fault test | tasks deliverable（implement 实作） | apply batch 進行中注入 GC delete → end-state byte-identical or clean refusal、KeyError 炸批不再現；local 側重点、sqlite 由 BEGIN IMMEDIATE covered；UV-R2a lock-order discretion 驗收併入。 acceptance：test 入 SC-006/D-01 guard family、容器門実跑 |
| **U-2** D-15 footprint 口徑 pin | tasks pin item（写 test 前） | 「measured store footprint」口徑定義：計數範圍＝該 scope unresolved-proposal records；temp-file/atomic-rename intermediate 是否計入明文；analytical anchor＝quickstart §4 cap×max-size。驗收：tasks 項含口徑定義＋assertion 公式 |
| **U-4** uvicorn floor verification | tasks verification item | 容器門実解析為準（Principle I——host 安装不構成証拠）；gate 綠＝驗收通過；仅當実測証明 floor＜実際需求時 bump pyproject floor 并在 tasks notes 録証拠。plan Technical Context「verified 0.54.0」句不改 |
| **P-A**（Patch A 義務） | tasks/implement | SC-006 fault-injection tests assert end state **含 audit store** 両 backend＋次序詞 status-batch-then-audit 三處一致（§4/D-02/R2）；OQ-006 prefix-window worst-case assertion（apply landed 而 audit row 缺失＝recoverable；recorded-but-not-landed 不可能） |
| **P-B(v)**（Patch B coverage anchors） | tasks/implement | FR-013 test anchors 落地＝US5-sc2 unexpected-state variant＋validator-rerun corrupted-payload case（no new SC——spec text already anchored；见 C-3） |
| **P-C**（OQ-009 一致性附注） | follow-up batch（非本輪 tasks） | tasks 只需知：MOVE carryover out-of-batch；shipped-state 描述基準＝dep-validation §3 qualification 文字、不得引用未限定 absolutism 句 |
| **P-D**（Patch D tension record） | doc-layer CLOSED@plan-r2 | implement 禁止由 FR-009/US4-s2 wording re-litigate `now > expires + G`——禁 Litigation 義務写進 tasks notes 防 implement 期重複烧 |
| **P-E**（Patch E non-normative note） | implement discretion | sibling-invalidation may treat vanished records as no-op（defense-in-depth、非契約）；随 U-1 一併実作/驗證 |
| **P-F(ii)**（Patch F doc duty） | tasks 録 doc deliverable item | delivery documents surface split：`unresolved_legacy_dependencies` lists extractable declared ids only；parse-failed skills 由 delete-side refusals 點名、不 surfaced——与 D-14/§6 pin 同批交付 |

**C. RQ 處置＋本輪 tasks deliverables 総清単（paste 主体，按序注入）**：

0. **基準声明**：一切 contract 引用以 RQ-touch-up 後 HEAD 為準；開工前 self-check `grep -rnF '\"' specs/003-boxer-hardening/contracts/*.md` 必須零命中——非零＝RQ 未落地，**halt 回報、不得绕行自行清洗**；lifecycle §5 引用必含限定句「the early return gates retention-based pruning only; the FR-009 expired-marking duty (§2/§6) applies regardless of retention knobs」。
1. **racing-propose cap guard tests ×両 backend**（frozen #3／lifecycle §3 Guard obligation）：cap N＋concurrent propose 超 N → exactly N accepted、其餘 `PENDING_CAP_REACHED`、零額外 records stored；与 spec Edge L147 serialization-boundary 列挙配對。
2. **SC-006 audit-store end-state assertion family**（P-A）：fault injection 断言含 audit store 両 backend＋status-batch-then-audit＋OQ-006 worst-case 断言。
3. **FR-013 restore variant seeds ×2**（P-B(v)）：US5-sc2 unexpected-state → `RESTORE_REJECTED`／點名／零寫入＋validator-rerun corrupted-payload → `RESTORE_REJECTED`／零寫入；両 backend observable-identical；七步 fault-precedence first-failure-wins 一致性覆盖。
4. **SC-014 variant seed**（frozen #10）：unparseable-depends_on archive → apply-time refusal、點名 `DEPENDENCY_UNRESOLVED` naming structural defect／零寫入／両 backend——DR-R3F01 verbatim 条款為準、語義不改寫。
5. **MO3 matrix 5 項缺口 guard tests**（A-#5 carry-forward）：逐項 named＋acceptance anchor（對 plan coverage/guard matrix row）。
6. **Removal-probe deliverables**（frozen #15）：逐一移除 base exemption／warning obligation／surface obligation／FR-004 revalidation／FR-013 restore validation → 對應 seeded tests 必転紅、gate 不得維持綠；SC-011/SC-012/SC-013/SC-014＋#10 variant 全覆盖；容器門実跑一輪。
7. **U-1 injected-GC-race fault test**（B）＋UV-R2a：statement-level lock order＝implement discretion、驗收帰本項（deadlock-free＋KeyError 炸批不再現両成立）。
8. **U-2 footprint 口徑 pin**（B，D-15 test 撰寫前完成；含 assertion 公式）。
9. **U-4 uvicorn floor verification item**（B；gate-green acceptance formula＋bump-only-with-evidence 規則）。
10. **Standing-rule／note items**：(a) 任何被修改之 legacy 測試在 tasks deliverables 列明反転理由（frozen #6/H1 義務）；(b) sqlite parse-parity（#12）与 ::1 雙棧 e2e（UV4/#8）為 implement-phase notes 録named 条款出處；(c) P-D re-litigation-prohibition＋P-C OQ-009 out-of-batch 知識点写進 tasks notes。
11. **boxer handoff checklist 引用**：plan-stage 報告（r010）第 6 節 13 項 tasks-handoff 清單已由 plan r1/r2 全數消化入產物——A9 定名 rows、coverage map anchors、guard 義務、MO3 matrix 5 tasks 缺口、H1 named-list、#10/#11 落地處置、D-15 等；tasks **经指針消費 plan/research/contracts 条款、不另行推導**；發現任何 handoff 項無承載落点 → halt 回報 orchestrator 立 register-amendment candidate（禁止 silent 自補）。
12. **Coverage reconciliation duty**：見上方基準区——plan coverage map ↔本清単双向核对，両方向缺口各按其規則处置。

> **Frozen declaration v2.0**：本清単＝triage-r5 freeze 版；構成＝Frozen register v1.0 處置表（A）＋r4 delta（B）＋RQ 處置与 deliverables 総清単（C）＋引用承載（C-11）。每項增補皆有 ledger 出处（r3 register／r4 routing table／r5 裁決行），非 silent expansion——不構成 register amendment；r4 F-P3 特别裁決先例适用。tasks subagent 不得新增超出本清単之 binding deliverable——發現必要時 halt 回 orchestrator 走 register amendment 流程。tasks dispatch 前置条件＝RQ-1/RQ-2 micro-pass commit 落地＋驗收四条通過。
