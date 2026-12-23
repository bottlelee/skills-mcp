---
scope: global
version: 1
created: '2026-12-23T18:25:46.194386+00:00'
updated: '2026-12-23T18:25:46.194386+00:00'
name: opencode-session-metrics
description: 按 subagent sessionID 從 OpenCode 本地庫只讀查詢單會話的 tokens 用量（input/output/reasoning/cache_read）與起止時間，輸出單行 JSON——供編排器/覆盤流程回填運行台賬。當需要「這個 subagent 燒了多少 tokens / 跑了多久」時載入執行。
tags:
- observability
- opencode
- telemetry
---


## 適用場景

- orchestrator（如 speckit-hyperdrive）在 subagent 完成後，按 dispatch 返回的 sessionID 回填 runs 台賬的 tokens 與起止時間。
- 覆盤審計時抽查單個會話的實際消耗。

## 前置條件

- OpenCode 本地庫存在：`~/.local/share/opencode/opencode.db`（以 `mode=ro` 只讀打開，WAL 模式下可安全並發讀）。
- 輸入：subagent sessionID（dispatch 時由 harness 返回）作為 argv $1。

## 步驟

1. 執行附件腳本 stage-1，argv 傳入 sessionID。完成判據：stdout 得到一行 JSON——要麼含 `started_at`/`ended_at`/`tokens{input,output,reasoning,cache_read}`，要麼含明確的 `error` 字段。
2. 解讀結果交回調用方：正常→直接粘貼進台賬行；`session_not_found` 或其他 error→調用方將 tokens/時間記 null 並在 notes 註明原因，不阻塞主流程、重試不超過一次。

## 常見陷阱 / 例外處理

- 時間字段可能是 epoch 毫秒或 ISO 字符串：腳本已統一正規化為 UTC `%Y-%m-%dT%H:%M:%SZ`，調用方不要自行猜格式。
- 庫被鎖或路徑不存在：輸出 error 對象即可；切勿改用寫模式重試。

## 禁止事項

- 絕不打開寫模式、絕不用 SQL 寫語句觸碰 opencode.db——本技能只讀。
- 只按 id 查單行；不做全表掃描或批量導出會話數據。

## 附件腳本

### stage-1 查詢單會話指標
```bash
python3 - "$1" <<'EOF'
import sqlite3, json, sys, os, datetime
sid = sys.argv[1]
db = os.path.expanduser("~/.local/share/opencode/opencode.db")
def iso(v):
    if v is None: return None
    if isinstance(v, (int, float)):
        v = v / 1000 if v > 1e12 else v
        return datetime.datetime.fromtimestamp(v, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return str(v)
try:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    r = con.execute("select time_created,time_updated,tokens_input,tokens_output,tokens_reasoning,tokens_cache_read from session where id=?", (sid,)).fetchone()
    print(json.dumps({"started_at": iso(r[0]), "ended_at": iso(r[1]), "tokens": {"input": r[2], "output": r[3], "reasoning": r[4], "cache_read": r[5]}} if r else {"error": "session_not_found", "session_id": sid}))
except Exception as e:
    print(json.dumps({"error": str(e)}))
EOF
```
