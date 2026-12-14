#!/usr/bin/env bash
# Re-runs every before/after benchmark back to back (same machine, same conditions).
#   legacy = git tag v1.0-legacy, run the way it was run in 2025 (Vite dev server + python server.py)
#   new    = this checkout: uvicorn on the host for backend load (1 and 4 workers),
#            the docker compose stack for the browser benchmarks
# Needs: python venv with bench/requirements.txt (+ playwright chromium), node/npm, docker, ab (apache2-utils).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-python3}
OUT=bench/results
LEGACY=${LEGACY_DIR:-/tmp/coin-creeper-legacy}
pids=(); tmpdirs=()
# every server runs in its own process group (setsid), so killing the group also stops
# child processes (uvicorn workers, node under npm scripts)
start() { setsid "$@" >/dev/null 2>&1 & pids+=($!); }
cleanup() { for p in "${pids[@]}"; do kill -- -"$p" 2>/dev/null || true; done; pids=(); sleep 2; }
trap 'cleanup; rm -rf "${tmpdirs[@]}"' EXIT
wait_http() { for _ in $(seq 60); do curl -sf -o /dev/null "$1" && return; sleep 0.5; done; echo "timeout $1"; exit 1; }
for port in 8000 8001 5173 4173 18081; do
  if ss -ltnH "sport = :$port" | grep -q .; then echo "port $port is busy - stop whatever runs there first"; exit 1; fi
done

# ---------- legacy ----------
[ -d "$LEGACY" ] || git worktree add "$LEGACY" v1.0-legacy
[ "$(git -C "$LEGACY" rev-parse HEAD)" = "$(git rev-parse 'v1.0-legacy^{commit}')" ] || { echo "$LEGACY is not at v1.0-legacy"; exit 1; }
(cd "$LEGACY/frontend" && npm ci --no-audit --no-fund --silent && npx vite build >/dev/null)
start sh -c "cd '$LEGACY/backend' && exec '$PY' server.py"
start sh -c "cd '$LEGACY/frontend' && exec node_modules/.bin/vite --port 5173 --strictPort"
start sh -c "cd '$LEGACY/frontend' && exec node_modules/.bin/vite preview --port 4173 --strictPort"
wait_http http://localhost:5173/login; wait_http http://localhost:4173/login
for _ in $(seq 60); do curl -s -o /dev/null http://127.0.0.1:8000/data && break; sleep 0.5; done   # legacy: 401 = up

"$PY" bench/backend_load.py  http://127.0.0.1:8000 legacy "$OUT/backend-legacy.csv"
"$PY" bench/frontend_bench.py network http://localhost:5173 http://127.0.0.1:8000 legacy "$OUT/network-legacy.json"
"$PY" bench/frontend_bench.py render  http://localhost:4173 http://127.0.0.1:8000 legacy "$OUT/render-legacy.csv"
cleanup

# ---------- new: backend on the host ----------
for w in 1 4; do
  data=$(mktemp -d); tmpdirs+=("$data")
  start sh -c "cd backend && DATA_DIR=$data exec '$PY' -m uvicorn app.main:app --port 8001 --workers $w --log-level warning"
  wait_http http://127.0.0.1:8001/health
  "$PY" bench/backend_load.py http://127.0.0.1:8001 "new ($w worker$([ $w -gt 1 ] && echo s))" "$OUT/backend-new-${w}w.csv"
  cleanup
done

# ---------- new: full stack ----------
export COMPOSE_PROJECT_NAME=coin-creeper-bench PORT=18081
trap 'cleanup; rm -rf "${tmpdirs[@]}"; docker compose down -v >/dev/null 2>&1' EXIT   # also if "up" fails
docker compose up -d --build --wait
"$PY" bench/frontend_bench.py network http://localhost:18081 http://localhost:18081/api new "$OUT/network-new.json"
"$PY" bench/frontend_bench.py render  http://localhost:18081 http://localhost:18081/api new "$OUT/render-new.csv"
echo "done: results in $OUT"
