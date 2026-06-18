"""Воронка: смены статусов, история событий, suppression.

Полная реализация — на этапе 4 (Pipeline/CRM). Здесь скелет.
"""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()


@router.get("/statuses")
async def list_statuses() -> dict[str, list[str]]:
    """Список возможных статусов воронки."""
    from app.db.models import LeadStatus

    return {"statuses": [s.value for s in LeadStatus]}
