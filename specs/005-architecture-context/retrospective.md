# Retrospective — 005-architecture-context（feature 交付后覆盤審計）

> run r054 · stage=summary · round 1 · 生成日 2027-01-02 · 分支 master（HEAD 7b5c8d4 之後、候編排器閉環 commit）
> 依 `speckit-summary` v8 執行（resource `skills://skill/global/speckit-summary`）：聚合→歸因→生成→ontology→收尾。
>
> **數據來源**：`events.jsonl` fold 重放（266 events；run_dispatched×54 / session_bound×51 / state_transition×99 / metrics_backfilled×49 / commit_landed×10 / recovery_scan×3）＋ `open-questions.jsonl`（2 條）＋ `triage-log.md`（r009/r016 兩輪 12 指紋）＋ `hyperdrive-state.md` ＋ spec/plan/tasks/data-model/contracts/checklists/quickstart/research 產物。新台賬重放，非 runs.jsonl 直讀。
>
> **順序披露（技能禁止事項條款）**：任務一之 metrics 補賬（e0266/e0267/e0268，r049/r052/r053 三條）為**用戶明示指示之獨立 bookkeeping**，先於本覆盤執行、不屬本技能行為；本報告聚合基準＝該三條 append 後之台賬狀態（266 行）。
>
> **自指披露**：本 run（r054）自身 lifecycle 在聚合內列為 running、無 metrics（運行中無法誠實收尾）——其 metrics_backfilled 候下一邊界。r054 之 events（e0263–e0265）與本檔產出不影響任何數字。
>
> **只讀分析**：未改寫任何台賬或階段產物；唯一新產出＝本檔。台賬 append-only 紀律全程遵守（歷史行零改寫）。
>
> **metrics 覆蓋率**：**48/54 runs（88.9%）**有實數 `metrics_backfilled`（duration/tokens 之源）；1 條降級（r025：session_not_found、null+notes，e0190）；5 條無事件——r005（backfill run 自身缺口）、r030/r031（dispatch 被拒、無 session 生成）、r047（編排器簿記 run、無 session）、r054（自身、運行中）。效率結論以回填樣本＋輪次/取消數為準，各表如實標覆蓋。
>
> **術語**：burn＝input+output+reasoning（uncached，004 先例同式）；cache_read 另列。台賬元數據缺口之誠實披露見 §5.3。

---

## ① Executive Summary

1. **總時長**：run duration 總和 **33,840s ≈ 9.40h**（n=48 回填樣本）；wall-clock r001→r048（ship 態）**20h24m**，含 ~9h 夜間Idle（23:16→08:18 UTC），active wall ≈ 11.4h。implement 佔 duration 總和 59.3%。
2. **總 tokens**：uncached burn **2,729,430**；cache_read **36,286,407**；合計 **39,015,837**。回填覆蓋 48/54（88.9%）——未回填 6 條之消耗未計入（覆蓋率上限，如實披露）。
3. **返工輪次**：**2 次 stage rework**（plan r1 FAIL→r2、tasks r1 FAIL→r2，均單輪收口、無 round 3）＋ **3 次 dispatch 層 infra 重派**（r025/r030/r031，零任務損失）；**任務級內容返工 0/13**。返工直接成本（failed run＋rework run）≈509,141 burn（18.7%）＋triage 路由 104,275。
4. **OQ 數**：**2 條**（OQ-001 tech-choice／OQ-002 acceptance-relaxation）全數閉環（OQ-001 用戶裁決、OQ-002 boxer gate 否決後採納）；樣本 <3，逐條敘述不做聚類斷言。prompt 改寫 2 條（PF-1/PF-2）。
5. **strike 數**：**12 指紋全部首現**（plan-drift×6＋task-defect×6）；三振出局 **0**、指紋跨輪碰撞 **0**、known-issues 升級 **0**。
6. **驗收**：終驗雙 boxer **雙 PASS**（r045/r046，blocking=0；19/19 FR/SC 錨點、機械檢查全綠）→ ship HEAD 容器門綠（r048：1,283 passed/8 skipped/0 failed，exit 0，與基線持平）→ **Principle I 交付裁決生效**。交付物＝ARCHITECTURE.md living map（archmap=4cec54348985、覆蓋集 21）＋hyperdrive 注入/commit 紀律（live v25→v26、N_land=25）＋雙漂移防線（Check A/B＋SC-004/SC-005 審計）。
7. **一次通過率**：**48/54 verified（88.9%）**；2 條 failed 均為 gate 對象 run（下一輪 rework 閉環，非執行失敗）；2 條無轉換（r030/r031 dispatch 被拒）＋1 條 running（r025 dispatch 層死亡、recovery 已裁重派）＋1 條自身（r054）——任務級零損失。
8. **總體結論**：pipeline 健康——三 gate 各经 FAIL→triage→rework→PASS 之完整闭环、單輪收口；strike 紀律有效、零三振；v26 backlog 5 項全數落地（r050/r051/r052）。遺留集中台賬元數據衛士面（§5.3 六項）與 prompt 層兩條改进（§3）。

---

## ② 執行效率

### 2.1 per-stage 聚合（events fold 重放；覆蓋率＝有實數 metrics 之 run 比）

| stage | runs | duration 總和 | duration 均值 (n) | burn 總和 | burn 均值 (n) | cache_read 總和 | round 分佈 | 終態 | 覆蓋率 |
|---|---|---|---|---|---|---|---|---|---|
| precheck | 1 | 59s | 59s (1) | 14,924 | 14,924 (1) | 26,574 | r1×1 | verified×1 | 1/1 |
| specify | 2 | 633s | 317s (2) | 95,272 | 47,636 (2) | 696,590 | r1×2 | verified×2 | 2/2 |
| boxer-check-specify | 1 | 420s | 420s (1) | 53,530 | 53,530 (1) | 270,836 | r1×1 | verified×1 | 1/1 |
| plan | 3 | 2,845s | 948s (3) | 320,932 | 106,977 (3) | 10,021,003 | r1×1(failed), r2×2 | failed×1→rework、verified×2 | 3/3 |
| boxer-check-plan | 2 | 1,501s | 751s (2) | 208,950 | 104,475 (2) | 2,279,587 | r1×1, r2×1 | verified×2 | 2/2 |
| triage | 2 | 572s | 286s (2) | 104,275 | 52,138 (2) | 411,387 | r1×2 | verified×2 | 2/2 |
| tasks | 3 | 1,552s | 517s (3) | 217,014 | 72,338 (3) | 3,505,084 | r1×1(failed), r2×2 | failed×1→rework、verified×2 | 3/3 |
| boxer-check-tasks | 2 | 973s | 487s (2) | 175,143 | 87,572 (2) | 845,219 | r1×1, r2×1 | verified×2 | 2/2 |
| **implement** | **30** | **20,070s** | 772s (26) | **1,087,493** | 41,827 (26) | 12,739,425 | r1×30 | verified×27、running×1、無轉換×2 | **26/30** |
| boxer-accept | 2 | 2,572s | 1,286s (2) | 277,050 | 138,525 (2) | 3,003,058 | r1×2 | verified×2（雙 PASS） | 2/2 |
| metrics | 5 | 2,643s | 661s (4) | 174,847 | 43,712 (4) | 2,487,644 | r1×5 | verified×5 | 4/5 |
| summary | 1 | n/m | n/m | n/m | n/m | n/m | r1×1 | running（自身） | 0/1 |
| **合計** | **54** | **33,840s** | — | **2,729,430** | — | **36,286,407** | — | 48 verified／2 failed／2 running／2 無轉換 | **48/54** |

註：specify/tasks 各含 1 個 speckit-git 階段收尾 run（r006/r020，agent=bajie）。implement 未回填 4 條＝r025（降級 null+notes）＋r030/r031（dispatch 被拒、無 session）＋r047（簿記 run、無 session）；metrics 未回填 1 條＝r005（backfill run 自身）。重派率：infra 重派 3/54（5.6%）；stage rework 2/13 階段。並行利用：5 個並行 dispatch 組（r022∥r023∥r024 三向、r032∥r033、r037∥r038、r045∥r046、r049∥r050∥r051 三向）。

### 2.2 最長板分析

- **階段級最長板**：implement——duration 佔 59.3%（20,070/33,840s）、burn 佔 39.8%（1,087,493/2,729,430）。其內任務 run 16（含 segA/segB 拆分與 infra 重派）＋整合/驗證/簿記/backlog run 14。
- **單 run 最長**：r032（T008 jq conformance probe）2,641s；其次 r049（metrics 批量回填 9+3 條）2,295s、r034（T004 段 B 對抗驗證）2,167s、r010（plan r2 rework）1,818s。
- **單 run 最高 burn**：r010（plan r2）194,660（cache_read 8,573,052＝全 feature cache 之 23.6%——rework 重讀全上下文所致）；其次 r014（tasks r1）154,544、r046（終驗 B）144,999、r045（終驗 A）132,051。
- **wall-clock 結構**：r001→r048 共 20h24m，其中夜間 idle ~9h02m（r026 dispatch 23:16 → r027 重派 08:18，r025 死亡後之隔輪）；active wall ≈ 11.4h vs duration 總和 9.4h——並行度適度（均值 ≈1.2 run 並行），無大面積空轉。
- **返工成本**：plan 環（r007 fail＋r010 rework）305,590 burn／2,779s；tasks 環（r014 fail＋r017 rework）203,551／1,507s；合計 509,141（18.7%）／4,286s。triage 路由另計 104,275／572s。兩環均單輪收口——未見慣性返工。

### 2.3 implement per-task 明細（T001–T013；覆蓋 15/16 任務 run，n/m＝該 run 無實數 metrics）

| task | run（dispatch UTC） | agent | 終態 | duration_s | burn | cache_read | 重派 | 備註 |
|---|---|---|---|---|---|---|---|---|
| T001 | r021（12-31 22:45） | bailongma | verified | 481 | 23,645 | 344,571 | 0 | 基線 make test GREEN（phase-fallback 理由記錄於 anchor） |
| T002 | r022（12-31 22:56） | general | verified | 1,124 | 98,528 | 1,056,815 | 0 | 段 A 盲態測試作者 |
| T002 | r026（12-31 23:16） | bajie | verified | 414 | 64,544 | 571,986 | 0 | 段 B 實作者（ARCHITECTURE.md 地圖） |
| T003 | r023（12-31 22:56） | general | verified | 941 | 49,120 | 515,109 | 0 | 段 A 盲態測試（RED pre-edit） |
| T003 | r025（12-31 23:13） | bajie | running | n/m | n/m | n/m | — | **段 B dispatch 死亡**（session 未註冊；recovery_scan e0122 裁 infra failure） |
| T003 | r027（01-01 08:18） | bajie | verified | 145 | 29,143 | 171,983 | 1 | 段 B 重派（承接 r025） |
| T004 | r031（01-01 08:30） | general | 無轉換 | n/m | n/m | n/m | — | **dispatch 被拒**（permission.rejected；recovery e0139） |
| T004 | r033（01-01 08:32） | sunwukong | verified | 1,343 | 89,182 | 936,147 | 1 | 段 A 重派（test_layout_consistency.py） |
| T004 | r034（01-01 09:18） | honghaier | verified | 2,167 | 60,544 | 1,063,494 | 0 | 段 B 裁決（對抗驗證 F-0..F-5 實測） |
| T005 | r037（01-01 10:15） | bajie | verified | 133 | 25,600 | 172,133 | 0 | README drift 修復（green-flip Check A） |
| T006 | r038（01-01 10:15） | shawujing | verified | 789 | 14,671 | 115,202 | 0 | Dockerfile COPY 納圖（build-manifest enabler） |
| T007 | r024（12-31 22:56） | bajie | verified | 1,075 | 40,432 | 458,651 | 0 | 契約註記（N1/N2/N3 bounded edits，用戶裁決授權） |
| T008 | r030（01-01 08:30） | general | 無轉換 | n/m | n/m | n/m | — | **dispatch 被拒**（同上；recovery e0138） |
| T008 | r032（01-01 08:32） | bailongma | verified | 2,641 | 32,030 | 241,265 | 1 | jq 矩陣 conformance 9/9（expression 凍結、獨立重跑 twice） |
| T009 | r041（01-01 11:41） | taishanglaojun | verified | 1,206 | 118,269 | 2,409,796 | 0 | 兩段式起草→prop→用戶裁決→apply：**v24→v25、N_land=25**（human-gated） |
| T010 | —（簿記） | — | verified | n/m | n/m | n/m | 0 | 鏡像同步 f137daf（byte-identical live v25；經 r041 commit_landed 記錄） |
| T011+T012 | r043（01-01 14:38） | honghaier | verified | 412 | 44,792 | 649,410 | 0 | 串行 hard gate（禁並行，r016 F4）：SC-005 合成刪除 C2 被標記＋Q6 coverage 100%＋**Q7 五樁 abort 實燒實錄**（OQ-002 閉環） |
| T013 | r044（01-01 14:53） | bailongma | verified | 535 | 41,417 | 836,000 | 0 | ship sweep：容器門 1,283/0 ×2、FR-012 四敏感路徑 0、Q9 5/5、Q3/Q4/Q5 紅綠恢復 |

**判讀**：13/13 任務**內容級返工＝0**（全部任務 round 1 落地）；3 次重派全為 dispatch 層 infra（r025 會話死亡、r030/r031 許可失效），重派後即綠。segA/segB 拆分（T002/T003/T004）為計劃內之盲態測試→實作者分工，非返工。T011/T012 併為單一串行 run（r043）係 r016 F4 裁決（T011 scratch 突變不得與 T012 哈希計算競態）。

### 2.4 agent 配置對比（run_dispatched agent/model ⋈ metrics_backfilled ⋈ 終態；burn＝uncached）

| 配置（agent/model） | run 數 | metrics n | duration 均值 | burn 均值 | 終態 | 品質備註 |
|---|---|---|---|---|---|---|
| general / null | 15 | 12 | 652s | 75,112 | verified×11、failed×2、無轉換×2 | 主力（specify/plan/tasks/triage/metrics＋implement segA）；2 條 failed 均為 gate 對象 run（r007/r014，下一輪閉環，非執行失敗）；2 條無轉換為许可失效期之 dispatch 被拒（r030/r031——非 agent 過錯） |
| bailongma / null | 10 | 10 | 617s | 27,317 | verified×10 | 廉價穩定：基線/conformance/sweep/容器門/批次整合全承載 |
| honghaier / null | 9 | 9 | 893s | 91,112 | verified×9 | 全 boxer 審計（check×4＋accept×2＋T004 段 B 對抗＋T011/T012）；gate 裁決全部 verdict-validated |
| bajie / null | 8 | 7 | 279s | 29,129 | verified×7、running×1 | 最快均時（git checkpoint×3、segB 實作、README 修復）；1 條 running＝r025 dispatch 死亡（infra） |
| shawujing / null | 6 | 5 | 543s | 27,585 | verified×6 | 批次整合＋T006＋backlog（r050 覆蓋枚舉去重） |
| taishanglaojun / null | 2 | 2 | 1,102s | 88,861 | verified×2 | **樣本 <3——只列數據、不下結論**（T009 兩段式起草＋r051 v26 落地） |
| taibaixingjun / null | 2 | 1 | 2,295s | 114,454 | verified×1、running×1 | **樣本 <3——只列數據、不下結論**（r049 批量回填＋r054 覆盤自身） |
| sunwukong / null | 1 | 1 | 1,343s | 89,182 | verified×1 | **樣本 <3——只列數據、不下結論**（T004 段 A 盲態測試） |
| zhubajie / null | 1 | 1 | 1,283s | 11,704 | verified×1 | **樣本 <3——只列數據、不下結論**（r052 README 漂移清理） |

- **model 欄位 54/54 全 null**——配置維度實際只有 agent；與 004 T24 F6（server `model:str` enforcement 未對齊）互為鏡像，屬 carry-over（§6 A4）。
- **標識漂移**：bajie（8）vs zhubajie（1）、白龍馬/孫悟空/紅孩兒等拼音 vs 中文混用——疑似同體但台賬無正規化，**不合併**（無同一性證據；§5.3 記錄 5、§6 A3）。
- **路由調整建議（供 speckit-hyperdrive 規則 17 落點）**：無誤路由證據——專業配置（boxer/白龍馬/豬八戒/沙悟淨）全部短時、低成本、高首轮率；general 承載全部實質文字產出與 gate 對象 run。唯一觀察：许可失效窗（r030/r031 所屬）之 dispatch 目標配置需即時探測——已於 recovery 時改派有許可之配置（白龍馬/孫悟空），建議沉澱為 dispatch 前许可探測（§6 A6 關聯）。

---

## ③ Open Questions 分析

**樣本量注記**：OQ 總數 2（<3）——**不做聚類斷言**，逐條敘述並如實標註。兩條全數 closed，無未決 OQ。

### 3.1 逐條分析

**OQ-001（stage=specify，category=tech-choice）**
- 問題：SC-004 注入審計假設與封閉 run_dispatched payload 契約（contract.py 拒未知鍵、僅記 constitution_hash）矛盾——三條閉合路選哪條？
- 觸發：boxer r004 finding F1（MEDIUM confirmed）——台賬 payload 無欄位承載架構地圖注入證據。
- 選項：(a) anchor 自由文本記地圖哈希＋定義審計查詢法（零 server 改動，recommended）／(b) 擴充 payload 契約（超「不改 runtime」護欄）／(c) SC-004 改寫為 dispatch-prompt 層面可審。
- 裁決：**用戶選 (a)**——零 server 改動、不破護欄；plan 階段落實細節。後續驗證：SC-004 審計查詢法经 r043/r044/r046 實測有效（token 矩陣 9/9、鏡像 v25=N_land 核對）。
- 根因模式：審計類 SC 之聲稱未经封閉 schema 實測即入 spec。

**OQ-002（stage=tasks，category=acceptance-relaxation）**
- 問題：T012 的 Q7 觀察性驗證 fallback（無法安排受控觀測時以觀察計劃＋rule-text 驗證替代）是否可接受？
- 觸發：r014 報告開放問題 #3；HYPERDRIVE ON 自動採納「可接受」——被紅孩兒 r015 F1（HIGH）否決。
- 裁決：**刪除 fallback**（by=boxer-r015-gate）——以計劃替代實測屬 acceptance relaxation，FR-010/SC-004 核心 fail-closed 行為將未受驗證即 ship；三 abort observation 為 T012 硬完成條件，無法執行則任務未完成、封鎖 T013/ship、路由 triage。
- 後續驗證：r043 五樁 abort（missing/empty/junk/壞分隔/無數據行）全部實燒實錄，T012 PASS、T013 解阻。
- 根因模式：強制驗收觀測被設「計劃替代」出口；HYPERDRIVE ON 之自動採納不豁免 acceptance relaxation。

### 3.2 prompt 改進清單（每條含改寫文本與目標）

**PF-1**（源自 OQ-001；目標：`/speckit.specify` 命令 prompt）
> 改寫文本：「凡審計／追溯類 Success Criteria，入 spec 前必須先實測台賬 payload 契約（封閉 schema：contract.py 拒未知鍵）——確認審計聲稱可由既有欄位承載（如 anchor 自由文本＋定義審計查詢法）；不可承載時，要麼明示記錄機制（含改契約之範圍評估），要麼放軟聲明。未實測之審計聲稱不得寫入 SC。」
> 預期效果：杜絕「審計聲稱 vs 封閉契約」矛盾在 plan 階段才暴露（005 之 OQ-001 路徑）。

**PF-2**（源自 OQ-002；目標：`/speckit.tasks` 命令 prompt）
> 改寫文本：「強制驗收觀測（fail-closed 行為、容器門、live 驗證）不得設『計劃替代』fallback——無法執行時任務保持未完成並阻塞 ship，路由 triage。HYPERDRIVE ON 之自動採納不豁免 acceptance relaxation：此類觀測之取捨仍須 boxer 對照參照物裁決。」
> 預期效果：杜絕 acceptance-relaxation 型 tasks 缺陷（005 之 r015 F1 型，6 條 task-defect 中之最高危一級）。

（兩條 PF 之落地屬命令 prompt 層、非本技能產物——列 §6 A5 候編排器/用戶裁決。）

---

## ④ Plan 設計準確度

### 4.1 四源歸因（全 feature 23 條 findings）

| 源 | 條數 | 份額 | 明細 |
|---|---|---|---|
| spec | 1 | 4.3% | r004 F1（MEDIUM）：SC-004 審計假設 vs 封閉契約矛盾→OQ-001，用戶裁決路 (a)、spec 文本不改 |
| plan | 6 | 26.1% | r008 F1–F6（全 confirmed；triage r009 全判 plan-drift、錨定 spec.md 比對）：SC-005 稽核漏刪除（HIGH）、SC-004 查詢混入落地前事件（HIGH）、token regex 未錨定、canonical-key 矛盾、注入前置非 fail-closed、SC-006 驗證缺失 |
| tasks | 6 | 26.1% | r015 F1–F6（全 confirmed；triage r016 全判 task-defect、錨定 plan.md 基線）：T012 Q7 fallback（HIGH）、T008 契約表達式單邊改、T009 depends 缺 US2 依賴、T011/T012 批次競態、T008 紅證據形式化、P-marker 缺失 |
| code/contract | 2 | 8.7% | r043 兩 LOW：contract §2.1 判定 grep 對 commit message 敏感（→v26 ① 修復 9eb920f）、缺失檔 abort 訊息無 precondition 標籤（cosmetic、記錄） |
| 流程/文書/慣例 | 8 | 34.8% | r045 F1（MEDIUM 結案記錄矛盾→背書＋r047 對賬）、r045 F2/r046 F2（LOW N_land 措辭→r047）、r045 F3（LOW spec Status=Draft→全倉慣例、記錄不改）、r045 F4（LOW README 既有漂移→r052 7b5c8d4）、r045 F5（LOW mirror regex→v26 ③）、r046 F1（LOW checkbox 失真→r047 fd9189f）、r046 F3（LOW 覆蓋枚舉重複→r050 117ea7d） |

### 4.2 偏離率與溯源

- **spec→plan 偏離**：plan r1 有 6 條 confirmed 偏離（全 plan-drift，gate FAIL）；r2 零 blocking（3 條 LOW 記錄 N1–N3，用戶裁決「記錄不阻塞＋implement 順修」——T007 落地順修）。偏離率 r1：6/6 受審契約面有偏；r2：0。
- **plan→tasks 偏離**：tasks r1 有 6 條 confirmed 偏離（全 task-defect，gate FAIL）；r2 零（F7 confirmed=false 經 verdict-validated，e0082）。
- **tasks 溯源缺口數**：**0 未決**——12 條 triage 指紋全數 remediation（r010/r017）；T001–T013 全數 verified 且每任務帶 FR/SC 引用；r046 F1 checkbox 失真經 r047 對賬收編（fd9189f），溯源鏈完整（19/19 FR/SC 錨點，r045/r046 獨立核對）。
- **gate 失敗模式聚類（按 triage category）**：plan-drift×6（單輪收口）、task-defect×6（單輪收口）；無慣性指紋、無三振、無跨輪碰撞——gate 失败模式均為「上游文字語義缺口」型而非架構誤判型（與 003 教訓 exp_b33cf 一致）。

---

## ⑤ 質量與遺留

### 5.1 strike 史（triage-log.md，append-only 裁決台賬）

- **r009 輪**（plan）：6 指紋全首現、全「必修」、全 plan-drift、路由 rework:plan，無偏離。plan 階段 1 次 FAIL（未達規則 15「連續兩次」階段級停止條件）。
- **r016 輪**（tasks）：6 指紋零碰撞、計數皆 1、全「必修」、全 task-defect、路由 rework:tasks。F1 category 裁決注（acceptance-relaxation 本質 vs task-defect 路由）與 F5 注（🔴 marker 語義衝突）均入檔。
- **合計**：12 指紋、全 strike=1；三振出局 0、known-issues 升級 0、findings 駁回 0。

### 5.2 驗收結論與 v26 backlog 閉環

- **終驗**：雙 boxer 雙 PASS（r045：M1–M12 機械全綠、jq 矩陣 9/9 獨立重跑、19/19 錨點；r046：覆蓋集合 21≡21 雙向、四節依序、Q9 caps、Check A/B 獨立 reimplement、import 圖↔map 交叉驗證）；r045 F1（MEDIUM）以編排器背書處置（e0222 全文）。
- **ship 判定**：r048 容器門 green（ship HEAD fd9189f：1,283/8/0、exit 0、86.94s，與 r044 基線持平；map hash 4cec54348985 未變）——Principle I 交付裁決於交付態生效。
- **交付物**：(1) ARCHITECTURE.md living architecture map（覆蓋集 21、Q9：1 檔/103 行/1,431 詞/4 標題依序/無外部平台）；(2) hyperdrive 注入/commit 紀律（live v25→v26、N_land=25、rule 1 行首錨定＋rule 7 --format=）；(3) 雙漂移防線（Check A/B 一致性＋SC-004/SC-005 注入/刪除審計）。
- **v26 backlog 5 項全數落地**：① contract §2.1 grep 加固（v26、9eb920f）② rule-1 行首錨定澄清（v26）③ rule-1 字面偵測 regex（v26）④ README skills/boxer.md 漂移（7b5c8d4）⑤ 覆蓋枚舉去重（117ea7d，共用 helper）。

### 5.3 台賬元數據殘留（誠實披露——記錄，非掩蓋）

1. **r025 無終態轉換**：recovery_scan（e0122）裁 infra failure＋redispatch，但 r025  formally 停留 running——規則 14 之用戶裁決閘（標 failed/cancelled）未走。不影響任何任務結論（r027 已 verified），唯 fold 終態率非 100%。§6 A1。
2. **5 run 無 metrics_backfilled 事件**：r005（backfill run 自身缺口）、r030/r031（dispatch 被拒、無 session——可記 null+notes 而未記）、r047（簿記 run 無 session）、r054（自身、運行中）。§6 A2。
3. **e0221 envelope 異常**（歷史行）：state_transition 之 from/to/trigger 同時存在於頂層與 payload——手動 append 路徑之歷史殘留；append-only 紀律不改寫，新事件一律標準六鍵 envelope。
4. **event_id 空洞 e0114/e0120**（歷史）：id 序列有兩洞（推測為歷史修正所致）；唯一性與格式全綠，無 fold 影響。
5. **agent 標識漂移**：bajie/zhubajie、拼音/中文混用（54 run 內 9 種標記）；聚合時不合併。§6 A3。
6. **model 全 null**（54/54）：server enforcement 對齊屬 004 T24 F6 carry-over。§6 A4。
7. **workflow 工具根路徑不可達**：workflow_record_event／workflow_query_metrics 之 workflow root 不含本倉（WORKFLOW_NOT_FOUND／ledger_present:false，004/005 兩度觀測）——台賬一律 manual append＋寫後全維度驗證。§6 A6。

---

## ⑥ Action Items（每條綁證據；無證據者不入此節）

| # | 建議 | owner（具體到 skill/命令/prompt） | 預期效果 | 可驗證判據 | 證據 |
|---|---|---|---|---|---|
| A1 | recovery 裁重派後，原 run 補終態轉換（failed/cancelled，依規則 14 裁決閘） | speckit-hyperdrive 規則 4/14＋speckit-hyperdrive-ledger 恢復節 | fold 終態率可達 100%，recovery 不留 running 懸案 | workflow_query_metrics 對本 feature fold：無非終態 run（r025 型懸案＝0） | e0111–e0122（r025 無終態）；005 ledger skill「恢復與 lazy 遷移」(a) 型 |
| A2 | dispatch 被拒／簿記 run 亦記 null+notes 之 metrics_backfilled（降級模式全覆蓋） | speckit-hyperdrive 批量回填協議 | closing 邊界「全部已 dispatch 之 run 都有 metrics_backfilled 或 null+notes」零遺漏 | 下一 feature closing 邊界：無事件 run 數＝0 | 本 feature 5/54 無事件（r005/r030/r031/r047/r054）；r025 降級先例 e0190 |
| A3 | run_dispatched agent 欄位正規化列舉（拼音/中文擇一、固定枚舉） | speckit-hyperdrive dispatch 模板（agent 欄位契約） | 聚合統計免_alias 合併，配置成本品質分析可直接機讀 | 下一 feature 台賬：agent 值 ∈ 固定枚舉（無 bajie/zhubajie 型同體異名） | r024 agent=bajie vs r052 agent=zhubajie；004 同款漂移（bajie/豬八戒） |
| A4 | model 欄位 server enforcement 對齊（carry-over） | 004 T24 F6 修復 batch（workflow 工具 server） | model 維度可分析（要麼非 null、要麼契約明示 null 合法） | enforcement 上線後 dispatch 實踐要麼帶非 null model、要麼 validation 明示接受 null | 005 54/54 全 null；ledger skill model 契約注（004 實測 77/77 null） |
| A5 | PF-1/PF-2 prompt 改寫落地（§3.2 文本） | `/speckit.specify` 與 `/speckit.tasks` 命令 prompt（候用戶准令） | 審計類 SC 先實測契約；強制驗收觀測無計劃替代出口 | 下一 feature：無 OQ-001 型矛盾 OQ、無「計劃替代」fallback 入 tasks.md | OQ-001/OQ-002（open-questions.jsonl）；r015 F1（e0069 gate evidence） |
| A6 | workflow 工具 workflow root 配置對齊本倉（或文件化「root 不可達→manual append」為常態路徑） | workflow 工具部署配置（004 交付物） | 台賬寫入回归 server 驗證快車徑（冪等/envelope 檢查內建） | workflow_query_metrics(005) 回 ledger_present:true 且 fold 與 manual 台賬一致 | WORKFLOW_NOT_FOUND（本 run 實測）；hyperdrive-state 環境注記（「running server (9527) workflow root 達不到本倉」） |

**記錄（不入 Action Items）**：e0221 envelope 異常與 e0114/e0120 空洞為歷史行、append-only 不改寫（§5.3 記錄 3/4）；r045 F3 spec Status=Draft 屬全倉慣例、005 範圍外（記錄不改，hyperdrive-state 已有裁決）。

---

## ⑦ Ontology 推送記錄

- **推送**：3 條可遷移教訓（kind=lesson），每條獨立 batchId（技能陷阱條款：一次調用只綁定一條內容—an one-batchId-per-lesson）：
  - `hyperdrive-005-architecture-context-retro-20270102-l1`——session metrics 回填必候終態（active 不採數、自身不自補、降級 null+notes、回填不改狀態）。sourceRefs：events.jsonl、hyperdrive-state.md。
  - `...-l2`——dispatch 層故障恢復模式（recovery_scan 三件套＋redispatch-as-rNNN、不改寫歷史；005 三例零任務損失）。sourceRefs：events.jsonl。
  - `...-l3`——acceptance-relaxation fallback 為 gate 所否（強制驗收觀測無計劃替代出口；HYPERDRIVE ON 不豁免）。sourceRefs：open-questions.jsonl、triage-log.md、events.jsonl。
- **標籤**：ontology_search（kinds=vocabulary_concept）未發現可復用概念——依陷阱條款不自造標籤，about/tags 省略（避免 label-resolution 整批拒絕）。
- **狀態**：三批 experience_status 驗證零 finding（entries 空）→ review_promote **全數 succeeded**（auditEntryRef sha256:069b67…／983c66…／3512a4…）。無 flagged/rejected、無留隊人工處置項。
- **復用檢查**：推送前 search 確認既有相鄰記錄（003 metrics schema 自發現 exp_b32a1…、004 ledger 枚舉漂移 exp_b04f9…、返工語義 exp_b33cf…）——本次三條為新主題（回填邊界紀律／dispatch 恢復模式／acceptance-relaxation），無重複。

---

## 審計附錄 A — 全 run 清單（54 runs，時間序；數據全部來自 events fold；n/m＝該 run 無實數 metrics）

| run | dispatched (UTC) | stage | skill | rd | agent | task | 終態 | duration_s | burn | cache_read | commit |
|---|---|---|---|---|---|---|---|---|---|---|---|
| r001 | 12-31 19:41 | precheck | speckit-precheck | 1 | bailongma | — | verified | 59 | 14,924 | 26,574 | — |
| r002 | 12-31 19:44 | specify | /speckit.specify | 1 | general | — | verified | 554 | 79,892 | 597,283 | — |
| r003 | 12-31 19:44 | metrics | opencode-session-metrics | 1 | general | — | verified | 83 | 23,605 | 18,759 | — |
| r004 | 12-31 19:55 | boxer-check-specify | speckit-boxer | 1 | honghaier | — | verified | 420 | 53,530 | 270,836 | — |
| r005 | 12-31 20:04 | metrics | opencode-session-metrics | 1 | general | — | verified | n/m | n/m | n/m | — |
| r006 | 12-31 20:11 | specify | speckit-git | 1 | bajie | — | verified | 79 | 15,380 | 99,307 | 5e0dcdf508aa36d7368c60bac2061dabbffb64c1 |
| r007 | 12-31 20:13 | plan | /speckit.plan | 1 | general | — | failed | 961 | 110,930 | 1,364,960 | — |
| r008 | 12-31 20:31 | boxer-check-plan | speckit-boxer | 1 | honghaier | — | verified | 610 | 93,511 | 1,111,839 | — |
| r009 | 12-31 20:43 | triage | speckit-triage | 1 | general | — | verified | 276 | 62,303 | 255,926 | — |
| r010 | 12-31 20:49 | plan | /speckit.plan (rework) | 2 | general | — | verified | 1818 | 194,660 | 8,573,052 | — |
| r011 | 12-31 21:21 | boxer-check-plan | speckit-boxer | 2 | honghaier | — | verified | 891 | 115,439 | 1,167,748 | — |
| r012 | 12-31 21:37 | metrics | opencode-session-metrics | 1 | general | — | verified | 104 | 14,616 | 46,318 | — |
| r013 | 12-31 21:42 | plan | speckit-git | 1 | bajie | — | verified | 66 | 15,342 | 82,991 | d16c5e16353d09a66986d4976f8044d929405cbb |
| r014 | 12-31 21:43 | tasks | /speckit.tasks | 1 | general | — | failed | 1237 | 154,544 | 3,109,452 | — |
| r015 | 12-31 22:05 | boxer-check-tasks | speckit-boxer | 1 | honghaier | — | verified | 372 | 79,007 | 245,298 | — |
| r016 | 12-31 22:15 | triage | speckit-triage | 1 | general | — | verified | 296 | 41,972 | 155,461 | — |
| r017 | 12-31 22:21 | tasks | /speckit.tasks (rework) | 2 | general | — | verified | 270 | 49,007 | 333,192 | — |
| r018 | 12-31 22:26 | boxer-check-tasks | speckit-boxer | 2 | honghaier | — | verified | 601 | 96,136 | 599,921 | — |
| r019 | 12-31 22:39 | metrics | opencode-session-metrics | 1 | general | — | verified | 161 | 22,172 | 114,564 | — |
| r020 | 12-31 22:42 | tasks | speckit-git | 1 | bajie | — | verified | 45 | 13,463 | 62,440 | 8205b329244aa6bf7fa8783e650eaa3974060ee2 |
| r021 | 12-31 22:45 | implement | /speckit.implement | 1 | bailongma | T001 | verified | 481 | 23,645 | 344,571 | — |
| r022 | 12-31 22:56 | implement | /speckit.implement | 1 | general | T002 | verified | 1124 | 98,528 | 1,056,815 | — |
| r023 | 12-31 22:56 | implement | /speckit.implement | 1 | general | T003 | verified | 941 | 49,120 | 515,109 | — |
| r024 | 12-31 22:56 | implement | /speckit.implement | 1 | bajie | T007 | verified | 1075 | 40,432 | 458,651 | — |
| r025 | 12-31 23:13 | implement | /speckit.implement | 1 | bajie | T003 | running †1 | n/m | n/m | n/m | — |
| r026 | 12-31 23:16 | implement | /speckit.implement | 1 | bajie | T002 | verified | 414 | 64,544 | 571,986 | — |
| r027 | 01-01 08:18 | implement | /speckit.implement | 1 | bajie | T003 | verified | 145 | 29,143 | 171,983 | — |
| r028 | 01-01 08:23 | implement | speckit-parallel-exec | 1 | shawujing | — | verified | 129 | 23,976 | 243,411 | dc8f79b |
| r029 | 01-01 08:25 | implement | speckit-parallel-exec | 1 | bailongma | — | verified | 163 | 18,751 | 75,326 | — |
| r030 | 01-01 08:30 | implement | /speckit.implement | 1 | general | T008 | 無轉換 †2 | n/m | n/m | n/m | — |
| r031 | 01-01 08:30 | implement | /speckit.implement | 1 | general | T004 | 無轉換 †2 | n/m | n/m | n/m | — |
| r032 | 01-01 08:32 | implement | /speckit.implement | 1 | bailongma | T008 | verified | 2641 | 32,030 | 241,265 | — |
| r033 | 01-01 08:32 | implement | /speckit.implement | 1 | sunwukong | T004 | verified | 1343 | 89,182 | 936,147 | — |
| r034 | 01-01 09:18 | implement | /speckit.implement | 1 | honghaier | T004 | verified | 2167 | 60,544 | 1,063,494 | — |
| r035 | 01-01 10:01 | implement | speckit-parallel-exec | 1 | shawujing | — | verified | 341 | 32,270 | 308,599 | — |
| r036 | 01-01 10:08 | implement | speckit-parallel-exec | 1 | bailongma | — | verified | 369 | 15,369 | 77,598 | — |
| r037 | 01-01 10:15 | implement | /speckit.implement | 1 | bajie | T005 | verified | 133 | 25,600 | 172,133 | — |
| r038 | 01-01 10:15 | implement | /speckit.implement | 1 | shawujing | T006 | verified | 789 | 14,671 | 115,202 | — |
| r039 | 01-01 10:39 | implement | speckit-parallel-exec | 1 | shawujing | — | verified | 334 | 19,968 | 231,851 | — |
| r040 | 01-01 10:42 | implement | speckit-parallel-exec | 1 | bailongma | — | verified | 466 | 36,080 | 366,188 | — |
| r041 | 01-01 11:41 | implement | speckit-hyperdrive-rule-drafting | 1 | taishanglaojun | T009 | verified | 1206 | 118,269 | 2,409,796 | f137daf |
| r042 | 01-01 11:41 | implement | opencode-session-metrics | 1 | bailongma | — | verified | 454 | 52,197 | 234,205 | — |
| r043 | 01-01 14:38 | implement | speckit-boxer-verification | 1 | honghaier | — | verified | 412 | 44,792 | 649,410 | — |
| r044 | 01-01 14:53 | implement | speckit-hyperdrive | 1 | bailongma | T013 | verified | 535 | 41,417 | 836,000 | — |
| r045 | 01-01 15:14 | boxer-accept | speckit-boxer | 1 | honghaier | — | verified | 1414 | 132,051 | 1,556,153 | — |
| r046 | 01-01 15:14 | boxer-accept | speckit-boxer | 1 | honghaier | — | verified | 1158 | 144,999 | 1,446,905 | — |
| r047 | 01-01 15:55 | implement | speckit-hyperdrive | 1 | shawujing | — | verified | n/m | n/m | n/m | fd9189f |
| r048 | 01-01 15:55 | implement | speckit-hyperdrive | 1 | bailongma | — | verified | 471 | 21,036 | 182,911 | — |
| r049 | 01-01 16:29 | metrics | opencode-session-metrics | 1 | taibaixingjun | — | verified | 2295 | 114,454 | 2,308,003 | — |
| r050 | 01-01 16:29 | implement | speckit-hyperdrive | 1 | shawujing | — | verified | 1122 | 47,043 | 686,260 | 117ea7d |
| r051 | 01-01 16:29 | implement | speckit-hyperdrive | 1 | taishanglaojun | — | verified | 999 | 59,453 | 554,622 | 9eb920f, MIRROR-v26 |
| r052 | 01-01 16:50 | implement | speckit-hyperdrive | 1 | zhubajie | — | verified | 1283 | 11,704 | 115,249 | 7b5c8d4 |
| r053 | 01-01 17:13 | implement | speckit-hyperdrive | 1 | bailongma | — | verified | 533 | 17,729 | 120,643 | — |
| r054 | 01-01 17:22 | summary | speckit-summary | 1 | taibaixingjun | — | running †3 | n/m | n/m | n/m | — |
†1 r025：dispatch 層死亡（session 未註冊）；recovery_scan e0122 裁 infra failure＋redispatch（r027 承接），原 run 未走終態轉換（§5.3 記錄 1）。
†2 r030/r031：dispatch 被拒（permission.rejected），無 session 生成、無終態轉換；recovery e0138/e0139 裁 redispatch（r032/r033 承接）。
†3 r054：本覆盤 run 自身，運行中——metrics 候下一邊界（自指披露見報告頭部）。

---

## 審計附錄 B — Workflow 可視化（任務 DAG＋實際執行態）

圖例：綠＝verified；紅＝failed（gate 對象）／dispatch 層失敗；黃虛線＝infra 重派（recovery_scan 裁決）。
管線環：三 gate 各經 FAIL→triage→rework→PASS（邊標 triage category）；implement DAG 邊＝tasks.md Depends；
infra 重派三例（r025→r027／r030→r032／r031→r033）與任務對應以標籤註明。

```mermaid
flowchart TD
    subgraph PIPE["Pipeline gates — spec→plan→tasks"]
        direction TB
        G0["precheck r001"] --> G1["specify r002"] --> G2["boxer-check-specify r004"]
        G2 --> P1["plan r1 r007"]
        P1 -->|"triage r009: plan-drift x6 → rework:plan"| P2["plan r2 r010"]
        P2 --> G3["boxer-check-plan r011 PASS"]
        G3 --> K1["tasks r1 r014"]
        K1 -->|"triage r016: task-defect x6 → rework:tasks"| K2["tasks r2 r017"]
        K2 --> G4["boxer-check-tasks r018 PASS"]
    end
    subgraph IMPL["implement task DAG — Depends edges, all verified"]
        direction TB
        T001["T001 baseline"] --> T002["T002 map segA+B"]
        T001 --> T003["T003 pointer segA+B"]
        T001 --> T004["T004 layout test segA+B"]
        T002 --> T004
        T002 --> T006["T006 Dockerfile"]
        T002 --> T009["T009 two-phase apply v25"]
        T004 --> T005["T005 README drift"]
        T004 --> T009
        T005 --> T009
        T006 --> T009
        T007["T007 contract notes"] --> T009
        T008["T008 jq conformance"] --> T009
        T009 --> T010["T010 mirror sync"]
        T010 --> T011["T011 SC-005 synth deletion"]
        T009 --> T012["T012 Q6+Q7 validation"]
        T010 --> T012
        T011 --> T012
        T012 --> T013["T013 ship sweep"]
        T001 --> T013
    end
    subgraph INFRA["dispatch-layer infra redispatch (recovery_scan)"]
        direction TB
        R025["r025 dead (T003 segB)"] -.->|redispatch r027| OK1["verified"]
        R030["r030 rejected (T008)"] -.->|redispatch r032| OK2["verified"]
        R031["r031 rejected (T004 segA)"] -.->|redispatch r033| OK3["verified"]
    end
    G4 -->|"HYPERDRIVE ON: gates 不停等"| IMPL
    IMPL --> ACCEPT["boxer-accept r045 + r046 double PASS"] --> SHIP["ship HEAD r048 container gate green"]
    classDef ok fill:#d4edda,stroke:#28a745,color:#155724
    classDef fail fill:#f8d7da,stroke:#dc3545,color:#721c24
    classDef infra fill:#fff3cd,stroke:#ffc107,color:#856404
    class G0,G1,G2,P2,G3,K2,G4,T001,T002,T003,T004,T005,T006,T007,T008,T009,T010,T011,T012,T013,OK1,OK2,OK3,ACCEPT,SHIP ok
    class P1,K1,R025,R030,R031 fail
```

**DAG 判讀**：關鍵路徑 T001→T002→T004→{T005,T009}→T010→T011→T012→T013（T009 之六依賴中 T007/T008 為 artifact-independent 可並行——r024/r032 與 US1/US2 並行落地印證）；三對串行尾（T010→T011→T012）為 r016 F3/F4 裁決之依賴強制（git-state hygiene＋哈希競態），非調度失誤。雙 boxer 終驗（r045∥r046）與 ship 容器門（r048）其後串接；backlog 修復（r050/r051/r052）與 metrics 回填（r049）為交付態之非阻塞尾巴，不入 DAG 主鏈。
