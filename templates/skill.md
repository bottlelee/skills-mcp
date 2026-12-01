---
name: <slug>
description: 一句話描述此 skill 何時該用、判斷條件（agent 匹配的第一依據）
scope: project
tags: [tag1, tag2]
version: 1
created: 2026-01-01
updated: 2026-01-01
---

## 適用場景
（何時該用；觸發條件）

## 前置條件
（環境 / 權限 / 依賴）

## 步驟
1.

## 常見陷阱 / 例外處理
（偏離與例沉澱點）

## 禁止事項

## 附件腳本（選用，數據處理類 skill）
> 每 stage 一個 `### stage-N` 子節 + fenced code block。腳本與 SOP 同版本、
> 同一兩段式 + 密鑰掃描；run-specific 輸入走 argv、中段腳本只認 `$WORKDIR`。
> 整包 body > 50KB 即觸發拆成獨立 asset（方案 B）。

### stage-1
```bash
# 取數 / 邊段腳本；run-specific 參數走 argv
```
