# Retrospective — 004-mcp-workflow-tools（feature 交付后覆盤審計）

> run r087 · stage=retrospective · round 1 · 生成日 2026-12-31 · 分支 hyperdrive/r087（base 503aa83）
> 依 `speckit-summary` v7 執行（鏡像 `skills/speckit-summary.md`）：聚合→歸因→生成→ontology→收尾。
>
> **數據來源**：`events.jsonl` fold 重放（419 events；state_transition×173 / run_dispatched×86 / session_bound×86 / metrics_backfilled×59 / commit_landed×15）＋ `open-questions.jsonl`（17 條）＋ `triage-log.md`（T1–T24）＋ `hyperdrive-state.md` ＋ spec/plan/tasks/data-model/contracts/checklists 產物。非 runs.jsonl 直讀（本 feature 為新台賬）。
>
> **覆蓋率截止**：聚合基準＝master `503aa83` 時點的台賬狀態——r001–r086 全部 86 run 俱在。**本 run（r087）自身的 lifecycle events 不在聚合內**（worktree 凍結＋自指悖論：覆盤不能包含自身的台賬寫入）；r087 事件於 worktree 合併後進入主台賬，不影響本報告任何數字。
>
> **只讀分析**：未改寫任何台賬或階段產物；唯一新產出＝本檔（技能禁止事項 compliant）。
>
> **metrics 覆蓋率**：59/86 runs（68.6%）有 `metrics_backfilled`（duration/tokens 之源）；27 條未回填，集中於 integrator（8/11）、metrics agent 自身（11/11）、verifier（3/11）與尾段交付 run（r079/r084/r085/r086）。台賬未記錄未回填原因（源限制 vs 查詢失敗不可辨——見 §5.6 記錄 6 與 A6）。效率結論以回填樣本＋輪次/取消數為準，各表如實標覆蓋。

---

## ① Executive Summary

1. **總時長**：run duration 總和 75,970s ≈ **21.1h**（並行執行加總）；wall-clock **18h35m**（2026-12-30 17:23 → 12-31 11:58 UTC）；implement 階段 wall 9.3h、佔 duration 總和 79.3%。
2. **總 tokens**：uncached burn **5,418,022**（input 3,559,003 / output 598,361 / reasoning 1,260,658）；cache_read 72,628,623；合計 78,046,645。回填覆蓋 **59/86 runs（68.6%）**——27 條未回填之消耗未計入（覆蓋率上限，如實披露）。
3. **返工輪次**：**3 次 stage rework**（specify r2 / plan r2 / tasks r2-absorb，全部單輪收口、無 round 3）＋ **1 次執行缺口修復**（r080/T23）；implement **31/31 任務首轮落地、0 任務級重派**。返工總成本 ≈5,920s / 645,283 burn（burn 的 11.9%）。
4. **OQ 數**：**17 條**（OQ-001–017）全數自動採納閉環（hyperdrive-auto，無用戶停等）；prompt_fix_candidates 濃縮為 **3 條改寫**（PF-1/PF-2/PF-3）＋ 1 條合併跟進（PF-4/A11(d)）。
5. **strike 數**：**T1–T24 全部 strike=1**；三振出局 **0**、known-issues 升級 **0**、findings 駁回 **0**（22 條 gate findings 實讀核對全部屬實）。
6. **驗收**：boxer-accept **ACCEPT**（blocking 0；F1–F9 全 recorded non-blocking，修復路由 Hold for user direction）；交付判定 **f66e737**（container gate GREEN 1,223＋7 設計内 skip＝1,230、quickstart 122/122）；台賬終態 503aa83。
7. **一次通過率**：**84/86 verified（97.7%）**；2 條 failed 均為 gate-fail（r002 specify / r010 plan），皆下一輪 rework 閉環。
8. **總體結論**：pipeline 健康——首轮率高、返工單輪收口、strike 紀律有效、無三振。遺留集中三處：(a) T24 九條非阻塞 finding（含 1 條 model 驗證與 live 實踐 100% 衝突）；(b) 技能層兩階段跟進三項（ledger 枚舉/驗證示例、boxer severity 枚擊、A11(d)）；(c) 台賬元數據覆蓋缺口（backfill 68.6%、尾段 commit 事件缺 4、agent 標識漂移、model 全 null）。

---

## ② 執行效率

### 2.1 per-stage 聚合（events fold 重放）

| stage | runs | duration 總和 | duration 均值 (n) | burn 總和 | burn 均值 (n) | round 分佈 | 終態 | 覆蓋率 |
|---|---|---|---|---|---|---|---|---|
| precheck | 1 | 106s | 106s (1) | 11,604 | 11,604 (1) | r1×1 | verified×1 | 1/1 |
| specify | 3 | 2,669s | 889s (3) | 167,961 | 55,987 (3) | r1×2, r2×1 | failed×1→rework、verified×2 | 3/3 |
| boxer-check-specify | 2 | 1,957s | 978s (2) | 196,355 | 98,177 (2) | r1×1, r2×1 | verified×2 | 2/2 |
| triage | 2 | 3,079s | 1,539s (2) | 228,916 | 114,458 (2) | r1×2 | verified×2 | 2/2 |
| plan | 3 | 2,579s | 859s (3) | 366,896 | 122,298 (3) | r1×2, r2×1 | failed×1→rework、verified×2 | 3/3 |
| boxer-check-plan | 2 | 2,004s | 1,002s (2) | 299,391 | 149,695 (2) | r1×1, r2×1 | verified×2 | 2/2 |
| tasks | 3 | 1,432s | 477s (3) | 218,038 | 72,679 (3) | r1×2, r2×1 | verified×3 | 3/3 |
| boxer-check-tasks | 1 | 711s | 711s (1) | 130,145 | 130,145 (1) | r1×1 | verified（PASS＋F1–F7 absorb） | 1/1 |
| **implement** | **54** | **60,251s** | 1,506s (40) | **3,767,155** | 94,178 (40) | r1×54 | verified×54 | **40/54** |
| metrics | 14 | 1,182s | 591s (2) | 31,561 | 15,780 (2) | r1×14 | verified×14 | **2/14** |
| boxer-accept | 1 | n/m | n/m (0) | n/m | n/m (0) | r1×1 | verified（ACCEPT） | 0/1 |
| **合計** | **86** | **75,970s** | — | **5,418,022** | — | — | 84 verified / 2 failed | **59/86** |

註：specify/plan/tasks 各含 1 個 speckit-git 階段收尾 run（r009/r016/r020）。implement 未回填 14 條＝integrator×8（r023/r028/r040/r046/r052/r067/r073/r081）＋verifier×3（r069/r075/r083）＋r079/r084/r085；metrics 未回填 12 條＝白龍馬×11＋r015。burn 均値以回填 n 計。

### 2.2 最長板分析

- **階段級最長板**：implement——duration 佔 79.3%（60,251/75,970s）、burn 佔 69.5%（3,767,155/5,418,022）。其內 32 個任務/修復 run＋11 integrator＋11 verifier。
- **單 run 最長**：r038（T008 RED concurrency）5,973s、r039（T017 RED fold-unit）5,725s、r037（T007 RED ledger integration）5,293s——三者為 Wave D 三個 RED 測試檔（03:51 並行 dispatch → 05:32 integrator，wall 101 分鐘，最長批次）。
- **單 run 最高 burn**：r039（T017）408,133（總 burn 的 7.5%）；其次 r043（T009）242,507、r037（T007）231,844、r038（T008）225,337。
- **關鍵路徑（depends_on 最長鏈，估算）**：T001→T003→T005→max(T007,T008)→T009→T010→T011→T012→T028→T030→T031；已知任務時長合計 ≈18,175s ≈ **5.0h**（T030/T031 n/m 未計）vs implement wall **9.3h**（02:04→11:23 UTC）→ 批次串行＋依賴等待約佔 46%（估算，T030/T031 無數據）。
- **overhead run 成本**：integrator（11）＋verifier（11）＝22 run；可測部分（n=11）duration 112–378s、burn 13,539–58,698——overhead 佔比低，批次週期未見開銷失控。
- **並行利用**：11 個批次；任務並行度 2/2/3/3/3/3/(1+1)×3/3/4＋1 修復，均值 ≈2.8 任務/批；三對串行尾（T011→T012、T015→T016、T019→T020）均為依賴強制（同檔/接線序列），非調度失誤。

### 2.3 implement per-task 明細（T001–T031＋r080）

| task | run | dispatch (UTC) | duration_s | burn | cache_read | 重派 | 備註 |
|---|---|---|---|---|---|---|---|
| T001 | r021 | 12-31 02:04 | 843 | 51,267 | 1,488,907 | 0 |  |
| T002 | r022 | 12-31 02:04 | 826 | 76,201 | 858,784 | 0 |  |
| T003 | r026 | 12-31 02:31 | 1684 | 118,010 | 1,811,518 | 0 |  |
| T004 | r027 | 12-31 02:31 | 1830 | 93,212 | 1,817,774 | 0 |  |
| T005 | r031 | 12-31 03:12 | 1725 | 108,051 | 1,444,860 | 0 |  |
| T006 | r032 | 12-31 03:12 | 1703 | 45,751 | 482,026 | 0 |  |
| T007 | r037 | 12-31 03:49 | 5293 | 231,844 | 3,093,002 | 0 | RED integration matrix；capacity exemption（F7 裁決） |
| T008 | r038 | 12-31 03:49 | 5973 | 225,337 | 4,991,630 | 0 | RED concurrency matrix；C1 偏離糾偏在案（dispatch 摘要 import 路徑誤導） |
| T009 | r043 | 12-31 05:39 | 3041 | 242,507 | 4,570,815 | 0 | ledger.py 單一序列化邊界；capacity exemption（F7 裁決） |
| T010 | r049 | 12-31 06:39 | 1610 | 164,105 | 2,316,020 | 0 |  |
| T011 | r055 | 12-31 07:14 | 415 | 74,589 | 1,388,071 | 0 |  |
| T012 | r056 | 12-31 07:22 | 580 | 69,235 | 1,167,495 | 0 | 守衛矩陣 #1（D-16/T14 唯一核准 legacy 測試修改） |
| T013 | r033 | 12-31 03:12 | 1762 | 99,845 | 615,721 | 0 | RED gate corpus（SC-001 ≥10 矩陣） |
| T014 | r044 | 12-31 05:39 | 1396 | 125,271 | 654,680 | 0 |  |
| T015 | r060 | 12-31 07:42 | 762 | 88,180 | 2,028,446 | 0 |  |
| T016 | r061 | 12-31 07:55 | 302 | 38,855 | 445,855 | 0 | 守衛矩陣 #2 |
| T017 | r039 | 12-31 03:49 | 5725 | 408,133 | 3,797,171 | 0 | RED fold-unit；burn 全 feature 最高（408,133） |
| T018 | r045 | 12-31 05:39 | 1835 | 106,808 | 1,283,295 | 0 |  |
| T019 | r065 | 12-31 08:12 | 1238 | 145,435 | 4,630,492 | 0 |  |
| T020 | r066 | 12-31 08:33 | 278 | 50,575 | 633,998 | 0 | 守衛矩陣 #3（九工具 set-equality 終態） |
| T021 | r070 | 12-31 08:50 | 2618 | 174,684 | 3,461,786 | 0 | POST-IMPL（RED-first waiver，boxer-check-tasks F3 裁決） |
| T022 | r071 | 12-31 08:50 | 2338 | 127,540 | 1,723,379 | 0 | POST-IMPL（RED-first waiver，同上） |
| T023 | r076 | 12-31 09:43 | 2971 | 126,654 | 2,677,354 | 0 |  |
| T024 | r077 | 12-31 09:43 | 2555 | 122,320 | 2,761,108 | 0 |  |
| T025 | r078 | 12-31 09:43 | 2681 | 92,099 | 1,685,328 | 0 |  |
| T026 | r050 | 12-31 06:39 | 1437 | 81,586 | 670,143 | 0 | README operator docs（carry-over：layout 樹未列 workflow/，範圍外） |
| T027 | r051 | 12-31 06:39 | 1391 | 71,599 | 389,447 | 0 | docs/design.md §8 env 表行 |
| T028 | r072 | 12-31 08:50 | 2304 | 86,378 | 1,178,782 | 0 | 守衛矩陣終審（cumulative byte-compare） |
| T029 | r079 | 12-31 09:43 | n/m | n/m | n/m | 0 | absorb landing 驗證——T23 finding（OQ-016 edits 0/3）由此暴露 |
| T030 | r084 | 12-31 10:50 | n/m | n/m | n/m | 0 | host iteration（非交付證據；commit ba47cb6 經 r084 pending 事件） |
| T031 | r085 | 12-31 10:59 | n/m | n/m | n/m | 0 | 交付判定 make test（f66e737，container GREEN） |
| —(r080) | r080 | 12-31 10:12 | 1162 | 82,426 | 499,133 | — | T23 執行缺口修復（OQ-016 bounded edits 三處，265332b；無 commit_landed 事件） |

**判讀**：31/31 任務重派次數＝0（全部 round 1 落地）；覆蓋 28/31（T029/T030/T031 n/m）。任務級唯一返工環＝T23（T029 驗證發現 OQ-016 edits 0/3 → r080 修復 → 復驗 a833563 → T030 解阻），非任務重派而是獨立修復 run。T030/T031 於尾段由 general 切換為沙悟淨（無數據，僅列見 §2.4）。

### 2.4 agent 配置對比（run_dispatched agent/model ⋈ metrics_backfilled ⋈ 裁決結果）

| 配置（agent/model） | run 數 | metrics n | stage 構成 | duration 均值 | burn 均值 (n) | burn 總和（份額） | 首轮率 | 品質備註 |
|---|---|---|---|---|---|---|---|---|
| general / null | 38 | 37 | specify2·triage2·plan2·tasks2·implement30 | 1,825s | 119,705 (37) | 4,429,098（81.7%） | 35/38 | 主力：全部實質產出；2 條 failed 均為 gate 對象 run（specify r1/plan r1，下一輪閉環，非執行失敗）；implement 30 run 全首轮 |
| 紅孩兒 / null | 5 | 4 | boxer-check×4＋accept×1 | 1,014s | 141,940 (4) | 567,761（10.5%） | 3/5 | r007/r014 為 rework 復核（round 2，均 PASS）；5 次審計產出 34 條完整記錄 findings（另 tasks 輪 7 條見 §5.6 記錄 4） |
| 豬八戒 / null | 16 | 7 | integrator11·git3·metrics2 | 207s | 21,994 (7) | 153,964（2.8%） | 16/16 | integrator 實測 ≈150s/run（n=3）；廉價穩定 |
| 沙悟淨 / null | 13 | 8 | verifier11·T030/T031 | 188s | 23,032 (8) | 184,260（3.4%） | 13/13 | verifier 實測 112–378s；交付任務 T030/T031 verified |
| 白龍馬 / null | 11 | 0 | metrics11 | n/m | n/m | n/m | 11/11 | 自指缺口：自身 run 全數未回填（§5.6 記錄 6／A6） |
| bajie / null | 2 | 2 | precheck1·metrics1 | 401s | 12,404 (2) | 24,809 | 2/2 | **樣本 <3——只列數據、不下結論** |
| redboy / null | 1 | 1 | boxer-check-specify1 | 614s | 58,130 (1) | 58,130 | 1/1 | **樣本 <3——只列數據、不下結論**；r003 發現 13 findings |

- **model 欄位 86/86 全 null**——配置維度實際只有 agent；與 T24 F6（server `model:str` 驗證拒 100% live 實踐）互為鏡像（§5.4、PF-4）。
- **標識漂移**：bajie（r001/r004）vs 豬八戒（16）、redboy（r003）vs 紅孩兒（5）——疑似同體但台賬無正規化、**不合併**（無同一性證據；見 §5.6 記錄 5／A7）。
- **路由調整建議（供 speckit-hyperdrive 規則 17 落點）**：無誤路由證據——實質產出全由 general 承載，專業配置（integrator/verifier/metrics/boxer）均短時、低成本、高首轮率；唯一觀察＝T030/T031 尾段配置切換（n/m，成本不可評——只列數據、不下結論）。

---

## ③ Open Questions 分析

### 3.1 category 聚類（n=17，全數 resolved·hyperdrive-auto）

| category | 條數 | 份額 | OQ | prompt_fix |
|---|---|---|---|---|
| tech-choice | 6 | 35.3% | 003/005/009/013/015/017 | 0 |
| scope-boundary | 5 | 29.4% | 004/006/007/010/016 | 0（007→A11(d) 跟進＝PF-4；016→bounded edits 授權，其執行缺口見 T23） |
| terminology-ambiguity | 3 | 17.6% | 011/012/014 | 011＋012 合併→PF-3；014 就地 resolved（sha-or-anchor，契約已澄清） |
| missing-default | 2 | 11.8% | 001/008 | 001→PF-1；008 無 fix（默認值裁決，無契約漂移） |
| gate-malformed | 1 | 5.9% | 002 | PF-2 |

stage 分佈：precheck×2（OQ-001/002）、specify×8（OQ-003–010）、boxer-check-specify×1（OQ-011）、plan×4（OQ-012–015）、tasks×2（OQ-016/017）。

### 3.2 top 根因模式

1. **契約文本滯後於 live 實踐**（OQ-001/002/011/012——4/17＝23.5%）：技能/契約文本落後於實際執行（stage 枚舉缺機械 run 值、session 命名驗證示例與 API shape 不符、boxer severity 枚舉 step4/step6 自相矛盾）。OQ 成為新值採納橋樑（「期間按新值先行使用」），契約更新依 Principle II  discipline 留交付後兩階段——本 feature 台賬自身即受其害（14/55 行用新值、server enum 若釘 11 值會自我 corrupt，T15/T22 裁決實測背書）。→ PF-1/PF-2/PF-3。
2. **範圍最小化預設**（OQ-004/006/007/010/016——5/17＝29.4%）：推薦項一致指向「不納入／解耦／另走兩階段／bounded 授權」，HYPERDRIVE 自動採納零摩擦、零用戶停等。無需 prompt 修復——模式本身為健康信號（範圍紀律內化）。
3. **契約值承載與邊界措辭釘死**（OQ-003/005/008/009/013/014/015/017——8/17＝41.2%）：常數 vs knob、空結果 shape、fail-closed 邊界、sha-or-anchor 措辭等，均由推薦項一次性裁決、無復發。無需 prompt 修復。

（模式 2/3 為健康項，列此供對照——改進集中在模式 1。）

### 3.3 prompt 改進清單（每條含改寫文本＋目標 skill/命令）

**PF-1**（OQ-001；T15/T22）——目標：`speckit-hyperdrive-ledger`（stage 枚舉定義節）

> 改寫文本（可直接粘貼）：
> 「stage 枚舉（14 值）：`specify | boxer-check-specify | clarify | plan | boxer-check-plan | tasks | boxer-check-tasks | implement | boxer-accept | triage | summary | precheck | metrics | retro`——前 11 值依 A13；`precheck | metrics | retro` 消耗 OQ-001 已採納 resolution（004 feature，T15/T22）。跨階段機械 run（precheck 檢查、metrics 回填、覆盤）必須使用對應新值，不得借用最近階段值。server validation enum 與 corrupt-line 格式檢查同用此 14 值集（11 值回拷會使使用新值的台賬自我 corrupt）。」

- 預期效果：server 驗證枚舉與工作流機械 run 實踐對齊，T15 類「工具上線即拒工作流自身」不再發生。
- 可驗證判据：apply 後契約文本 stage 集==14 值；下一 feature 之 precheck/metrics/retro run 註冊成功（無 WORKFLOW_VALIDATION_ERROR）。
- 約束：Principle II 兩階段 propose→apply，**需用戶同意**（OQ-001 條款自身明文）。

**PF-2**（OQ-002）——目標：`speckit-hyperdrive-ledger`（會話命名機制節·驗證命令示例）

> 改寫文本：
> 「會話 rename 驗證：opencode API `session.get` 回傳包裹於 `{data:{...}}`——須讀 `.data.title`（頂層無 `title` 欄位；直接取 `.title` 恆為 None，導致 `named=false` 誤報，見 004 r001/r002 實例）。台賬 append-only：誤報行保留不改寫，僅修驗證示例。」

- 預期效果：消除 named=false 誤報（台賬 fold 消費者雖無 named 欄位依賴，誤報污染審計可信度）。
- 可驗證判据：apply 後驗證示例解析 `.data.title`；下一 run 之 session_bound 中實際已 renamed 會話 named=true。

**PF-3**（OQ-011＋OQ-012 合併——同一落點，避免雙軌）——目標：`speckit-boxer`（step 4 人類格式頭＋step 6 gate-json 規則）

> 改寫文本：
> 「severity 枚舉統一為 `{CRITICAL, HIGH, MEDIUM, LOW}`：step 4 人類格式頭與 step 6 gate-json 規則使用同一四值集（step 6 要求 every finding 列出，MEDIUM/LOW 亦在內）；gate-json blocking arithmetic 僅計 `confirmed ∧ severity ∈ {CRITICAL,HIGH}`（與 004 D-10/T014 落地一致）。server parser enforcement 枚舉＝此四值集（004 feature OQ-011/N3 裁決）。」

- 預期效果：enforcement 枚舉有契約錨點，消除「step4 三級 vs step6 含 LOW」模糊（r003/r007 實證 de facto 含 LOW；server 上線須硬編碼 enforcement 枚舉，模糊即誤殺風險）。
- 可驗證判据：apply 後 step4/step6 枚舉 byte 一致四值；004 已交付之 gate.py enforcement 與契約一致（回歸測試綠）。

**PF-4**（OQ-007＋T24 F6——A11(d) 合併跟進）——目標：`speckit-hyperdrive` ＋ `speckit-hyperdrive-ledger`（run_dispatched payload 契約）

> 改寫文本：
> 「run_dispatched payload `model` 欄位形態釘死為 `str | null`——機械 dispatch 實踐全數 null（004 實測 77/77）；server 驗證須接受 null（或先裁決必填值並同步契約，再行 dispatch）。技能文本引用 workflow 工具處指向 `workflow_record_event / workflow_parse_gate / workflow_query_metrics` 三工具（004 已交付，f66e737；A11(d) 兩階段跟進）。」

- 預期效果：工具上線後首次機械 dispatch 不撞 `model:str` 拒絕（T24 F6：100% live 實踐被拒）；workflow 工具進入 orchestrator SOP。
- 可驗證判据：apply 後示例含 model:null 合法形態；下一 feature 首次機械 dispatch 成功（無 WORKFLOW_VALIDATION_ERROR）。
- 約束：Principle II 兩階段，**需用戶同意**；F6 裁決（接受 null 与否）與本條同一落點（T24 處置明文）。

---

## ④ Plan 設計準確度

### 4.1 四源歸因（spec | plan | tasks | code）

**指紋級（T 台賬，n=24）**：

| 源 | 條數 | 份額 | 指紋 | 證據 |
|---|---|---|---|---|
| spec | 14 | 58.3% | T1–T13（specify-r1）＋T14（plan-r1，SC-005 字面） | triage r005（13 條 category=spec-gap，實讀核對屬實）；r012（T14 spec-gap） |
| plan | 8 | 33.3% | T15–T22 | triage r012 category=plan-drift（逐條實讀核對屬實） |
| tasks/執行 | 1 | 4.2% | T23（OQ-016 bounded edits 無任務承載） | T029 驗證 finding（r079；三重證據：內容缺失＋git log＋工作區乾淨） |
| code | 1 | 4.2% | T24（boxer-accept F1–F9） | r086 ACCEPT 記錄（gate-json PASS） |

**Finding 級（n=32）**：spec 14（43.8%）／plan 8（25.0%）／tasks 1（3.1%）／code 9（28.1%）。

**未入 T 台賬者**（歸因見 §5.6 記錄 4）：boxer-check-plan r2（r014）3 條 non-blocking（R2-F1–F3，plan 源；absorb 入 tasks.md §Absorb → OQ-016 授權 → T23 執行缺口 → r080 閉環）；boxer-check-tasks r018 F1–F7（absorb 入 tasks.md 任務文本——F2 stub-dispatch 預裁決／F3 RED-first waiver／F7 capacity exemption 均有任務級引用）。

### 4.2 plan 準確度與偏離率

- **架構層 0 推翻**：boxer 攻擊清單全部存活——D-04 flock 語義、D-06 race-free、P1–P12 無假裝定案、八錯誤碼無碰撞、ledger v3 逐字段對齊、N1 閉合屬實、N3 自洽（triage r012 取證基點「攻擊過但未推翻」節）。plan 的 16 項設計裁決（D-01–D-16）沒有一項被實證推翻。
- **文本層單輪閉環**：plan-r1 之 9 條 findings 全部為契約文字層缺口/自相矛盾/shape 分歧（無重写級），一輪 rework（r013，982s/138,821 burn）全數修畢，r014 復核 PASS（附 R2-F1–F3 non-blocking absorb）。
- **spec→plan 偏離率：2/9＝22.2%**——T14（SC-005「without modification」字面 vs FR-022/A14 additive 註冊，plan 零裁決 → gate-cheating 誘因）＋T15（OQ-001 已採納決定未被 plan 消耗 → 11 值枚舉 vs live 14 值實踐）。其餘 7 條（T16–T22）為 plan 內部自洽問題（契約單行補釘），與 spec 無涉。
- **對照**：spec 源 14 條（58.3%）為最大發現源，但 triage r005 明文「全部為 spec 文本層缺口/含糊/自相矛盾，返工＝文字修補，非重写級」——spec/plan 兩階段之缺陷均為文字層，無結構層返工。

### 4.3 tasks 溯源缺口數

- **實質缺口 1（T23）**：OQ-016 授權之 bounded frozen-file edits 三處（ledger-contract §6 clarification 行／data-model §7/§8 carrier 行／plan.md 樹狀圖註釋）無任務承載——任何 batch（r037–r073）均未執行；由 T029 驗證任務首次捕獲（r079），r080 單 run 修復（265332b，+6/−1 三檔），復驗 PASS（a833563）。**行為影響 none**（no-rollback 規則與 exact-key-set pins 已 normatively 承載於 code/tests，F1/F3 legs PASS）——缺口屬 frozen-artifact 文檔對齊（correction-of-record 側）。
- **記錄性缺口 1**：tasks.md T026 義務 (b) 之「(none」typo——依 contracts §5 權威採用「no」（r050 commit body 留痕）；tasks.md 原文未改（定案產物紀律、OQ-016 邊界外）。
- **tasks 層裁決性讓步（對 plan 紀律，2 處，均有案）**：T021/T022 RED-first waiver（boxer-check-tasks F3 裁決：deps 落地前之失敗僅為 absence 證據，intended-red 已由 T017/T007/T008 承載）；T007/T009 單 run capacity exemption（F7 裁決：US1 integration matrix 與單一序列化邊界不拆分）。
- **結論**：tasks 溯源缺口 1 實質＋1 記錄性，均由驗證任務（T029）或裁決留痕兜底，未造成交付缺口。

---

## ⑤ 質量與遺留

### 5.1 strike 史

- **T1–T24 全部 strike=1**（台賬首立於本 feature，無跨輪復報）；**三振出局 0**、**known-issues 升級 0**、**Dismissed 0**——specify 13 條＋plan 9 條 findings 經逐條實讀核對全部屬實（triage r005/r012 取證基點）。
- **LOW 項處置紀律**（同一裁決邏輯第 4 次適用）：F6–F13（specify）與 F4–F9（plan）雖 LOW，全數 fix-in-rework 而非記錄不阻塞——理由：(1) rework 輪必然發生、修補成本≈一行文字/條；(2) 003 MO1 教訓（記錄未修→下輪 gate 復報→strike 升級）；(3) 不修則下輪大概率復報、strike 積累徒增。實證：specify r2/plan r2 復核均未見舊 finding 復報。
- **家族旗標**：unsatisfiable-acceptance 家族（003-H1／004-T1 SC-002／004-T14 SC-005）跨兩 feature 三例，tripwire 上膛（第 4 例／additive-only 失敗／已修缺陷再報 → halt）；本 feature tasks/implement/accept 階段無家族復發（T24 findings 不屬該家族）。

### 5.2 返工史（全數單輪收口）

| 返工 | 觸發 | run 與成本 | 閉環 |
|---|---|---|---|
| specify r1→r2 | gate-fail：13 findings（T1 HIGH blocking＋4 必修＋8 absorb minor） | r006（808s/56,414）＋復核 r007（1,343s/138,225） | r007 PASS（specify CLOSED e8a39c0） |
| plan r1→r2 | gate-fail：9 findings（T14 HIGH blocking＋8 absorb） | r013（982s/138,821）＋復核 r014（1,032s/154,565） | r014 PASS＋R2-F1–F3 absorb（plan CLOSED e18cb77） |
| tasks r1→r2 | gate PASS＋F1–F7 absorb（OQ-016/017 裁決跟隨） | r019（593s/74,832） | mechanical-verification（tasks CLOSED 8c8d3d3） |
| T23 執行缺口 | T029 驗證 finding（OQ-016 edits 0/3） | r080（1,162s/82,426） | 復驗 PASS（a833563）→T030 解阻 |

返工總成本 ≈**5,920s（1.6h）/ 645,283 burn（總 burn 11.9%）**。無 round 3、無重派、無用戶停等（HYPERDRIVE ON 全自動；C1 偏離由 run 內糾偏吸收，無額外 run 成本）。

### 5.3 驗收結論（boxer-accept，r086）

- **verdict：ACCEPT**——gate-json PASS、blocking 0、無 confirmed CRITICAL/HIGH。
- AP-2/3/4/5＋hermeticity 獨立復核 **CONFIRMED SAFE**；FR/SC 閉環無 gap；容器 gate 獨立重跑 **GREEN**（1,223＋7 設計内 skip＝1,230）。
- 交付判定：**f66e737**（T031 `make test` container GREEN＋quickstart 122/122）；台賬終態 503aa83（ACCEPT＋T24 記錄＋ledger sync）。

### 5.4 boxer findings F1–F9（T24；處置：全部 recorded non-blocking）

| F | severity | 摘要 | remediation | 路由 |
|---|---|---|---|---|
| F1 | MEDIUM | ledger.py `_classify_line` 用 `.match()` vs fold.py `.fullmatch()`——尾随換行 event_id 登録侧 silent well-formed、fold 侧 corrupt、後續 id 重分配撞号無警告（触発面＝手工篡改，工具自身永不產生） | fullmatch 或 `\Z` 錨定（単行修復候選） | 修復候選（Hold for user direction） |
| F2 | MEDIUM | recovery_scan unknown-run 豁免（ledger.py L656-661）與 ledger-contract §6 run-existence 行張力、無裁決記録、測試両面皆未钉 | 裁決＋補钉 | 裁決項（可併入 post-feature skill follow-up） |
| F3 | MEDIUM | caller-controlled list 字段（findings/blocked_by/artifacts 元素）無界——単次多 MB 行入 ledger；spec L89 disk-exhaustion 理由句張力（三方文檔一致排除、e9999 総数約束） | 裁決（META 辺界延伸与否）或明文豁免記録 | 裁決項 |
| F4 | MEDIUM | gate.py `_discover_blocks` off-by-one（L169-174）——相隣 block 誤分類 NON_TERMINAL_BLOCK（路由安全不破、全 fail-closed；破的是 reason-code 精確） | 単行修復（`continue`） | 修復候選 |
| F5 | MEDIUM | duplicate-hit 路徑之 corrupt warning 無測試钉（mutant 存活、行為現狀正確） | 補一条測試 | 修復候選 |
| F6 | MEDIUM | `model:str` 験証拒 100% live orchestrator 実践（77/77 run_dispatched model:null）——工具上線後首次機械 dispatch 即撞拒；skill 鏡像 model 類型未钉（A11(d) defer 在案） | 裁決（接受 null 与否）或 skill follow-up 钉 payload 形態 | 裁決項——**與 A11(d) skill follow-up 同処**（PF-4） |
| F7 | LOW | 路徑解析 raw exception（null-byte/symlink-loop/ENAMETOOLONG）落 _wrap blanket（無洩漏、FR-021 合規、但 untyped） | （可選）OS 異常映射 typed 碼 | 記録在案 |
| F8 | LOW | 空字串 feature 解析到 root 本身（containment 内、語义 odd） | 拒絶空/`.` feature（建議） | 記録在案 |
| F9 | 設計記録 | fold 僅 envelope 級験証（data-model §6 corrupt 模型即 envelope 級、登録侧験証補位）——非缺陷 | — | 記録在案 |

**處置**（triage-log T24 節原文要旨）：全部 recorded non-blocking——boxer 判定無一構成 rework 理由；**修復路由属 scope 問題：交付判定已対 f66e737 作出，post-delivery code change 需用戶指示 → Hold for user direction**。用戶指示即可开修復 batch（F1/F4/F5 単行級＋補钉、F2/F3/F6 裁決項）；修復後需容器 gate 重跑維持交付完整性。

### 5.5 known-issues 與 carry-over 遺留

- **known-issues：無**（無三振、無升級、無未閉環 gate finding）。
- **carry-over 遺留**（如实呈報、非阻塞、待用戶裁決、不未授権扩 scope）：
  1. README「Project layout」樹未列 `src/mcp_skills/workflow/` 套件——T026 義務範圍外（tool table＋env table＋governance subsection）；r050 如实回報；**503aa83 實測仍未列**（本覆盤核験）。
  2. tasks.md T026 義務 (b)「(none」typo——依 contracts §5 權威採用「no」（r050 commit body 留痕）；tasks.md 定案產物未改（OQ-016 邊界外）。

### 5.6 記錄（觀察——無 Action Items 或僅交叉引用，數拠不足者不虚構）

1. **r084 commit_landed sha="pending"**（e0411，anchor「T030 checkbox flip + ledger sync chore commit」）——OQ-014 sha-or-anchor 契約形式合法，但 fold 消費者會讀到 placeholder 而非實際 sha（ba47cb6）；bootstrap 固有（ledger sync commit 自身無法預知自己的 sha）。
2. **commit_landed 覆蓋**：15 事件 vs 實際落地 commits——尾段 4 個 commit 無獨立事件：265332b（r080）、a833563（T029 closing）、f66e737（T031 DELIVERED）、503aa83（終態 sync，自指固有）；ba47cb6 由 r084 pending 事件語义覆蓋。→ 交叉引用 A6。
3. **gate-check 與前段 run 時間戳並行**（r003 dispatch 於 r002 running 窗口内；r010 failed 與 r012 dispatch 同時刻）——orchestrator 於 gate 裁決記録後方關閉前段 run；fold 重放必須取事件時間而非 dispatch 順序（本覆盤已依此執行）。
4. **F 編號逐輪序列**（specify F1–F13／plan F1–F9／plan-r2 R2-F1–F3／tasks F1–F7／accept F1–F9），交叉引用須 stage 限定；T 台賬為唯一消歧器——但 boxer-check-tasks F1–F7 無 T 編號（計數依 hyperdrive-state 記錄；tasks.md 引用 F2/F3/F7；**完整清單未保存於 feature-dir 物料**，本報告不虛構其明細）。→ 交叉引用 A9。
5. **agent 標識漂移**：bajie（r001/r004）vs 豬八戒（16 runs）；redboy（r003）vs 紅孩兒（5 runs）——疑似同體、台賬無正規化，**不合併**（無同一性證據）；model 欄位 86/86 全 null。→ 交叉引用 A7。
6. **metrics 自指缺口**：白龍馬 11/11 自身 run 全數未回填——「誰回填回填器」；台賬未記錄未回填原因（源限制 vs 查詢失敗不可辨——技能 §常見陷阱兩者性質不同，本批無法區分，如實標覆蓋率上限）。→ 交叉引用 A6。
7. **unsatisfiable-acceptance 家族**：跨兩 feature 三例（003-H1 closed／004-T1 closed／004-T14 closed），tripwire 上膛未命中（本 feature 無第 4 例）——系統性信號已由 triage r012「家族模式觀察」呈報；本覆盤確認任務/實装/驗收階段無復發。→ ontology lesson 候選（§7 L1）。
8. **docs/design.md**（repo 根、797 行）為 feature 相關產物：T027 已落地 §8 env 表 `MCP_SKILLS_WORKFLOW_ROOT` 行（L563 實測存在）；該檔不在 feature-dir 內，物料清單如實標註（prompt 所提 docs/design.md 即以 repo 根實態為準）。
9. **Token budget 為參考值**（用戶裁決 2026-12-30 降級、不強制；原提議 run 40k/stage 150k/feature 600k 留檔）——本報告所有 token 數據為如实回填與呈報口徑，非預算審計口徑。

---

## ⑥ Action Items（每條：建議 | owner | 預期効果 | 可験証判据；全部綁定数拠）

| # | 建議 | owner | 預期効果 | 可験証判据 | 数拠来源 |
|---|---|---|---|---|---|
| A1 | ledger skill stage 枚舉 11→14，兩階段 propose（PF-1 文本） | speckit-hyperdrive-ledger（propose_skill_change→用戶同意→apply） | server 驗證枚舉與機械 run 實踐對齊，T15 類漂移不復發 | apply 後契約 stage 集==14 值；下一 feature precheck/metrics/retro 註冊成功 | OQ-001、T15/T22、live ledger 14/55 行（triage r012） |
| A2 | ledger skill 會話命名驗證示例修正（PF-2 文本） | speckit-hyperdrive-ledger | 消除 named=false 誤報 | apply 後示例解析 `.data.title`；下一 run named 欄位與實際一致 | OQ-002、e0002/e0006 誤報行 |
| A3 | boxer severity 枚舉統一四值（PF-3 文本） | speckit-boxer（step 4＋step 6） | enforcement 枚舉有契約錨點、消誤殺風險 | apply 後兩步枚舉 byte 一致；004 gate.py enforcement 與契約一致（回歸綠） | OQ-011/012、r003/r007 de facto LOW |
| A4 | A11(d) 合併跟進：skill 文本指向三新工具＋model 欄位形態釘死（PF-4 文本；T24 F6 裁決併入） | speckit-hyperdrive＋speckit-hyperdrive-ledger | 首次機械 dispatch 不撞 model 拒絶；workflow 工具入 SOP | apply 後示例含 model:null 合法形態；下一 feature 首次機械 dispatch 成功 | OQ-007、T24 F6（77/77 model:null） |
| A5 | T24 修復 batch 路由：F1/F4/F5 単行修復＋補钉、F2/F3/F6 裁決、F7/F8/F9 記録 | **用戶指示**（post-delivery code change Hold for user direction） | 消除已知単行缺陷與契約張力 | 修復 commit＋容器 gate 重跑 GREEN（1,223＋7 skip 口徑）＋F5 新測試綠＋F2/F3/F6 裁決記録入 triage-log | T24（r086）、triage-log T24 節 |
| A6 | 回填覆蓋率與 commit_landed 完整性治理：終態 run 必須回填或記録未回填原因（區分源限制/查詢失敗/不適用）；metrics agent 自身 run 明確豁免或由後続 run 回填；尾段 landing commits 補事件或明文 bootstrap 豁免 | speckit-hyperdrive-ledger（＋opencode-session-metrics 查詢側） | 覆盤效率分析覆蓋 68.6%→近 100%；commit 追蹤不缺尾段 | 下一 feature fold：終態 run 全数有 metrics_backfilled 或記録原因；commit_landed 覆蓋全部 landing commits（或豁免記録在案） | 本覆盤 fold：59/86 回填；15 事件 vs 尾段 4 commits 缺事件；白龍馬 11/11 自指缺口 |
| A7 | dispatch 元數據正規化：agent 標識唯一化（消除 bajie/豬八戒、redboy/紅孩兒分列）＋model 欄位記録（與 A4 聯動） | speckit-hyperdrive-ledger／speckit-hyperdrive | 配置聚合不再被標識漂移分裂；model 維度可用 | 下一 feature fold 配置表每 agent 一行（無分列）；model 非 null 率可測並呈報 | 本覆盤 fold（bajie 2 vs 豬八戒 16；model 86/86 null） |
| A8 | dispatch 摘要原文核對紀律：prompt 内技術示例（import 路徑/錯誤碼）必須与 tasks.md/契約原文核對後寫入 | speckit-hyperdrive（dispatch prompt 生成步骤） | 消除 C 類 orchestrator 誤導 | dispatch 模板含核對步骤；下一 feature Corrections 節 C 類偏差＝0 | C1（r038，triage-log Corrections 節） |
| A9 | boxer-check-* findings 裁決記録完整性：每輪 boxer-check 在 triage-log 留輪次（T 編號＋裁決行，即使 absorb 直入 tasks.md） | speckit-triage／speckit-hyperdrive | findings 不落出指紋追蹤（strike/known-issues 機制覆蓋全部 gate） | 下一 feature triage-log 對毎個 boxer-check-* 輪次均有.round 記録 | boxer-check-tasks r018 F1–F7 無 T 編號（hyperdrive-state；tasks.md 引用 F2/F3/F7） |

---

## ⑦ Ontology 推送記録

- **狀態：SKIP**——HYPERDRIVE ON 停等規則：ontology-mcp `experience_record` 為 remote write 操作，**Hold for user direction**。本 run 為只讀覆盤，未執行任何遠端寫入（含 ontology_search 唯讀查詢亦未執行——推送整体留待用戶指示）。
- **可 post-hoc 執行提示**（用戶指示後，依技能 §步驟 4＋§常見陷阱）：
  - 候選 records（**一條一個 batchId**——同 id 重提交不同內容會 batch_id_conflict，且被拒id 永久佔用）：
    - `hyperdrive-004-retro-20261231-l1`（kind=lesson）：unsatisfiable-acceptance 家族跨兩 feature 三例（003-H1／004-T1 SC-002／004-T14 SC-005）——spec 撰寫管線反覆產生「忠實實現不可 satisfiable」之驗收字面；tripwire 第 4 例即 halt。
    - `hyperdrive-004-retro-20261231-l2`（kind=lesson）：dispatch 摘要技術示例必須與 tasks.md/契約原文核對後寫入（C1/r038；subagent「以任務原文為準」之偏離如实揭露即合規）。
    - `hyperdrive-004-retro-20261231-l3`（kind=lesson）：metrics 回填自指缺口（回填器自身 run 無人回填，11/11）＋覆蓋率上限治理（區分源限制 vs 查詢失敗）。
    - `hyperdrive-004-retro-20261231-l4`（kind=lesson）：boxer-check 階段 findings 必須留裁決記録（T 編號），否則落出指紋/strike 追蹤（boxer-check-tasks F1–F7 案例）。
    - `hyperdrive-004-retro-20261231-t1`（kind=task_trace）：004 效率基準——86 runs／21.1h duration／5.42M uncached burn／31/31 任務首轮落地／3 返工全単輪收口（返工成本 burn 11.9%）／一次通過率 97.7%。
  - 語義約束：sourceRefs 僅限 feature-dir 相對路徑（events.jsonl、triage-log.md、open-questions.jsonl、hyperdrive-state.md）；提交前先 `ontology_search(kinds=["vocabulary_concept"])` 確認術語（裸標籤可能因 prefLabel 空而被 label-resolution gate 整批拒）；不自造標籤。
  - 提交後 `experience_status` 校驗：全綠→review_promote 過審；任何 flagged/rejected→留隊人工處理。
- **record_skill_run**：已執行——`tools.skills.record_skill_run`（scope=global，skill_id=speckit-summary，outcome=success，notes 含偏離觀察：本 run 無技能步驟偏離；ontology 推送依 HYPERDRIVE ON 停等規則 SKIP、已於本節如實記録）。結果詳見本 session 之執行輸出；若 MCP 不可達則由 orchestrator 代記（本環境實測可達）。

---

## 審計附錄 A — 全 run 清單（86 runs，時間序；數據全部來自 events fold，n/m＝該 run 無 metrics_backfilled）

| run |  dispatched (UTC) | stage | skill | rd | agent | task | 終態 | duration_s | burn | cache_read | commit |
|---|---|---|---|---|---|---|---|---|---|---|---|
| r001 | 12-30 17:23 | precheck | speckit-precheck | 1 | bajie | — | verified | 106 | 11,604 | 30,232 | — |
| r002 | 12-30 17:30 | specify | /speckit.specify | 1 | general | — | failed | 1707 | 97,983 | 905,087 | — |
| r003 | 12-30 18:03 | boxer-check-specify | speckit-boxer | 1 | redboy | — | verified | 614 | 58,130 | 148,504 | — |
| r004 | 12-30 18:03 | metrics | opencode-session-metrics | 1 | bajie | — | verified | 697 | 13,205 | 46,808 | — |
| r005 | 12-30 18:24 | triage | speckit-triage | 1 | general | — | verified | 2064 | 109,044 | 494,917 | — |
| r006 | 12-30 19:02 | specify | /speckit.specify (rework) | 2 | general | — | verified | 808 | 56,414 | 666,976 | — |
| r007 | 12-30 19:17 | boxer-check-specify | speckit-boxer | 2 | 紅孩兒 | — | verified | 1343 | 138,225 | 280,519 | — |
| r008 | 12-30 19:41 | metrics | opencode-session-metrics | 1 | 豬八戒 | — | verified | 485 | 18,356 | 70,796 | — |
| r009 | 12-30 19:53 | specify | speckit-git | 1 | 豬八戒 | — | verified | 154 | 13,564 | 78,649 | e8a39c0 |
| r010 | 12-30 23:40 | plan | /speckit.plan | 1 | general | — | failed | 1354 | 175,848 | 2,646,399 | — |
| r011 | 12-31 00:04 | boxer-check-plan | speckit-boxer | 1 | 紅孩兒 | — | verified | 972 | 144,826 | 1,258,383 | — |
| r012 | 12-31 00:21 | triage | speckit-triage | 1 | general | — | verified | 1015 | 119,872 | 888,102 | — |
| r013 | 12-31 00:39 | plan | /speckit.plan (rework) | 2 | general | — | verified | 982 | 138,821 | 4,152,024 | — |
| r014 | 12-31 00:56 | boxer-check-plan | speckit-boxer | 2 | 紅孩兒 | — | verified | 1032 | 154,565 | 1,114,631 | — |
| r015 | 12-31 01:13 | metrics | opencode-session-metrics | 1 | 豬八戒 | — | verified | n/m | n/m | n/m | — |
| r016 | 12-31 01:16 | plan | speckit-git | 1 | 豬八戒 | — | verified | 243 | 52,227 | 240,703 | e18cb77 |
| r017 | 12-31 01:22 | tasks | /speckit.tasks | 1 | general | — | verified | 737 | 127,787 | 655,455 | — |
| r018 | 12-31 01:36 | boxer-check-tasks | speckit-boxer | 1 | 紅孩兒 | — | verified | 711 | 130,145 | 646,488 | — |
| r019 | 12-31 01:49 | tasks | /speckit.tasks (rework) | 2 | general | — | verified | 593 | 74,832 | 679,519 | — |
| r020 | 12-31 02:00 | tasks | speckit-git | 1 | 豬八戒 | — | verified | 102 | 15,419 | 83,783 | 8c8d3d3 |
| r021 | 12-31 02:04 | implement | /speckit.implement | 1 | general | T001 | verified | 843 | 51,267 | 1,488,907 | — |
| r022 | 12-31 02:04 | implement | /speckit.implement | 1 | general | T002 | verified | 826 | 76,201 | 858,784 | — |
| r023 | 12-31 02:19 | implement | speckit-parallel-exec (integrator) | 1 | 豬八戒 | — | verified | n/m | n/m | n/m | 7a98504 |
| r024 | 12-31 02:19 | metrics | opencode-session-metrics | 1 | 白龍馬 | — | verified | n/m | n/m | n/m | — |
| r025 | 12-31 02:23 | implement | speckit-parallel-exec (batch verifier) | 1 | 沙悟淨 | — | verified | 249 | 15,104 | 135,855 | — |
| r026 | 12-31 02:31 | implement | /speckit.implement | 1 | general | T003 | verified | 1684 | 118,010 | 1,811,518 | — |
| r027 | 12-31 02:31 | implement | /speckit.implement | 1 | general | T004 | verified | 1830 | 93,212 | 1,817,774 | — |
| r028 | 12-31 03:03 | implement | speckit-parallel-exec (integrator) | 1 | 豬八戒 | — | verified | n/m | n/m | n/m | 56e9ccf |
| r029 | 12-31 03:03 | metrics | opencode-session-metrics | 1 | 白龍馬 | — | verified | n/m | n/m | n/m | — |
| r030 | 12-31 03:07 | implement | speckit-parallel-exec (batch verifier, RED variant) | 1 | 沙悟淨 | — | verified | 117 | 13,539 | 75,520 | — |
| r031 | 12-31 03:12 | implement | /speckit.implement | 1 | general | T005 | verified | 1725 | 108,051 | 1,444,860 | — |
| r032 | 12-31 03:12 | implement | /speckit.implement | 1 | general | T006 | verified | 1703 | 45,751 | 482,026 | — |
| r033 | 12-31 03:12 | implement | /speckit.implement | 1 | general | T013 | verified | 1762 | 99,845 | 615,721 | — |
| r034 | 12-31 03:43 | implement | speckit-parallel-exec (integrator) | 1 | 豬八戒 | — | verified | 164 | 20,328 | 206,165 | ac62904 |
| r035 | 12-31 03:43 | metrics | opencode-session-metrics | 1 | 白龍馬 | — | verified | n/m | n/m | n/m | — |
| r036 | 12-31 03:46 | implement | speckit-parallel-exec (batch verifier, hybrid variant) | 1 | 沙悟淨 | — | verified | 112 | 13,829 | 106,855 | — |
| r037 | 12-31 03:49 | implement | /speckit.implement | 1 | general | T007 | verified | 5293 | 231,844 | 3,093,002 | — |
| r038 | 12-31 03:49 | implement | /speckit.implement | 1 | general | T008 | verified | 5973 | 225,337 | 4,991,630 | — |
| r039 | 12-31 03:49 | implement | /speckit.implement | 1 | general | T017 | verified | 5725 | 408,133 | 3,797,171 | — |
| r040 | 12-31 05:31 | implement | speckit-parallel-exec (integrator) | 1 | 豬八戒 | — | verified | n/m | n/m | n/m | 853580a |
| r041 | 12-31 05:31 | metrics | opencode-session-metrics | 1 | 白龍馬 | — | verified | n/m | n/m | n/m | — |
| r042 | 12-31 05:35 | implement | speckit-parallel-exec (batch verifier, RED variant) | 1 | 沙悟淨 | — | verified | 128 | 14,887 | 80,175 | — |
| r043 | 12-31 05:39 | implement | /speckit.implement | 1 | general | T009 | verified | 3041 | 242,507 | 4,570,815 | — |
| r044 | 12-31 05:39 | implement | /speckit.implement | 1 | general | T014 | verified | 1396 | 125,271 | 654,680 | — |
| r045 | 12-31 05:39 | implement | /speckit.implement | 1 | general | T018 | verified | 1835 | 106,808 | 1,283,295 | — |
| r046 | 12-31 06:31 | implement | speckit-parallel-exec (integrator) | 1 | 豬八戒 | — | verified | n/m | n/m | n/m | df0089c |
| r047 | 12-31 06:31 | metrics | opencode-session-metrics | 1 | 白龍馬 | — | verified | n/m | n/m | n/m | — |
| r048 | 12-31 06:34 | implement | speckit-parallel-exec (batch verifier) | 1 | 沙悟淨 | — | verified | 140 | 16,781 | 112,366 | — |
| r049 | 12-31 06:39 | implement | /speckit.implement | 1 | general | T010 | verified | 1610 | 164,105 | 2,316,020 | — |
| r050 | 12-31 06:39 | implement | /speckit.implement | 1 | general | T026 | verified | 1437 | 81,586 | 670,143 | — |
| r051 | 12-31 06:39 | implement | /speckit.implement | 1 | general | T027 | verified | 1391 | 71,599 | 389,447 | — |
| r052 | 12-31 07:07 | implement | speckit-parallel-exec (integrator) | 1 | 豬八戒 | — | verified | n/m | n/m | n/m | 0b16a12 |
| r053 | 12-31 07:07 | metrics | opencode-session-metrics | 1 | 白龍馬 | — | verified | n/m | n/m | n/m | — |
| r054 | 12-31 07:10 | implement | speckit-parallel-exec (batch verifier) | 1 | 沙悟淨 | — | verified | 141 | 19,953 | 121,107 | — |
| r055 | 12-31 07:14 | implement | /speckit.implement | 1 | general | T011 | verified | 415 | 74,589 | 1,388,071 | — |
| r056 | 12-31 07:22 | implement | /speckit.implement | 1 | general | T012 | verified | 580 | 69,235 | 1,167,495 | — |
| r057 | 12-31 07:33 | implement | speckit-parallel-exec (integrator) | 1 | 豬八戒 | — | verified | 141 | 17,366 | 161,664 | 9c65341 |
| r058 | 12-31 07:33 | metrics | opencode-session-metrics | 1 | 白龍馬 | — | verified | n/m | n/m | n/m | — |
| r059 | 12-31 07:36 | implement | speckit-parallel-exec (batch verifier) | 1 | 沙悟淨 | — | verified | 241 | 31,469 | 563,543 | — |
| r060 | 12-31 07:42 | implement | /speckit.implement | 1 | general | T015 | verified | 762 | 88,180 | 2,028,446 | — |
| r061 | 12-31 07:55 | implement | /speckit.implement | 1 | general | T016 | verified | 302 | 38,855 | 445,855 | — |
| r062 | 12-31 08:02 | implement | speckit-parallel-exec (integrator) | 1 | 豬八戒 | — | verified | 162 | 16,704 | 148,744 | d2785dd |
| r063 | 12-31 08:02 | metrics | opencode-session-metrics | 1 | 白龍馬 | — | verified | n/m | n/m | n/m | — |
| r064 | 12-31 08:04 | implement | speckit-parallel-exec (batch verifier) | 1 | 沙悟淨 | — | verified | 378 | 58,698 | 1,261,634 | — |
| r065 | 12-31 08:12 | implement | /speckit.implement | 1 | general | T019 | verified | 1238 | 145,435 | 4,630,492 | — |
| r066 | 12-31 08:33 | implement | /speckit.implement | 1 | general | T020 | verified | 278 | 50,575 | 633,998 | — |
| r067 | 12-31 08:39 | implement | speckit-parallel-exec (integrator) | 1 | 豬八戒 | — | verified | n/m | n/m | n/m | 6b4f34f |
| r068 | 12-31 08:39 | metrics | opencode-session-metrics | 1 | 白龍馬 | — | verified | n/m | n/m | n/m | — |
| r069 | 12-31 08:42 | implement | speckit-parallel-exec (batch verifier) | 1 | 沙悟淨 | — | verified | n/m | n/m | n/m | — |
| r070 | 12-31 08:50 | implement | /speckit.implement | 1 | general | T021 | verified | 2618 | 174,684 | 3,461,786 | — |
| r071 | 12-31 08:50 | implement | /speckit.implement | 1 | general | T022 | verified | 2338 | 127,540 | 1,723,379 | — |
| r072 | 12-31 08:50 | implement | /speckit.implement | 1 | general | T028 | verified | 2304 | 86,378 | 1,178,782 | — |
| r073 | 12-31 09:37 | implement | speckit-parallel-exec (integrator) | 1 | 豬八戒 | — | verified | n/m | n/m | n/m | 7550068 |
| r074 | 12-31 09:37 | metrics | opencode-session-metrics | 1 | 白龍馬 | — | verified | n/m | n/m | n/m | — |
| r075 | 12-31 09:39 | implement | speckit-parallel-exec (batch verifier) | 1 | 沙悟淨 | — | verified | n/m | n/m | n/m | — |
| r076 | 12-31 09:43 | implement | /speckit.implement | 1 | general | T023 | verified | 2971 | 126,654 | 2,677,354 | — |
| r077 | 12-31 09:43 | implement | /speckit.implement | 1 | general | T024 | verified | 2555 | 122,320 | 2,761,108 | — |
| r078 | 12-31 09:43 | implement | /speckit.implement | 1 | general | T025 | verified | 2681 | 92,099 | 1,685,328 | — |
| r079 | 12-31 09:43 | implement | /speckit.implement | 1 | general | T029 | verified | n/m | n/m | n/m | — |
| r080 | 12-31 10:12 | implement | /speckit.implement | 1 | general | — | verified | 1162 | 82,426 | 499,133 | — |
| r081 | 12-31 10:37 | implement | speckit-parallel-exec (integrator) | 1 | 豬八戒 | — | verified | n/m | n/m | n/m | 3e7d763 |
| r082 | 12-31 10:37 | metrics | opencode-session-metrics | 1 | 白龍馬 | — | verified | n/m | n/m | n/m | — |
| r083 | 12-31 10:40 | implement | speckit-parallel-exec (batch verifier) | 1 | 沙悟淨 | — | verified | n/m | n/m | n/m | — |
| r084 | 12-31 10:50 | implement | /speckit.implement | 1 | 沙悟淨 | T030 | verified | n/m | n/m | n/m | pending |
| r085 | 12-31 10:59 | implement | /speckit.implement | 1 | 沙悟淨 | T031 | verified | n/m | n/m | n/m | — |
| r086 | 12-31 11:23 | boxer-accept | speckit-boxer (post-impl acceptance) | 1 | 紅孩兒 | — | verified | n/m | n/m | n/m | — |

---

## 審計附錄 B — Workflow 可視化

### B.1 任務 DAG（depends_on 邊；實測執行態著色：綠＝verified 首轮落地、黃＝T23 返工修復 run；虛線＝階段/wave 級依賴，實線＝tasks.md 明文 Depends）

```mermaid
flowchart TD
    classDef done fill:#d1e7dd,stroke:#146c43,color:#0a3622
    classDef fix fill:#fff3cd,stroke:#997404,color:#664d03

    T001["T001 config 843s"]:::done
    T002["T002 fixture 826s"]:::done
    T003["T003 RED contract 1684s"]:::done
    T004["T004 RED paths 1830s"]:::done
    T005["T005 contract.py 1725s"]:::done
    T006["T006 paths.py 1703s"]:::done
    T013["T013 RED gate corpus 1762s"]:::done
    T007["T007 RED ledger integ 5293s"]:::done
    T008["T008 RED concurrency 5973s"]:::done
    T017["T017 RED fold unit 5725s"]:::done
    T009["T009 ledger.py 3041s"]:::done
    T010["T010 service.py 1610s"]:::done
    T011["T011 server wiring 415s"]:::done
    T012["T012 guard-1 580s"]:::done
    T014["T014 gate.py 1396s"]:::done
    T015["T015 parse_gate 762s"]:::done
    T016["T016 guard-2 302s"]:::done
    T018["T018 fold.py 1835s"]:::done
    T019["T019 query_metrics 1238s"]:::done
    T020["T020 guard-3 278s"]:::done
    T021["T021 metrics integ 2618s"]:::done
    T022["T022 corrupt matrix 2338s"]:::done
    T023["T023 SC-007 lifecycle 2971s"]:::done
    T024["T024 e2e HTTP 2555s"]:::done
    T025["T025 e2e stdio 2681s"]:::done
    T026["T026 README docs 1437s"]:::done
    T027["T027 design.md env 1391s"]:::done
    T028["T028 guard audit 2304s"]:::done
    T029["T029 absorb verify n/m"]:::done
    T030["T030 host iteration n/m"]:::done
    T031["T031 make test DELIVERED n/m"]:::done
    R080["r080 absorb fix 1162s"]:::fix

    T001 -.-> T003
    T002 -.-> T003
    T001 -.-> T004
    T002 -.-> T004
    T005 -.-> T007
    T006 -.-> T007
    T005 -.-> T008
    T006 -.-> T008
    T005 -.-> T017
    T006 -.-> T017

    T003 --> T005
    T004 --> T006
    T005 --> T009
    T006 --> T009
    T007 --> T009
    T008 --> T009
    T007 --> T010
    T008 --> T010
    T009 --> T010
    T010 --> T011
    T011 --> T012
    T005 --> T014
    T013 --> T014
    T011 --> T015
    T014 --> T015
    T015 --> T016
    T005 --> T018
    T017 --> T018
    T011 --> T019
    T018 --> T019
    T019 --> T020
    T019 --> T021
    T009 --> T022
    T010 --> T022
    T018 --> T022
    T019 --> T022
    T015 --> T023
    T020 --> T023
    T020 --> T024
    T020 --> T025
    T012 --> T028
    T016 --> T028
    T020 --> T028
    T009 --> T029
    T017 --> T029
    T021 --> T029
    T022 --> T030
    T023 --> T030
    T024 --> T030
    T025 --> T030
    T028 --> T030
    T029 --> T030
    T030 --> T031

    T029 -->|"T23: OQ-016 edits 0/3 (r079 verification)"| R080
    R080 -->|"re-verify PASS a833563 → T030 unblock"| T030
```

註：T013（Wave C）與 T026/T027（docs，任意時刻）無明文 Depends，如實呈現為無入邊節點；T021/T022 為 POST-IMPL（RED-first waiver，boxer-check-tasks F3 裁決）。全部 31 任務 verified、重派 0——無 failed/cancelled 任務節點（gate-fail 發生於 stage 層，見 B.2）。

### B.2 stage 級執行與返工路徑（triage rework 邊標 category）

```mermaid
flowchart LR
    classDef ok fill:#d1e7dd,stroke:#146c43,color:#0a3622
    classDef bad fill:#f8d7da,stroke:#b02a37,color:#58151c
    classDef rw fill:#fff3cd,stroke:#997404,color:#664d03

    SP1["specify r1 (r002)"]:::bad -->|"gate-fail: 13 findings"| TR1["triage r005"]:::rw
    TR1 -->|"rework:specify r2 (r006)<br/>category=spec-gap x13"| SP2["specify r2"]:::rw
    SP2 -->|"re-check PASS (r007)"| G1(["specify CLOSED e8a39c0"]):::ok

    PL1["plan r1 (r010)"]:::bad -->|"gate-fail: 9 findings"| TR2["triage r012"]:::rw
    TR2 -->|"rework:plan r2 (r013)<br/>spec-gap x1 (T14) + plan-drift x8"| PL2["plan r2"]:::rw
    PL2 -->|"re-check PASS (r014)<br/>+ R2-F1..F3 absorb"| G2(["plan CLOSED e18cb77"]):::ok

    TK1["tasks r1 (r017)"]:::ok --> BC3(["boxer-check-tasks r018<br/>PASS + F1..F7 absorb"]):::ok
    BC3 -->|"OQ-016/OQ-017 → tasks r2 (r019)"| TK2["tasks r2 absorb"]:::rw
    TK2 --> G4(["tasks CLOSED 8c8d3d3"]):::ok

    G1 --> PL1
    G2 --> TK1
    G4 --> IMPL["implement 54 runs<br/>31/31 first-round, 0 re-dispatch"]:::ok
    IMPL -->|"T23 loop: r080 fix 265332b → re-verify"| IMPL
    IMPL --> BA["boxer-accept r086"]:::ok
    BA -->|"ACCEPT: F1..F9 recorded non-blocking<br/>repair routing Hold for user direction"| DEL(["DELIVERED f66e737<br/>container GREEN 1230"]):::ok
```

註：IMPL 自環＝T23 執行缺口修復loop（r080，非任務重派）；紅＝gate-fail run（r002/r010，皆下一輪閉環）；黃＝rework/裁決跟隨 run。metrics 回填 run（14）與 precheck（r001）為橫切機械 run，不入本圖（見附錄 A）。

---

*本檔由 speckit-summary v7 生成（run r087）。只讀分析——唯一新產出即本檔；台賬與階段產物零改寫。*