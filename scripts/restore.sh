#!/usr/bin/env bash
# Restore a database backup made by scripts/backup.sh.  usage: scripts/restore.sh backups/<file>.db
# Takes a safety backup of the current database first; the backend is always started again.
set -euo pipefail
cd "$(dirname "$0")/.."
file="${1:-}"
[ -f "$file" ] || { echo "usage: $0 backups/<file>.db"; exit 1; }
[ "$(head -c 15 "$file")" = "SQLite format 3" ] || { echo "$file is not an SQLite database"; exit 1; }

echo "safety backup of the current database: $(scripts/backup.sh)"
docker compose stop backend
# Always bring the backend back and wait until the API answers through nginx again.
back_up() {
  docker compose up -d --wait backend
  for _ in $(seq 30); do
    docker compose exec -T web wget -qO /dev/null http://127.0.0.1:8080/api/health 2>/dev/null && return
    sleep 1
  done
  echo "WARNING: the API does not answer through nginx yet"
}
trap back_up EXIT
# Copy as the app user (no root or extra capabilities needed); replace atomically, drop the old WAL.
docker compose run --rm --no-deps -T --entrypoint sh backend -c \
  'cat > /data/.restore.db && mv /data/.restore.db /data/coin-creeper.db && rm -f /data/coin-creeper.db-wal /data/coin-creeper.db-shm' \
  < "$file"
echo "restored $file"
