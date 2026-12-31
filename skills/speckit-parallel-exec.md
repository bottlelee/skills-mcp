---
scope: global
version: 2
created: '2026-12-30T17:15:44.648464+00:00'
updated: '2026-12-31T18:40:39.495832+00:00'
name: speckit-parallel-exec
description: 多 subagent 並行執行機制——編排器（speckit-hyperdrive 等）要同時 dispatch ≥2 個彼此獨立的任務、需要成批、隔離與整合時載入。內容：依賴閘（depends_on/blocked_by）、衝突檢查與並行度下調、git worktree 生命週期、integrator 整合流程、merge 衝突處理、串行降級。全部為本地 git 操作，永不 push。
tags:
- speckit
- parallel
- worktree
---



# speckit-parallel-exec

多 subagent 並行執行的機制契約。編排器負責「何時並行、並行多少、風險分級」（見 speckit-hyperdrive 規則 2／3）；本 skill 負責「怎麼並行才安全」：成批、隔離、整合。所有操作皆本地 git——遠程操作（push）一律屬編排器風險分級的 high，本 skill 永不觸發。

## 適用場景

- 編排器有效並行度 >1，按批 dispatch 彼此獨立的任務（如 implement 階段的多任務批次）。
- 串行（N=1）或批內無可並行任務 → 按「串行降級」執行，不建 worktree。

## 步驟

1. **成批（dispatch 前檢查）**：
   - **依賴閘**：任務的 `depends_on`（來源＝tasks.md 的任務順序與顯式標註；無標註時保守視為依賴前一任務）必須全部在 events fold 中達終態 `verified`——未達標的任務在其 run_dispatched payload 記 `blocked_by`，不 dispatch。
   - **衝突檢查**：觸碰相同文件區域／目錄的任務不同批——判斷材料＝tasks.md 錨點＋實作預估 changed-files；預估不可靠時拆批。
   - **兩可從少**：寧可一批少跑一個，不可強湊並行導致整合衝突。
2. **建隔離工作區**：dispatch 前為每個任務建 worktree：
   `git worktree add <repo>/.worktrees/<run_id> -b hyperdrive/<run_id>`（base＝當前 HEAD）。
   `.worktrees/` 必須在 .gitignore——若無，先補條目並單獨 commit（純機械改動，不屬任何 feature 批次）。
   Subagent workdir＝該 worktree（仍在倉庫根內，工作目錄紀律不變）；commit 落在 `hyperdrive/<run_id>` 分支，message 帶 `{run_id}·{stage}`＋task_id。
3. **並行執行紀律**：**共享文件禁寫**——並行 subagent 不寫 tasks.md、台賬或任何自己 worktree 外的文件；tasks.md checkbox 由 integrator 於整合時統一更新。
4. **整合合併**（前置：批內全部任務分支已返回且過 orchestrator 機械核驗）：
   - dispatch 一個 **integrator** subagent：從 HEAD 建整合分支 `hyperdrive/integrate/<batch_id>`，按任務順序逐一 merge 各任務分支（優先 `--ff-only`，否則 `--no-ff`），並同步更新 tasks.md checkbox 與錨點物料。
   - dispatch **批次 verifier**（唯讀）實跑該批全部相關測試——此即編排器規則 12(c) 批次復跑在並行模式的形態；verifier 的工作位置＝自整合 worktree 所建之淨化快照（剔除過程台賬檔，循編排器規則 19），物理隔絕過程物料。
   - **綠**：主工作目錄 fast-forward 到整合分支；orchestrator append `commit_landed` 事件（payload 帶 integrate={branch, integrated:true}），相關 task run 轉 `verified`；清理該批全部 worktree 與分支。
   - **紅**：刪整合分支與 worktree，相關 task run 轉 `failed`，findings 送 triage——返工任務開新分支重跑本流程。
5. **清理**：任務整合完成或被取消後 `git worktree remove <path>`；未合併分支的刪除記入 anchor（reflog 可恢復，屬機械操作）。
6. **串行降級**：N=1、批內任務全部有依賴、或用戶關閉並行 → 直接在主工作目錄作業，不建 worktree，批次復跑與 commit 依編排器既有契約（規則 12(c)／規則 7）。

## Merge 衝突處理

- integrator 遇衝突 → **立即停止、不強解**，回報衝突文件與兩側 diff 摘要。
- orchestrator 送 `speckit-triage`（category=impl-defect，指紋帶 `merge-conflict` 標記）；解衝突以新任務重派（在其 worktree 內基於整合分支進行），不由 orchestrator 或 integrator inline 解。

## 禁止事項

- 不 git push、不做任何遠程寫；不 inline 解決 merge 衝突；並行 subagent 不共用 worktree、不寫共享文件；verifier 保持唯讀。
