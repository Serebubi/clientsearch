"""Arq worker — фоновые задачи (аудит сайтов, пересчёт скоринга).

Запускается отдельным контейнером (см. docker-compose service `worker`):
    arq app.jobs.worker.WorkerSettings

Конкретные задачи добавляются на этапах 2 (audit) и 3 (scoring).
Здесь — каркас.
"""

from __future__ import annotations

from arq import cron
from arq.connections import RedisSettings

from app.config import get_settings


async def startup(ctx: dict) -> None:
    """Вызывается один раз при старте worker'а."""
    print("[worker] started")  # noqa: T201


async def shutdown(ctx: dict) -> None:
    print("[worker] stopped")  # noqa: T201


async def placeholder_task(ctx: dict) -> None:
    """Заглушка. Будет заменена на audit/rescore на этапах 2-3."""
    print("[worker] placeholder tick")  # noqa: T201


class WorkerSettings:
    """Конфигурация Arq worker'а."""

    functions = []
    cron_jobs = [
        cron(placeholder_task, hour={0, 12}),  # placeholder
    ]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    max_jobs = 10
    job_timeout = 300
