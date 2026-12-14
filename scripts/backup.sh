#!/usr/bin/env bash
# Online backup of the SQLite database from the running stack into ./backups/.
# Restore with scripts/restore.sh backups/<file>.db
set -euo pipefail
mkdir -p backups
name="coin-creeper-$(date +%Y%m%d-%H%M%S).db"
docker compose exec -T backend python -c "
import sqlite3
src = sqlite3.connect('/data/coin-creeper.db'); dst = sqlite3.connect('/data/backup.db')
src.backup(dst); dst.close()"
docker compose cp backend:/data/backup.db "backups/$name"
docker compose exec -T backend rm /data/backup.db
echo "backups/$name"
