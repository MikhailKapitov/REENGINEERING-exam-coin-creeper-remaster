#!/usr/bin/env bash
# Restore a database backup made by scripts/backup.sh.  usage: scripts/restore.sh backups/<file>.db
set -euo pipefail
[ -f "${1:-}" ] || { echo "usage: $0 backups/<file>.db"; exit 1; }
docker compose stop backend
docker compose cp "$1" backend:/data/coin-creeper.db
# owned by the unprivileged app user; drop any write-ahead log of the replaced database
docker compose run --rm --no-deps --user root --entrypoint sh backend \
  -c 'chown 10001 /data/coin-creeper.db && rm -f /data/coin-creeper.db-wal /data/coin-creeper.db-shm'
docker compose start backend
echo "restored $1"
