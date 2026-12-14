#!/usr/bin/env bash
# Restore a database backup made by scripts/backup.sh.  usage: scripts/restore.sh backups/<file>.db
# 1. checks the file (SQLite integrity + the users table) before touching anything,
# 2. takes a safety backup of the current database (aborts if that fails),
# 3. swaps the file in, 4. starts the same backend container again (same image version) and waits until
#    the API answers through nginx;
#    if the backend does not become healthy, the safety backup is put back.
set -euo pipefail
[ -f "${1:-}" ] || { echo "usage: $0 backups/<file>.db"; exit 1; }
file=$(realpath "$1")                 # before cd: paths relative to the caller's directory work
cd "$(dirname "$0")/.."

docker compose exec -T backend true 2>/dev/null || { echo "the backend is not running - start the stack first"; exit 1; }
check='import sqlite3, sys
db = sqlite3.connect("file:/tmp/check.db?mode=ro", uri=True)
assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "integrity check failed"
db.execute("SELECT count(*) FROM users").fetchone()'
docker compose exec -T backend sh -c "cat > /tmp/check.db && python -c '$check'; rc=\$?; rm -f /tmp/check.db; exit \$rc" < "$file" \
  || { echo "$1 is not a valid Coin Creeper database - nothing changed"; exit 1; }

safety=$(scripts/backup.sh) || { echo "safety backup failed - nothing changed"; exit 1; }
echo "safety backup of the current database: $safety"

swap_in() {  # copy as the app user (no root needed); replace atomically, drop the old write-ahead log
  docker compose run --rm --no-deps -T --entrypoint sh backend -c \
    'cat > /data/.restore.db && mv /data/.restore.db /data/coin-creeper.db && rm -f /data/coin-creeper.db-wal /data/coin-creeper.db-shm' < "$1"
}
api_ok() {
  for _ in $(seq 60); do
    docker compose exec -T web wget -qO /dev/null http://127.0.0.1:8080/api/health 2>/dev/null && return 0
    sleep 1
  done
  return 1
}

docker compose stop backend
if swap_in "$file" && docker compose start backend && api_ok; then
  echo "restored $1"
else
  echo "restore failed - putting the safety backup back"
  docker compose stop backend; swap_in "$safety"; docker compose start backend; api_ok || true
  exit 1
fi
