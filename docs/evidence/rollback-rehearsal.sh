#!/usr/bin/env bash
# Release / rollback / restore rehearsal on the local stack (compose project coin-creeper, port 8080).
# usage: docs/evidence/rollback-rehearsal.sh | tee docs/evidence/rollback-rehearsal.log
set -uo pipefail
cd "$(dirname "$0")/../.."
BASE=http://localhost:8080
say() { echo; echo "### $(date +%H:%M:%S) $*"; }
data() { curl -s -H "Authorization: Bearer $TOKEN" "$BASE/api/data"; echo; }
save() { curl -s -o /dev/null -w "save balance=$1: HTTP %{http_code}\n" -H "Authorization: Bearer $TOKEN" \
           -H 'Content-Type: application/json' -d "{\"balance\":$1,\"transactions\":[],\"tags\":[]}" "$BASE/api/data"; }

say "release 2.0.0: build images with a version tag and deploy"
APP_VERSION=2.0.0 docker compose build -q && APP_VERSION=2.0.0 docker compose up -d --wait 2>&1 | tail -2
scripts/smoke.sh | tail -1

say "a user with data"
TOKEN=$(curl -s -H 'Content-Type: application/json' -d "{\"email\":\"rehearsal-$RANDOM@test.local\",\"password\":\"pw\"}" \
        "$BASE/api/register" | sed -E 's/.*"token":"([^"]+)".*/\1/')
save 777

say "backend restart, then a full 'docker compose down' + 'up': data and login must survive"
docker compose restart backend >/dev/null 2>&1; APP_VERSION=2.0.0 docker compose up -d --wait >/dev/null 2>&1
echo "after restart:   $(data)"
APP_VERSION=2.0.0 docker compose down >/dev/null 2>&1; APP_VERSION=2.0.0 docker compose up -d --wait >/dev/null 2>&1
echo "after down + up: $(data)"

say "backup before the next deploy"
BACKUP=$(scripts/backup.sh); echo "$BACKUP"

say "release 2.0.1 (deliberately broken: nginx proxies /api to a wrong port)"
tmp=$(mktemp -d); git archive HEAD frontend | tar -x -C "$tmp"
sed -i 's#set $backend http://backend:8000;#set $backend http://backend:9999;#' "$tmp/frontend/nginx/default.conf"
docker build -q -t coin-creeper-web:2.0.1 "$tmp/frontend" >/dev/null && docker tag coin-creeper-backend:2.0.0 coin-creeper-backend:2.0.1
rm -rf "$tmp"
APP_VERSION=2.0.1 docker compose up -d --no-build --wait 2>&1 | tail -1
docker compose ps --format '{{.Service}}: {{.Image}} ({{.Status}})'

say "smoke test after deploying 2.0.1"
if scripts/smoke.sh; then echo "unexpected: smoke test passed"; else echo "=> SMOKE TEST FAILED: roll back"; fi

say "rollback: previous images, no rebuild, same data volume"
start=$(date +%s.%N)
APP_VERSION=2.0.0 docker compose up -d --no-build --wait 2>&1 | tail -1
echo "rollback took $(python3 -c "print(round($(date +%s.%N) - $start, 1))") s"
docker compose ps --format '{{.Service}}: {{.Image}} ({{.Status}})'
scripts/smoke.sh | tail -1
echo "data after rollback: $(data)"

say "a data problem (simulated: wrong data saved), fixed by restoring the backup"
save -1
echo "damaged:  $(data)"
scripts/restore.sh "$BACKUP" 2>&1 | grep -E "safety|restored"
echo "restored: $(data)"

docker rmi coin-creeper-web:2.0.1 coin-creeper-backend:2.0.1 >/dev/null 2>&1
say "done"
