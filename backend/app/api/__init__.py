"""Агрегатор API-роутеров.

Каждый модуль здесь — отдельный домен: leads, search, outreach, pipeline.
Подключается в app/main.py под префиксом /api.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api import leads, outreach, pipeline, search

api_router = APIRouter()
api_router.include_router(leads.router, prefix="/leads", tags=["leads"])
api_router.include_router(search.router, prefix="/search", tags=["search"])
api_router.include_router(outreach.router, prefix="/outreach", tags=["outreach"])
api_router.include_router(pipeline.router, prefix="/pipeline", tags=["pipeline"])
