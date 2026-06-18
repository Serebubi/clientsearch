#!/bin/sh
# ============================================================
# restore-db.sh — восстановление БД из дампа.
#
# Использование:
#   sh scripts/restore-db.sh backups/clientsearch_20260118_030000.dump
#
# ВНИМАНИЕ: перезаписывает текущую БД! Сделайте свежий бэкап перед восстановлением.
# ============================================================

set -e

if [ -z "$1" ]; then
  echo "Использование: sh scripts/restore-db.sh <путь_к_дампу>"
  echo "Пример: sh scripts/restore-db.sh backups/clientsearch_20260118_030000.dump"
  exit 1
fi

DUMP_FILE="$1"

if [ ! -f "$DUMP_FILE" ]; then
  echo "Ошибка: файл дампа не найден: $DUMP_FILE"
  exit 1
fi

echo "[$(date)] restoring from: $DUMP_FILE"
echo "ВНИМАНИЕ: это перезапишет текущую БД. Нажмите Ctrl+C для отмены."
echo "Продолжить через 5 секунд..."
sleep 5

# Восстановление через docker exec (pg_restore внутри контейнера postgres).
# --clean — удаляет существующие объекты перед созданием.
# --if-exists — не падает, если объекта нет.
cat "$DUMP_FILE" | docker compose exec -T postgres pg_restore \
  -U "${POSTGRES_USER:-clientsearch}" \
  -d "${POSTGRES_DB:-clientsearch}" \
  --clean \
  --if-exists \
  --no-owner

echo "[$(date)] restore complete."
