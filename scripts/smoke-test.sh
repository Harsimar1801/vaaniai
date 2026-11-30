#!/bin/sh
set -eu
web=${FRONTEND_URL:-http://127.0.0.1:3000}
api=${BACKEND_URL:-http://127.0.0.1:8000}
python_cmd=${PYTHON_BIN:-python3}
get() { curl -fsS --max-time 8 "$1"; }
page=$(get "$web/")
printf '%s' "$page" | grep -Fq '<title>Vaani AI</title>'
asset=$(printf '%s' "$page" | sed -n 's/.*src="\(\/assets\/[^"]*\.js\)".*/\1/p')
test -n "$asset"
curl -fsSI --max-time 8 "$web$asset" | grep -iq 'content-type:.*javascript'
get "$api/health" | "$python_cmd" -c 'import sys,json; assert json.load(sys.stdin)["status"] == "ok"'
for origin in "$api" "$web"; do
    get "$origin/api/v1/status" | "$python_cmd" -c 'import sys,json; s=json.load(sys.stdin); assert all(s[k]=="connected" for k in ("backend","postgres","redis")), s'
done
echo 'PASS: frontend, bundle, backend health, direct and proxied PostgreSQL/Redis status.'
