"""Генерация AI-черновиков первого сообщения под канал."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import OutreachRequest, OutreachResponse
from app.db.models import LeadChannel
from app.db.session import get_session
from app.services.outreach_service import OutreachError, generate_outreach, mark_draft_used

router = APIRouter()


@router.post("/draft", response_model=OutreachResponse)
async def generate_draft(
    req: OutreachRequest,
    session: AsyncSession = Depends(get_session),
) -> OutreachResponse:
    """Сгенерировать персонализированный черновик первого сообщения.

    Проверяет suppression и дневной лимит. Не отправляет — только черновик
    для ручного копирования.
    """
    try:
        channel = LeadChannel(req.channel)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"Неизвестный канал: {req.channel}. Доступно: "
            + ", ".join(c.value for c in LeadChannel),
        )

    try:
        draft, content = await generate_outreach(
            session, req.lead_id, channel, req.extra_context
        )
    except OutreachError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return OutreachResponse(
        draft_id=draft.id,
        channel=draft.channel,
        content=content,
        model=draft.model,
    )


@router.post("/draft/{draft_id}/used")
async def mark_used(
    draft_id: int,
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Отметить черновик как использованный (скопирован/отправлен)."""
    draft = await mark_draft_used(session, draft_id)
    if draft is None:
        raise HTTPException(status_code=404, detail="Черновик не найден")
    return {"used_at": draft.used_at.isoformat() if draft.used_at else None}
