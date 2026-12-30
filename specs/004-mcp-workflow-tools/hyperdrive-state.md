# hyperdrive-state — 004-mcp-workflow-tools

- 當前階段與 gate 狀態：**specify 階段 CLOSED**（gate PASS, blocking=0）；metrics 批量回填（r008）執行中；下一步 commit＋plan
- HYPERDRIVE 模式：ON（全自動）
- 各階段輪次／attempt：precheck ✓；specify r1 failed→triage→r2 ✓（gate PASS）；triage ✓；boxer r1 ✓ FAIL 裁決／r2 ✓ PASS 裁決；metrics r004 ✓ r008 running
- 累計 token 消耗：uncached burn 484,605（feature 預算 600k 的 81%）；**stage 超支**：specify+boxer-check 350,752／150k（234%）→ 規則 16 halt，待用戶裁決
- 未解決問題摘要：OQ-001（stage 枚舉扩展）、OQ-002（命名驗證需解析 .data.title；r001/r002 named=false 為誤報，實際已命名）｜原摘要：OQ-001（stage 枚舉缺 precheck/metrics/retro——自動採納扩展，落地留收尾後）
- 下一步動作：r008 回填 → commit spec 產物（r006·specify 身份，speckit-git MEMORY 規範）→ dispatch plan（N1/N2/N3 carry-to-plan 入 prompt）
- Token Budget（提議值，用戶可改）：run 40k / stage 150k / feature 600k（data source: metrics_backfilled）
