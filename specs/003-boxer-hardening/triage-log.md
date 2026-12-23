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
