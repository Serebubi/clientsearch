#!/bin/sh
# Точка входа backend-контейнера.
#
# Запускает миграции Alembic (толерантно к чистой БД и к отсутствию файлов
# миграций), затем стартует uvicorn.
#
# Почему отдельный скрипт, а не inline sh -c:
# - хочется, чтобы сбой миграции НЕ ронял контейнер в loop (в dev удобно
#   зайти и починить вручную), а в прод — отдельный вопрос (см. ниже).
# - логируем результат явно.

set -e

echo "[entrypoint] applying alembic migrations..."
# --sql не нужен; просто upgrade head. Если миграций нет — alembic скажет
# "No 'head' revision found" и выйдет 0 (это нормально для первой загрузки).
alembic upgrade head || {
  echo "[entrypoint] WARNING: alembic upgrade failed; continuing anyway (DB may be empty)"
}

echo "[entrypoint] starting uvicorn..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
