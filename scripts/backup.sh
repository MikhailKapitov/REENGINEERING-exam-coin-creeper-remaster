#!/usr/bin/env bash
# Online backup of the SQLite database from the running stack into ./backups/.
# The file contains password hashes (and the signing key if SECRET_KEY is not set): keep it private.
# Restore with scripts/restore.sh backups/<file>.db
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
mkdir -p backups
name="coin-creeper-$(date +%Y%m%d-%H%M%S-%N).db"   # unique even for two backups in the same second
[ ! -e "backups/$name" ] || { echo "backups/$name already exists"; exit 1; }
tmp="/data/.backup-$$-$RANDOM.db"
trap 'docker compose exec -T backend rm -f "$tmp" >/dev/null 2>&1 || true' EXIT
docker compose exec -T backend python -c "
import sqlite3, sys
src = sqlite3.connect('/data/coin-creeper.db'); dst = sqlite3.connect(sys.argv[1])
src.backup(dst); dst.close()" "$tmp"
docker compose cp "backend:$tmp" "backups/$name" >/dev/null 2>&1
chmod 600 "backups/$name"
echo "backups/$name"
