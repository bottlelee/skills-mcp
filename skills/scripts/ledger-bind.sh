#!/usr/bin/env bash
# ledger-bind.sh — 為已派發的 run 記 session_bound + state_transition 兩條台賬事件。
#
# speckit-hyperdrive-ledger 技能之持久化資源（附件腳本）。跨项目/跨 agent 共享：
# 一切 project-specific 信息外部化（LEDGER_FILE 必填、無靜默默認）。
#
# 用法:
#   LEDGER_FILE=<path/to/events.jsonl> ledger-bind.sh <run_id> <sessionID> <title> <first_event_id> [stage]
#   例:
#     LEDGER_FILE=specs/005-architecture-context/events.jsonl \
#       ledger-bind.sh r032 ses_d2f9... "r032·impl/T008-probe" e0142
#
# 依賴: opencode CLI（session rename／驗證）、python3（JSON 驗證；LEDGER_PY 可覆寫）。
#
# 輸入契約（run-specific 輸入走 argv；台賬路徑走 LEDGER_FILE）:
#   <run_id>          rNNN（三位數字）
#   <sessionID>       dispatch 返回的會話 id
#   <title>           會話標題（慣例 {run_id}·{stage}；implement 階段另附任務編號）
#   <first_event_id>  eNNNN（四位數字；台賬中下一個未用 id）
#   [stage]           hyperdrive 台賬 14 值 stage 枚舉之一（默認 implement）
#
# 守衛語義:
#   - 格式校驗不過 → exit 3（rNNN／eNNNN／stage 枚舉）
#   - 防重入: first_event_id 已存在 → exit 2，零寫入
#   - 算術: tr 去 e 前綴再 10# 進位（修復 `10#eNNNN` 前綴 bug——兩度復發根因）
#   - 單次 append 寫兩條事件（縮小中斷窗口、防半行污染）
#   - session rename 重試 3 次（對治註冊延遲）；仍 unnamed 如實記 named=false，不阻塞
#   - 寫後全 ledger 全維度驗證（JSON 可解析／id 唯一且合式／stage·type 枚舉）
#
# 加固史:
#   v1 (2027-01-01) — 修復 `10#eNNNN` 前綴算術 bug。
#   v2 (2027-01-01) — 防重入守衛；格式校驗；單次原子 append；rename 重試；寫後驗證。
#   v3 (2027-01-01) — 技能附件通用化: LEDGER_FILE 必填（去硬編碼倉路徑）、LEDGER_PY 可覆寫。
set -euo pipefail

rid="${1:?run_id required (rNNN)}"
sid="${2:?sessionID required}"
title="${3:?title required}"
ebase="${4:?first_event_id required (eNNNN)}"
stage="${5:-implement}"
F="${LEDGER_FILE:?LEDGER_FILE required — 目標台賬（events.jsonl）路徑；跨项目安全、無靜默默認}"
PY="${LEDGER_PY:-python3}"

# --- 輸入格式校驗 ---
if ! printf '%s' "$rid" | grep -qE '^r[0-9]{3}$'; then
  echo "ERROR: run_id 格式非法（須 rNNN）: $rid" >&2; exit 3
fi
if ! printf '%s' "$ebase" | grep -qE '^e[0-9]{4}$'; then
  echo "ERROR: event_id 格式非法（須 eNNNN）: $ebase" >&2; exit 3
fi
case "$stage" in
  specify|boxer-check-specify|clarify|plan|boxer-check-plan|tasks|boxer-check-tasks|implement|boxer-accept|triage|summary|precheck|metrics|retro) ;;
  *) echo "ERROR: stage 不在 14 值枚舉: $stage" >&2; exit 3 ;;
esac

# --- 防重入守卫 ---
if grep -q "\"$ebase\"" "$F"; then
  echo "ERROR: $ebase 已存在於台賬——拒絕寫入（防重入）" >&2
  exit 2
fi

# --- 算術: 安全取整數（去 e 前綴；v1 修復點） ---
n=$((10#$(printf '%s' "$ebase" | tr -cd '0-9')))
e2=$(printf 'e%04d' $((n + 1)))

# --- session 改名＋驗證（重試 3 次，對治註冊延遲） ---
named=false
for attempt in 1 2 3; do
  opencode api session.update --param sessionID="$sid" -d "{\"title\":\"$title\"}" >/dev/null 2>&1 || true
  sleep 1
  T=$(opencode api session.get --param sessionID="$sid" 2>/dev/null | "$PY" -c 'import json,sys; print(json.load(sys.stdin).get("data",{}).get("title",""))' 2>/dev/null || true)
  if [ "$T" = "$title" ]; then named=true; break; fi
done

# --- 單次 append 兩條事件（縮小中斷窗口） ---
ts1=$(date -u +%Y-%m-%dT%H:%M:%SZ)
ts2=$(date -u +%Y-%m-%dT%H:%M:%SZ)
printf '%s\n%s\n' \
  "{\"event_id\":\"$ebase\",\"at\":\"$ts1\",\"run_id\":\"$rid\",\"stage\":\"$stage\",\"type\":\"session_bound\",\"payload\":{\"session_id\":\"$sid\",\"named\":$named,\"title\":\"$title\"}}" \
  "{\"event_id\":\"$e2\",\"at\":\"$ts2\",\"run_id\":\"$rid\",\"stage\":\"$stage\",\"type\":\"state_transition\",\"payload\":{\"from\":\"pending\",\"to\":\"running\",\"trigger\":\"session-bound\"}}" \
  >> "$F"

echo "$rid named=$named ($ebase/$e2)"

# --- 全 ledger 全維度驗證 ---
"$PY" - "$F" <<'EOF'
import json, re, sys
STAGES={"specify","boxer-check-specify","clarify","plan","boxer-check-plan","tasks","boxer-check-tasks","implement","boxer-accept","triage","summary","precheck","metrics","retro"}
TYPES={"run_dispatched","session_bound","state_transition","metrics_backfilled","commit_landed","recovery_scan","ledger_migrated"}
ids=set()
for i,line in enumerate(open(sys.argv[1]),1):
    r=json.loads(line); e=r["event_id"]
    assert re.fullmatch(r"e\d{4}",e) and e not in ids, f"line {i}: bad/dup id {e}"
    ids.add(e)
    assert r.get("run_id") is None or re.fullmatch(r"r\d{3}",r["run_id"]), f"line {i}: bad run_id"
    assert r["stage"] in STAGES and r["type"] in TYPES, f"line {i}: bad enum"
print(f"VERIFY OK: {len(ids)} events")
EOF
