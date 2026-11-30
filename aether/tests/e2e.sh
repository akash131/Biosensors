#!/usr/bin/env bash
# tests/e2e.sh — end-to-end check through the console hand-off path (the product must be running).
# Checks: health, readiness, unauthenticated requests refused, UI served under /apps/<slug>, one real create through the
# owner's API, read-back, audit trail, AI draft (201) or honest 503 ai_unavailable.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
set -a; . "$HERE/deploy/aether.env"; set +a
B="http://127.0.0.1:$GATE_PORT"; SIGN="$HERE/aether/gate/console_sign.py"
pass=0; fail=0
RUN=$(date +%s | tail -c 6); E2E_CREATE_BODY=${E2E_CREATE_BODY//\{\{n\}\}/$RUN}; E2E_MARKER=${E2E_MARKER//\{\{n\}\}/$RUN}
ok() { echo "PASS $1"; pass=$((pass+1)); }
ko() { echo "FAIL $1 :: ${2:-}"; fail=$((fail+1)); }
call() { # METHOD PATH [json-body] -> prints body, sets CODE
  local m=$1 p=$2 d=${3:-}; local -a H; mapfile -t H < <(python3 "$SIGN" "$GATE_SLUG" "$m" "$p")
  local out; if [ -n "$d" ]; then out=$(curl -s -m ${E2E_TIMEOUT:-420} -w '\n%{http_code}' -X "$m" "${H[@]}" -H 'Content-Type: application/json' -H 'Accept: application/json' --data "$d" "$B$p")
  else out=$(curl -s -m ${E2E_TIMEOUT:-420} -w '\n%{http_code}' -X "$m" "${H[@]}" -H 'Accept: application/json' "$B$p"); fi
  CODE=${out##*$'\n'}; BODY=${out%$'\n'*}; }

[ "$(curl -s -o /dev/null -w '%{http_code}' $B/healthz)" = 200 ] && ok healthz || ko healthz
[ "$(curl -s -o /dev/null -w '%{http_code}' $B/readyz)" = 200 ] && ok readyz || ko readyz "$(curl -s $B/readyz)"
c=$(curl -s -o /dev/null -w '%{http_code}' -H 'Accept: application/json' "$B${E2E_LIST_PATH}"); [ "$c" = 401 ] && ok "unauthenticated api refused" || ko "unauthenticated api refused" "$c"
c=$(curl -s -o /dev/null -w '%{http_code}' -H 'Accept: text/html' "$B/"); [ "$c" = 302 ] && ok "unauthenticated page redirects to sign-in" || ko "unauthenticated page redirect" "$c"
mapfile -t H < <(python3 "$SIGN" "$GATE_SLUG" GET /)
html=$(curl -s -m 30 -H 'Accept: text/html' "${H[@]}" "$B/")
mapfile -t H < <(python3 "$SIGN" "$GATE_SLUG" GET "${E2E_UI_PATH:-/workspace/}"); html=$(curl -s -m 30 -H "Accept: text/html" "${H[@]}" "$B${E2E_UI_PATH:-/workspace/}")
grep -q 'var P="/apps/'"$GATE_SLUG"'"' <<<"$html" && grep -q "/apps/$GATE_SLUG/" <<<"$html" && ok "UI served under /apps/$GATE_SLUG" || ko "UI under prefix" "$(head -c 200 <<<"$html")"
call GET /aether/whoami; [ "$CODE" = 200 ] && ok "console hand-off identity" || ko whoami "$CODE $BODY"
call POST "$E2E_CREATE_PATH" "$E2E_CREATE_BODY"
if [[ "$CODE" =~ ^20[01]$ ]]; then ok "create via product API ($E2E_CREATE_PATH -> $CODE)"; CREATED=$BODY; else ko "create $E2E_CREATE_PATH" "$CODE $BODY"; fi
call GET "$E2E_LIST_PATH"; if [ "$CODE" = 200 ] && grep -q "$E2E_MARKER" <<<"$BODY"; then ok "read-back contains new record"; else ko "read-back" "$CODE $(echo "$BODY" | head -c 300)"; fi
if [ -n "${E2E_ENGINE_PATH:-}" ]; then NEWID=$(printf '%s' "${CREATED:-}" | python3 -c 'import sys,json
import os
try: print(json.load(sys.stdin).get(os.environ.get("E2E_ID_KEY","id"),""))
except Exception: print("")'); E2E_ENGINE_BODY=${E2E_ENGINE_BODY:-}; call "${E2E_ENGINE_METHOD:-POST}" "${E2E_ENGINE_PATH//__ID__/$NEWID}" "${E2E_ENGINE_BODY//__ID__/$NEWID}"
  if [[ "$CODE" =~ ^20[01]$ ]] && grep -q "${E2E_ENGINE_EXPECT:-.}" <<<"$BODY"; then ok "engine computes ($E2E_ENGINE_PATH)"; echo "  engine result: $(echo "$BODY" | head -c 300)"; else ko "engine $E2E_ENGINE_PATH" "$CODE $(echo "$BODY" | head -c 300)"; fi; fi
call GET /aether/audit; grep -q "$E2E_CREATE_PATH" <<<"$BODY" && ok "audit trail records the change" || ko audit "$BODY"
E2E_TIMEOUT=420 call POST /aether/ai/draft '{"question":"Summarise the records in this product in two sentences."}'
if [ "$CODE" = 201 ]; then ok "AI draft created (pending review)"; id=$(echo "$BODY" | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')
  call POST "/aether/ai/drafts/$id/approve" '{}'; [ "$CODE" = 200 ] && ok "AI draft approved by a person" || ko approve "$CODE $BODY"
elif [ "$CODE" = 503 ] && grep -q ai_unavailable <<<"$BODY"; then ok "AI unavailable reported honestly (503)"; else ko "ai draft" "$CODE $BODY"; fi
echo "e2e $GATE_SLUG: $pass passed, $fail failed"; [ $fail = 0 ]
