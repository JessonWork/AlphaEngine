#!/usr/bin/env bash
# US-1 / T-021：在 **已启动** alphaengine-api 与 api-ts 的前提下，校验 TS 网关与健康/只读路径。
# 依赖：curl；可选 jq（未安装时仅做粗检）。
# 可选：**VERIFY_US1_RUN_HEALTH_CHECK_ALL=1** 时末尾再跑 **scripts/health-check.sh all**
#（与当前 PY_BASE/TS_BASE 对齐，见 docs/operations/HEALTH-RUNBOOK.md）。
# 可选：**VERIFY_US1_RUN_PROM_EXPORT=1** 时末尾用 TS **GET /health** 跑一次
# **scripts/health_export_prom_metrics.py --stdin**（G-04 / M1；须 python3，工作目录为仓根）。
# 可选：**VERIFY_US1_RUN_STRATEGY_BACKTEST_LIST=1** 时经 TS 校验 **GET /v1/strategies**、**GET /v1/backtests**
#（F-04 列表；与 Bearer Key 同 **`verify-us1` 其余步骤**）。
# 可选：**VERIFY_US1_RUN_EXECUTION_INTENTS_LIST=1** 时经 TS 校验 **GET /v1/execution/intents**（F-05 列表）。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ -f .env ]]; then
  set -a
  # shellcheck source=/dev/null
  source .env
  set +a
fi

KEY="${SIGNALX_API_KEY:-}"
TS_BASE="${SIGNALX_TS_URL:-http://127.0.0.1:3000}"
TS_BASE="${TS_BASE%/}"
PY_BASE="${SIGNALX_PYTHON_API_BASE:-http://127.0.0.1:8787}"
PY_BASE="${PY_BASE%/}"

die() {
  echo "verify-us1: $*" >&2
  exit 1
}

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || die "缺少命令：$1"
}

need_cmd curl

if [[ -z "$KEY" ]]; then
  die "请配置 SIGNALX_API_KEY（可写入项目根 .env，勿提交 Git）"
fi

echo "== TS GET $TS_BASE/health"
H_JSON="$(curl -sS "$TS_BASE/health")" || die "无法连接 TS（$TS_BASE）。请先启动：cd services/api-ts && npm run dev"
if echo "$H_JSON" | grep -q '"ok"[[:space:]]*:[[:space:]]*true'; then
  echo "   ok: true ✓"
else
  die "health 未返回 ok:true — $H_JSON"
fi
if echo "$H_JSON" | grep -q '"gateway_ok"[[:space:]]*:[[:space:]]*true'; then
  echo "   gateway_ok: true ✓"
else
  die "health 缺少 gateway_ok:true — $H_JSON"
fi
if echo "$H_JSON" | grep -q "python_api_base"; then
  echo "   python_api_base 字段 ✓"
else
  die "health 缺少 python_api_base"
fi
if echo "$H_JSON" | grep -q '"python_health"'; then
  echo "   python_health 字段 ✓"
else
  die "health 缺少 python_health（须 Python API 已启动并成功合并）— $H_JSON"
fi

echo "== TS GET $TS_BASE/v1/announcements?limit=1"
AN_CODE="$(curl -sS -o /tmp/alphaengine-us1-an.json -w "%{http_code}" \
  -H "X-API-Key: $KEY" \
  "$TS_BASE/v1/announcements?limit=1")"
if [[ "$AN_CODE" != "200" ]]; then
  die "经 TS 拉取 announcements 非 200（$AN_CODE）— $(cat /tmp/alphaengine-us1-an.json)"
fi
if ! grep -q '"schema_version"' /tmp/alphaengine-us1-an.json; then
  die "TS 响应 JSON 缺少 schema_version — $(head -c 400 /tmp/alphaengine-us1-an.json)"
fi
echo "   schema_version ✓"

echo "== TS GET announcements 无效 Key → 401（A-1.3 / A-5.2）"
BAD_CODE="$(curl -sS -o /tmp/alphaengine-us1-bad.json -w "%{http_code}" \
  -H "X-API-Key: __invalid_key_for_verify_us1__" \
  "$TS_BASE/v1/announcements?limit=1")"
if [[ "$BAD_CODE" != "401" ]]; then
  die "无效 Key 应返回 401，实际 HTTP $BAD_CODE — $(head -c 200 /tmp/alphaengine-us1-bad.json)"
fi
echo "   401 ✓"

echo "== TS GET $TS_BASE/v1/signals?limit=1&feed=all"
SIG_CODE="$(curl -sS -o /tmp/alphaengine-us1-sig.json -w "%{http_code}" \
  -H "X-API-Key: $KEY" \
  "$TS_BASE/v1/signals?limit=1&feed=all")"
if [[ "$SIG_CODE" != "200" ]]; then
  die "经 TS 拉取 /v1/signals 非 200（$SIG_CODE）— $(cat /tmp/alphaengine-us1-sig.json)"
fi
if ! grep -q '"schema_version"' /tmp/alphaengine-us1-sig.json; then
  die "signals 响应缺少 schema_version — $(head -c 400 /tmp/alphaengine-us1-sig.json)"
fi
echo "   schema_version ✓"

echo "== TS /v1/signals：UnifiedSignalItem 含 valid_to（有列表项时）"
if command -v python3 >/dev/null 2>&1; then
  VT_OUT="$(python3 <<'PY'
import json
import sys

with open("/tmp/alphaengine-us1-sig.json", encoding="utf-8") as f:
    d = json.load(f)
items = d.get("items") or []
if not items:
    print("SKIP_EMPTY")
    sys.exit(0)
first = items[0]
if "valid_to" not in first:
    sys.stderr.write("items[0] 缺少键 valid_to\n")
    sys.exit(1)
st = (first.get("surface_type") or "").lower()
if st == "flow" and not first.get("valid_to"):
    sys.stderr.write("listing_flow 条应有非空 valid_to（valid_from+24h）\n")
    sys.exit(1)
print("OK")
sys.exit(0)
PY
)" || die "signals 契约 valid_to 校验失败 — $(head -c 600 /tmp/alphaengine-us1-sig.json)"
  case "${VT_OUT}" in
    SKIP_EMPTY) echo "   跳过（items 为空）" ;;
    OK) echo "   valid_to 键 + flow 规则 ✓" ;;
    *) die "valid_to 校验未知输出: ${VT_OUT}" ;;
  esac
else
  echo "   跳过 valid_to（无 python3）"
fi

echo "== TS GET /v1/signals?signal_id=…（与列表首条 ULID 对照，有数据时）"
if command -v python3 >/dev/null 2>&1; then
  ULID="$(python3 <<'PY'
import json
with open("/tmp/alphaengine-us1-sig.json", encoding="utf-8") as f:
    d = json.load(f)
items = d.get("items") or []
if not items:
    print("", end="")
else:
    print(str(items[0].get("signal_id") or ""), end="")
PY
)"
  if [[ -n "$ULID" ]]; then
    ID_CODE="$(curl -sS -o /tmp/alphaengine-us1-sig1.json -w "%{http_code}" \
      -H "X-API-Key: $KEY" \
      "${TS_BASE}/v1/signals?signal_id=${ULID}")"
    if [[ "$ID_CODE" != "200" ]]; then
      die "经 TS 按 signal_id 拉单条非 200（$ID_CODE）— $(cat /tmp/alphaengine-us1-sig1.json)"
    fi
    if ! grep -q "\"signal_id\"" /tmp/alphaengine-us1-sig1.json || ! grep -q '"item"' /tmp/alphaengine-us1-sig1.json; then
      die "signal_id 单条响应异常 — $(head -c 400 /tmp/alphaengine-us1-sig1.json)"
    fi
    echo "   item + signal_id ✓"
  else
    echo "   跳过（items 为空）"
  fi
else
  echo "   跳过（无 python3）"
fi

echo "== TS POST $TS_BASE/v1/harness/verification-traces（H-2 透传烟测 · replay + payload 规范）"
HBODY='{"trace_kind":"replay","feature_manifest_hash":"abcdabcdabcdabcdabcdabcdabcdabcd","strategy_id":"verify_us1","strategy_version":1,"input_ref":"verify-us1:fixture","case_version":"1","payload":{"smoke":true}}'
HB_CODE="$(curl -sS -o /tmp/alphaengine-us1-hb.json -w "%{http_code}" \
  -X POST \
  -H "X-API-Key: $KEY" \
  -H "Content-Type: application/json" \
  -d "$HBODY" \
  "$TS_BASE/v1/harness/verification-traces")"
if [[ "$HB_CODE" != "200" ]]; then
  die "经 TS POST harness 留痕非 200（$HB_CODE）— $(cat /tmp/alphaengine-us1-hb.json)"
fi
if ! grep -q '"trace_id"' /tmp/alphaengine-us1-hb.json || ! grep -q '"schema_version"' /tmp/alphaengine-us1-hb.json; then
  die "harness 响应异常 — $(head -c 500 /tmp/alphaengine-us1-hb.json)"
fi
if ! grep -q 'verify-us1:fixture' /tmp/alphaengine-us1-hb.json; then
  die "harness 响应未回显 payload.input_ref — $(head -c 500 /tmp/alphaengine-us1-hb.json)"
fi
echo "   trace_id + schema_version + input_ref ✓"

SCN_SIM="$ROOT/harness/assurance/scenarios/examples/simulation_trace_create.full.json"
SCN_RC="$ROOT/harness/assurance/scenarios/examples/risk_check_trace_create.full.json"
[[ -f "$SCN_SIM" ]] || die "缺少场景文件 $SCN_SIM（G-03 场景库）"
[[ -f "$SCN_RC" ]] || die "缺少场景文件 $SCN_RC（G-03 场景库）"

echo "== TS POST $TS_BASE/v1/harness/verification-traces（simulation · 场景库 full JSON）"
SIM_CODE="$(curl -sS -o /tmp/alphaengine-us1-hb-sim.json -w "%{http_code}" \
  -X POST \
  -H "X-API-Key: $KEY" \
  -H "Content-Type: application/json" \
  --data-binary "@$SCN_SIM" \
  "$TS_BASE/v1/harness/verification-traces")"
if [[ "$SIM_CODE" != "200" ]]; then
  die "经 TS POST harness(simulation) 非 200（$SIM_CODE）— $(cat /tmp/alphaengine-us1-hb-sim.json)"
fi
if ! grep -q '"trace_kind"[[:space:]]*:[[:space:]]*"simulation"' /tmp/alphaengine-us1-hb-sim.json; then
  die "simulation 烟测响应缺少 trace_kind:simulation — $(head -c 400 /tmp/alphaengine-us1-hb-sim.json)"
fi
if ! grep -q 'simulation_listing_flow.min.json' /tmp/alphaengine-us1-hb-sim.json; then
  die "simulation 烟测未回显场景 input_ref — $(head -c 400 /tmp/alphaengine-us1-hb-sim.json)"
fi
echo "   trace_kind simulation + input_ref ✓"

echo "== TS POST $TS_BASE/v1/harness/verification-traces（risk_check · 场景库 full JSON）"
RC_CODE="$(curl -sS -o /tmp/alphaengine-us1-hb-rc.json -w "%{http_code}" \
  -X POST \
  -H "X-API-Key: $KEY" \
  -H "Content-Type: application/json" \
  --data-binary "@$SCN_RC" \
  "$TS_BASE/v1/harness/verification-traces")"
if [[ "$RC_CODE" != "200" ]]; then
  die "经 TS POST harness(risk_check) 非 200（$RC_CODE）— $(cat /tmp/alphaengine-us1-hb-rc.json)"
fi
if ! grep -q '"trace_kind"[[:space:]]*:[[:space:]]*"risk_check"' /tmp/alphaengine-us1-hb-rc.json; then
  die "risk_check 烟测响应缺少 trace_kind — $(head -c 400 /tmp/alphaengine-us1-hb-rc.json)"
fi
if ! grep -q 'spread_ok' /tmp/alphaengine-us1-hb-rc.json; then
  die "risk_check 烟测未回显 checks — $(head -c 400 /tmp/alphaengine-us1-hb-rc.json)"
fi
echo "   trace_kind risk_check + payload.checks ✓"

echo "== TS GET $TS_BASE/v1/harness/verification-traces?limit=3"
HL_CODE="$(curl -sS -o /tmp/alphaengine-us1-hl.json -w "%{http_code}" \
  -H "X-API-Key: $KEY" \
  "$TS_BASE/v1/harness/verification-traces?limit=3")"
if [[ "$HL_CODE" != "200" ]]; then
  die "经 TS GET harness 列表非 200（$HL_CODE）— $(cat /tmp/alphaengine-us1-hl.json)"
fi
if ! grep -q '"items"' /tmp/alphaengine-us1-hl.json; then
  die "harness 列表缺少 items — $(head -c 400 /tmp/alphaengine-us1-hl.json)"
fi
echo "   items ✓"

echo "== TS POST $TS_BASE/agent/invoke（search_signals stub）"
AG_BODY='{"mode":"stub","tool":"search_signals","arguments":{"limit":2,"feed":"all"}}'
AG_CODE="$(curl -sS -o /tmp/alphaengine-us1-ag.json -w "%{http_code}" \
  -X POST \
  -H "X-API-Key: $KEY" \
  -H "Content-Type: application/json" \
  -d "$AG_BODY" \
  "$TS_BASE/agent/invoke")"
if [[ "$AG_CODE" != "200" ]]; then
  die "POST /agent/invoke 非 200（$AG_CODE）— $(cat /tmp/alphaengine-us1-ag.json)"
fi
if ! grep -q '"route"' /tmp/alphaengine-us1-ag.json || ! grep -q 'tool:search_signals' /tmp/alphaengine-us1-ag.json; then
  die "agent 响应缺少 route/tool — $(head -c 500 /tmp/alphaengine-us1-ag.json)"
fi
if ! grep -q '"audit"' /tmp/alphaengine-us1-ag.json || ! grep -q 'agent_turn_id' /tmp/alphaengine-us1-ag.json; then
  die "agent 响应缺少 audit.agent_turn_id（G-06）— $(head -c 500 /tmp/alphaengine-us1-ag.json)"
fi
echo "   route + tool_results + audit ✓"

echo "== TS POST $TS_BASE/agent/invoke（list_feature_definitions）"
FE_BODY='{"mode":"stub","tool":"list_feature_definitions","arguments":{}}'
FE_CODE="$(curl -sS -o /tmp/alphaengine-us1-fe.json -w "%{http_code}" \
  -X POST \
  -H "X-API-Key: $KEY" \
  -H "Content-Type: application/json" \
  -d "$FE_BODY" \
  "$TS_BASE/agent/invoke")"
if [[ "$FE_CODE" != "200" ]]; then
  die "POST /agent/invoke list_feature_definitions 非 200（$FE_CODE）— $(cat /tmp/alphaengine-us1-fe.json)"
fi
if ! grep -q 'tool:list_feature_definitions' /tmp/alphaengine-us1-fe.json \
  || ! grep -q 'feature_manifest_hash' /tmp/alphaengine-us1-fe.json; then
  die "feature 工具响应异常 — $(head -c 500 /tmp/alphaengine-us1-fe.json)"
fi
if ! grep -q 'agent_turn_id' /tmp/alphaengine-us1-fe.json; then
  die "agent 响应缺少 audit — $(head -c 500 /tmp/alphaengine-us1-fe.json)"
fi
echo "   list_feature_definitions ✓"

echo "== TS POST /agent/invoke 无效 Key → 401"
AG_BAD="$(curl -sS -o /tmp/alphaengine-us1-agbad.json -w "%{http_code}" \
  -X POST \
  -H "X-API-Key: __invalid_key_for_verify_us1__" \
  -H "Content-Type: application/json" \
  -d "$AG_BODY" \
  "$TS_BASE/agent/invoke")"
if [[ "$AG_BAD" != "401" ]]; then
  die "Agent 无效 Key 应 401，实际 $AG_BAD — $(head -c 200 /tmp/alphaengine-us1-agbad.json)"
fi
echo "   401 ✓"

if [[ -n "${SIGNALX_TS_BROWSER_GATE_PASSWORD:-}" ]]; then
  if command -v python3 >/dev/null 2>&1; then
    echo "== TS BFF：POST /auth/session + GET /v1/announcements（仅 Cookie，无 X-API-Key）"
    COOKIE_JAR="$(mktemp)"
    BFF_JSON="$(
      SIGNALX_TS_BROWSER_GATE_PASSWORD="$SIGNALX_TS_BROWSER_GATE_PASSWORD" \
        python3 -c 'import json,os; print(json.dumps({"password": os.environ["SIGNALX_TS_BROWSER_GATE_PASSWORD"]}))'
    )"
    BFF_LOGIN="$(curl -sS -c "$COOKIE_JAR" -o /tmp/alphaengine-us1-bff-login.json -w "%{http_code}" \
      -X POST \
      -H "Content-Type: application/json" \
      -d "$BFF_JSON" \
      "$TS_BASE/auth/session")"
    if [[ "$BFF_LOGIN" != "200" ]]; then
      rm -f "$COOKIE_JAR"
      die "BFF 登录非 200（$BFF_LOGIN）— $(cat /tmp/alphaengine-us1-bff-login.json)"
    fi
    BFF_AN="$(curl -sS -b "$COOKIE_JAR" -o /tmp/alphaengine-us1-bff-an.json -w "%{http_code}" \
      "$TS_BASE/v1/announcements?limit=1")"
    rm -f "$COOKIE_JAR"
    if [[ "$BFF_AN" != "200" ]]; then
      die "BFF Cookie 请求 announcements 非 200（$BFF_AN）— $(cat /tmp/alphaengine-us1-bff-an.json)"
    fi
    if ! grep -q '"schema_version"' /tmp/alphaengine-us1-bff-an.json; then
      die "BFF 响应缺 schema_version — $(head -c 400 /tmp/alphaengine-us1-bff-an.json)"
    fi
    echo "   Cookie 注入上游 ✓"
  else
    echo "== TS BFF（跳过：已设 SIGNALX_TS_BROWSER_GATE_PASSWORD 但无 python3，无法安全构造 JSON）"
  fi
else
  echo "== TS BFF（跳过：未设 SIGNALX_TS_BROWSER_GATE_PASSWORD）"
fi

echo "== Python 直连对照 $PY_BASE/v1/announcements?limit=1"
PY_CODE="$(curl -sS -o /tmp/alphaengine-us1-py.json -w "%{http_code}" \
  -H "X-API-Key: $KEY" \
  "$PY_BASE/v1/announcements?limit=1")" || true
if [[ "$PY_CODE" == "200" ]]; then
  if ! grep -q '"schema_version"' /tmp/alphaengine-us1-py.json; then
    die "Python 响应缺少 schema_version"
  fi
  echo "   Python 200 + schema_version ✓"
else
  echo "   跳过对照（Python 不可达 HTTP $PY_CODE）；仅确认 TS 路径可用"
fi

if [[ "${VERIFY_US1_RUN_HEALTH_CHECK_ALL:-}" =~ ^(1|true|yes|on)$ ]]; then
  echo "== scripts/health-check.sh all（VERIFY_US1_RUN_HEALTH_CHECK_ALL=1）"
  SIGNALX_PYTHON_API_BASE="$PY_BASE" SIGNALX_TS_URL="$TS_BASE" \
    bash "$ROOT/scripts/health-check.sh" all \
    || die "health-check.sh all 失败"
  echo "   health-check all ✓"
fi

if [[ "${VERIFY_US1_RUN_PROM_EXPORT:-}" =~ ^(1|true|yes|on)$ ]]; then
  echo "== G-04：health_export_prom_metrics.py（VERIFY_US1_RUN_PROM_EXPORT=1）"
  need_cmd python3
  PROM_OUT="/tmp/alphaengine-us1-prom.metrics"
  H_FOR_PROM="$(curl -sS "$TS_BASE/health")" || die "无法拉取 TS /health（prom 导出前置）"
  if ! echo "$H_FOR_PROM" | grep -q '"gateway_ok"'; then
    die "TS /health 响应异常（缺 gateway_ok），跳过 prom 导出"
  fi
  ( cd "$ROOT" && echo "$H_FOR_PROM" | python3 -m scripts.health_export_prom_metrics --stdin >"$PROM_OUT" ) \
    || die "python3 -m scripts.health_export_prom_metrics --stdin 失败"
  if ! grep -q '^alphaengine_health_ts_stack_ok ' "$PROM_OUT"; then
    die "Prom 导出缺 alphaengine_health_ts_stack_ok 行 — $(head -c 400 "$PROM_OUT")"
  fi
  if ! grep -q '^alphaengine_health_python_db_ok ' "$PROM_OUT"; then
    die "Prom 导出缺 alphaengine_health_python_db_ok 行 — $(head -c 200 "$PROM_OUT")"
  fi
  _ln="$(wc -l <"$PROM_OUT" | tr -d ' ')"
  rm -f "$PROM_OUT"
  echo "   prom export ✓（${_ln} lines）"
fi

if [[ "${VERIFY_US1_RUN_STRATEGY_BACKTEST_LIST:-}" =~ ^(1|true|yes|on)$ ]]; then
  echo "== F-04：GET /v1/strategies + /v1/backtests（VERIFY_US1_RUN_STRATEGY_BACKTEST_LIST=1）"
  ST_CODE="$(curl -sS -o /tmp/alphaengine-us1-st.json -w "%{http_code}" \
    -H "Authorization: Bearer $KEY" \
    "$TS_BASE/v1/strategies?limit=5")"
  if [[ "$ST_CODE" != "200" ]]; then
    die "GET /v1/strategies 非 200（$ST_CODE）— $(head -c 500 /tmp/alphaengine-us1-st.json)"
  fi
  if ! grep -q '"schema_version"' /tmp/alphaengine-us1-st.json; then
    die "strategies 响应缺 schema_version — $(head -c 400 /tmp/alphaengine-us1-st.json)"
  fi
  if ! grep -q '"items"' /tmp/alphaengine-us1-st.json; then
    die "strategies 响应缺 items"
  fi
  BT_CODE="$(curl -sS -o /tmp/alphaengine-us1-bt.json -w "%{http_code}" \
    -H "Authorization: Bearer $KEY" \
    "$TS_BASE/v1/backtests?limit=5")"
  if [[ "$BT_CODE" != "200" ]]; then
    die "GET /v1/backtests 非 200（$BT_CODE）— $(head -c 500 /tmp/alphaengine-us1-bt.json)"
  fi
  if ! grep -q '"schema_version"' /tmp/alphaengine-us1-bt.json; then
    die "backtests 列表响应缺 schema_version"
  fi
  if ! grep -q '"items"' /tmp/alphaengine-us1-bt.json; then
    die "backtests 列表响应缺 items"
  fi
  echo "   strategies + backtests list ✓"
fi

if [[ "${VERIFY_US1_RUN_EXECUTION_INTENTS_LIST:-}" =~ ^(1|true|yes|on)$ ]]; then
  echo "== F-05：GET /v1/execution/intents（VERIFY_US1_RUN_EXECUTION_INTENTS_LIST=1）"
  EI_CODE="$(curl -sS -o /tmp/alphaengine-us1-ei.json -w "%{http_code}" \
    -H "Authorization: Bearer $KEY" \
    "$TS_BASE/v1/execution/intents?limit=5")"
  if [[ "$EI_CODE" != "200" ]]; then
    die "GET /v1/execution/intents 非 200（$EI_CODE）— $(head -c 500 /tmp/alphaengine-us1-ei.json)"
  fi
  if ! grep -q '"schema_version"' /tmp/alphaengine-us1-ei.json; then
    die "execution intents 列表缺 schema_version"
  fi
  if ! grep -q '"items"' /tmp/alphaengine-us1-ei.json; then
    die "execution intents 列表缺 items"
  fi
  echo "   execution intents list ✓"
fi

echo ""
echo "verify-us1: 全部通过（TS 网关 + /v1/announcements + /v1/signals[+valid_to] + /v1/harness（replay+simulation+risk_check）+ /agent/invoke×2 + 401 对照 + 可选 BFF Cookie + 可选 health-check all + 可选 prom 导出 + 可选 F-04 策略/回测列表 + 可选 F-05 INTENT 列表）"
