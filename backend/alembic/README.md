# Alembic migrations — clientsearch

Миграции схемы БД. Конфигурация async (asyncpg), URL берётся из `.env` (переменная
`DATABASE_URL`), nothing is hardcoded.

## Создание миграции

Из `backend/`:

```bash
# Установить зависимости (если не через Docker):
pip install -e .

# Создать автоген-миграцию по моделям SQLModel:
alembic revision --autogenerate -m "init schema"

# Применить:
alembic upgrade head

# Откатить последнюю:
alembic downgrade -1
```

## В Docker

`docker-compose.yml` уже запускает `alembic upgrade head` перед стартом uvicorn.
Достаточно один раз сгенерировать первую миграцию (см. выше) — она применится
автоматически при `docker compose up`.

## Заметки

- `compare_type=True` включён, чтобы Alembic замечал изменения типов колонок.
- JSONB-поля (`social_links`, `payload`) материализуются как JSON в SQLite (тесты)
  и как JSONB в PostgreSQL (прод).
