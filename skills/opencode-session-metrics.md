---
scope: global
version: 2
created: '2026-12-23T18:25:46.194386+00:00'
updated: '2026-12-27T17:38:00.588580+00:00'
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
- Schema 注意：OpenCode 曾遷移 session 存儲表（2026-12 實測觀測到 v1 `session` → `session_v2`；歷史台賬 id 全部只存在於 v2）。腳本因此**不硬編碼表名**——執行時自發現候選表並過濾缺列者，容忍日後的 v3/v4 遷移。
- 輸入：subagent sessionID（dispatch 時由 harness 返回）作為 argv $1。

## 步驟

1. 執行附件腳本「查詢會話指標」，argv 傳入 sessionID。完成判據：stdout 得到一行 JSON——成功時含 `source_table`/`started_at`/`ended_at`/`tokens{input,output,reasoning,cache_read}`；失敗時含明確的 `error` 字段（not-found 情形附 `probed_tables`/`schema_skipped` 自診斷資訊）。
2. 解讀結果交回調用方：正常→直接粘貼進台賬行（`source_table` 一併記入 notes 留溯源）；`session_not_found` 或其他 error→調用方將 tokens/時間記 null、notes 記錄 error 对象原文（含自診斷欄位），不阻塞主流程、重試不超過一次。

## 常見陷阱 / 例外處理

- 時間字段可能是 epoch 毫秒或 ISO 字符串：腳本已統一正規化為 UTC `%Y-%m-%dT%H:%M:%SZ`，調用方不要自行猜格式。
- 庫被鎖或路徑不存在：輸出 error 對象即可；切勿改用寫模式重試。
- 未來遷移改了**列名**（如 tokens_input 更名）：腳本會把所有缺列候選表報進 `schema_skipped.missing_columns`——這是給維護者的診斷訊號，不要猜 alias、不要在調用方繞路；正確處置是修本 skill 腳本適配新 schema。
- 候選表枚舉只讀 `sqlite_master`/`pragma table_info` 中繼資料（數行規模），資料查詢仍是一律主鍵等值單行探測——與禁止事項不衝突。

## 禁止事項

- 絕不打開寫模式、絕不用 SQL 寫語句觸碰 opencode.db——本技能只讀。
- 只按 id 查單行；不做全表掃描或批量導出會話數據（schema 自發現僅限 sqlite_master/table_info 中繼資料，屬例外允許面）。

## 附件腳本

### 查詢會話指標（表自發現）
```bash
python3 - "$1" <<'EOF'
import sqlite3, json, sys, os, re, datetime
sid = sys.argv[1]
db = os.path.expanduser("~/.local/share/opencode/opencode.db")
REQUIRED = ("id", "time_created", "time_updated",
            "tokens_input", "tokens_output", "tokens_reasoning", "tokens_cache_read")

def iso(v):
    if v is None: return None
    if isinstance(v, (int, float)):
        v = v / 1000 if v > 1e12 else v
        return datetime.datetime.fromtimestamp(v, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return str(v)

def version_of(name):
    m = re.fullmatch(r"session(?:_v(\d+))?", name or "")
    return int(m.group(1) or 0) if m else -1

try:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    candidates, skipped = [], []
    for (name,) in con.execute("select name from sqlite_master where type='table'"):
        v = version_of(name)
        if v < 0:
            continue
        cols = {c[1] for c in con.execute('pragma table_info("%s")' % name)}
        missing = [c for c in REQUIRED if c not in cols]
        if missing:
            skipped.append({"table": name, "missing_columns": missing})
        else:
            candidates.append((v, name))
    candidates.sort(reverse=True)  # newest schema version first
    probed = []
    for v, name in candidates:
        probed.append(name)
        r = con.execute(
            'select time_created,time_updated,tokens_input,tokens_output,'
            'tokens_reasoning,tokens_cache_read from "%s" where id=?' % name,
            (sid,)).fetchone()
        if r:
            print(json.dumps({
                "source_table": name,
                "started_at": iso(r[0]), "ended_at": iso(r[1]),
                "tokens": {"input": r[2], "output": r[3],
                           "reasoning": r[4], "cache_read": r[5]}}))
            break
    else:
        print(json.dumps({"error": "session_not_found", "session_id": sid,
                          "probed_tables": probed, "schema_skipped": skipped}))
except Exception as e:
    print(json.dumps({"error": str(e)}))
EOF
```
