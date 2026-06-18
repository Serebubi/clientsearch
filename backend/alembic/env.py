"""Alembic environment (async).

Импортирует метаданные SQLModel, чтобы autogenerate создавал миграции
для всех моделей из app.db.models. URL берётся из настроек приложения.
"""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

# Импортируем настройки и метаданные моделей
from app.config import get_settings
from app.db.models import SQLModel  # noqa: F401  (регистрация таблиц)
from app.db import models as _models  # noqa: F401

config = context.config

# Подменяем URL на актуальный из .env
settings = get_settings()
config.set_main_option("sqlalchemy.url", settings.database_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = SQLModel.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Запуск миграций в async-режиме (нужен asyncpg)."""
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        # подменяем sync-URL на async-URL
        url=_to_async_url(config.get_main_option("sqlalchemy.url")),
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def _to_async_url(url: str | None) -> str:
    if not url:
        return ""
    if url.startswith("postgresql+psycopg://"):
        return url.replace("postgresql+psycopg://", "postgresql+asyncpg://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    return url


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
