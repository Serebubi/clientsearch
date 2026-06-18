"""Точка входа для Arq worker'а.

Импортируется в docker-compose: `arq app.jobs.worker.WorkerSettings`.
"""

from app.jobs import WorkerSettings

__all__ = ["WorkerSettings"]
