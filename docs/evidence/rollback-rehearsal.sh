#!/usr/bin/env bash
# Rollback rehearsal on the local stack (project coin-creeper, port 8080)
set -uo pipefail
say() { echo; echo "### $(date +%H:%M:%S) $*"; }
say "release 2.0.0: build images with a version tag and deploy"
APP_VERSION=2.0.0 docker compose build -q && APP_VERSION=2.0.0 docker compose up -d --wait 2>&1 | tail -2
scripts/smoke.sh | tail -1
say "a user with data; backup before the next deploy"
TOKEN=$(curl -s -H 'Content-Type: application/json' -d '{"email":"rollback-'$RANDOM'@test.local","password":"pw"}' localhost:8080/api/register | sed -E 's/.*"token":"([^"]+)".*/\1/')
curl -s -o /dev/null -w "save data: HTTP %{http_code}\n" -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"balance":777,"transactions":[],"tags":[]}' localhost:8080/api/data
scripts/backup.sh | tail -1
say "release 2.0.1 (deliberately broken: nginx proxies /api to a wrong port)"
tmp=$(mktemp -d); git archive HEAD frontend | tar -x -C "$tmp"
sed -i 's#proxy_pass http://backend:8000/;#proxy_pass http://backend:9999/;#' "$tmp/frontend/nginx/default.conf"
docker build -q -t coin-creeper-web:2.0.1 "$tmp/frontend" >/dev/null && docker tag coin-creeper-backend:2.0.0 coin-creeper-backend:2.0.1
APP_VERSION=2.0.1 docker compose up -d --no-build --wait 2>&1 | tail -1
docker compose images --format '{{.Repository}}:{{.Tag}}' 2>/dev/null || docker compose images | tail -2
say "smoke test after deploying 2.0.1"
if scripts/smoke.sh; then echo "unexpected: smoke passed"; else echo "=> SMOKE TEST FAILED: roll back"; fi
say "rollback: previous images, no rebuild, same data volume"
APP_VERSION=2.0.0 docker compose up -d --no-build --wait 2>&1 | tail -1
docker compose images --format '{{.Repository}}:{{.Tag}}' 2>/dev/null || docker compose images | tail -2
scripts/smoke.sh | tail -1
curl -s -H "Authorization: Bearer $TOKEN" localhost:8080/api/data; echo "   <- data and session of the user created on 2.0.0"
rm -rf "$tmp"
