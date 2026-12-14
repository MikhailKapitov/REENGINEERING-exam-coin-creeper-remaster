#!/usr/bin/env bash
# Smoke test of a running stack (docker compose up).  usage: scripts/smoke.sh [BASE_URL]
set -euo pipefail
BASE="${1:-http://localhost:8080}"
fail() { echo "FAIL: $*"; exit 1; }
ok() { echo "ok   $*"; }

curl -sf "$BASE/" | grep -q '<div id="root">' || fail "index.html"; ok "index.html served"
[ "$(curl -s -o /dev/null -w '%{http_code}' "$BASE/dashboard")" = 200 ] || fail "SPA fallback"; ok "client-side route /dashboard -> index.html"
curl -sf "$BASE/api/health" | grep -q '"ok"' || fail "api health"; ok "backend healthy behind /api"

headers=$(curl -sI "$BASE/")
for h in Content-Security-Policy X-Frame-Options X-Content-Type-Options; do
  grep -qi "^$h:" <<<"$headers" || fail "missing header $h"
done; ok "security headers present"
grep -qi '^cache-control: no-cache' <<<"$headers" || fail "index.html cache policy"
asset=$(curl -s "$BASE/" | grep -oE '/assets/[^"]+\.js' | head -1 || true)
[ -n "$asset" ] || fail "no /assets/*.js referenced by index.html"
curl -sI "$BASE$asset" | grep -qi 'cache-control: .*immutable' || fail "asset cache policy"; ok "caching: index no-cache, assets immutable"

email="smoke-$RANDOM$RANDOM@test.local"
token=$(curl -sf -H 'Content-Type: application/json' -d "{\"email\":\"$email\",\"password\":\"$(printf x%.0s {1..64})\"}" "$BASE/api/register" | sed -E 's/.*"token":"([^"]+)".*/\1/')
[ -n "$token" ] || fail "register"
curl -sf -H "Authorization: Bearer $token" "$BASE/api/data" | grep -q '"transactions"' || fail "data"; ok "register + authenticated GET /api/data"
[ "$(curl -s -o /dev/null -w '%{http_code}' "$BASE/api/data")" = 401 ] || fail "auth required"; ok "unauthenticated request rejected"
echo "SMOKE TEST PASSED ($BASE)"
