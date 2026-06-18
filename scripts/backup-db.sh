#!/bin/sh
# ============================================================
# backup-db.sh — ежедневный бэкап PostgreSQL для clientsearch.
#
# Создаёт сжатый дамп (custom format) в backups/ с timestamp.
# Хранит последние N=14 бэкапов, старые удаляет.
#
# Запуск вручную:
#   sh scripts/backup-db.sh
#
# Через cron (каждую ночь в 03:00):
#   crontab -e
#   0 3 * * * cd /path/to/clientsearch && sh scripts/backup-db.sh >> backups/cron.log 2>&1
# ============================================================

set -e

# Куда складывать бэкапы (относительно корня проекта)
BACKUP_DIR="backups"
KEEP_COUNT=14

mkdir -p "$BACKUP_DIR"

TIMESTAMP=$(date +%Y%m%d_%H%M%S)
FILENAME="clientsearch_${TIMESTAMP}.dump"
FILEPATH="${BACKUP_DIR}/${FILENAME}"

echo "[$(date)] starting backup -> $FILEPATH"

# Дамп через docker exec (pg_dump внутри контейнера postgres).
# Custom format (-Fc) — сжимается и восстанавливается быстрее plain SQL.
docker compose exec -T postgres pg_dump \
  -U "${POSTGRES_USER:-clientsearch}" \
  -d "${POSTGRES_DB:-clientsearch}" \
  -Fc \
  > "$FILEPATH"

SIZE=$(du -h "$FILEPATH" | cut -f1)
echo "[$(date)] backup done: $FILENAME ($SIZE)"

# Удаляем старые бэкапы, оставляем последние KEEP_COUNT
cd "$BACKUP_DIR"
ls -t clientsearch_*.dump 2>/dev/null | tail -n +$((KEEP_COUNT + 1)) | while read -r old; do
  echo "[$(date)] removing old backup: $old"
  rm -f "$old"
done

echo "[$(date)] backup complete. Kept last $KEEP_COUNT dumps."
