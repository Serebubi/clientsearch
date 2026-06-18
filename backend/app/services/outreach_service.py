"""Сервис генерации AI-черновиков первого сообщения под канал.

Этика (встроена архитектурно):
- НЕ отправляет автоматически — только генерирует черновик для копирования.
- Проверяет suppression-реестр перед генерацией.
- Проверяет дневной лимит (soft cap) — если превышен, отказывает.
- Сохраняет все черновики в БД для истории и подсчёта лимита.

Каналы: telegram, whatsapp (короткие сообщения), phone (сценарий звонка),
email (полноценное письмо с темой).
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import Lead, OutreachDraft, SuppressionEntry
from app.db.models import LeadChannel
from app.llm import LLMError, get_llm, has_llm
from app.llm.prompts import outreach_system, outreach_user
from app.services.scoring import compute_fit_score
from app.services.audit_service import get_latest_audit

log = logging.getLogger(__name__)


class OutreachError(Exception):
    """Бизнес-ошибка outreach (suppressed / лимит / нет LLM)."""


def _is_suppressed(lead: Lead) -> bool:
    """Проверить идентификаторы лида на попадание в suppression."""
    # (полная проверка идёт через БД в generate_outreach, здесь — быстрая pre-check)
    return False


async def _check_suppression(session: AsyncSession, lead: Lead) -> list[str]:
    """Вернуть список suppressed-идентификаторов лида (пустой = чист)."""
    candidates = []
    if lead.phone:
        candidates.append(lead.phone)
    if lead.email:
        candidates.append(lead.email)
    if lead.website:
        candidates.append(lead.website)
    candidates.append(f"lead:{lead.id}")

    if not candidates:
        return []

    stmt = select(SuppressionEntry.value).where(SuppressionEntry.value.in_(candidates))
    rows = (await session.execute(stmt)).scalars().all()
    return list(rows)


async def _today_drafts_count(session: AsyncSession) -> int:
    """Сколько черновиков создано сегодня (для лимита)."""
    now = datetime.now(timezone.utc)
    today_start = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
    return (
        await session.execute(
            select(func.count(OutreachDraft.id)).where(
                OutreachDraft.created_at >= today_start
            )
        )
    ).scalar_one()


async def generate_outreach(
    session: AsyncSession,
    lead_id: int,
    channel: LeadChannel,
    extra_context: str | None = None,
) -> tuple[OutreachDraft, str]:
    """Сгенерировать черновик первого сообщения для лида.

    Returns:
        (draft, content) — сохранённый черновик и его текст.

    Raises:
        OutreachError: лид не найден / в suppression / превышен лимит / нет LLM.
    """
    # 1. лид
    lead = (
        await session.execute(select(Lead).where(Lead.id == lead_id))
    ).scalar_one_or_none()
    if lead is None:
        raise OutreachError("Лид не найден")

    # 2. suppression check
    suppressed = await _check_suppression(session, lead)
    if suppressed:
        raise OutreachError(
            f"Лид в suppression-реестре (не беспокоить): {', '.join(suppressed)}"
        )

    # 3. дневной лимит (soft cap)
    settings = get_settings()
    today_count = await _today_drafts_count(session)
    if today_count >= settings.daily_contact_cap:
        raise OutreachError(
            f"Превышен дневной лимит черновиков ({today_count}/{settings.daily_contact_cap}). "
            "Это soft cap для культуры качества над количеством."
        )

    # 4. LLM доступна?
    if not has_llm():
        raise OutreachError(
            "OPENAI_API_KEY не задан в .env — генерация черновиков недоступна"
        )

    # 5. готовим контекст: fit_reason + сигналы
    audit = await get_latest_audit(session, lead_id)
    fit_result = compute_fit_score(lead, audit)
    fit_reason = lead.fit_reason or (
        "; ".join(fit_result.signals) if fit_result.signals else None
    )

    # 6. генерация
    try:
        llm = get_llm()
        content = await llm.complete(
            system=outreach_system(channel.value),
            user=outreach_user(lead, fit_reason, fit_result.signals, extra_context),
            temperature=0.8,
        )
    except LLMError as e:
        raise OutreachError(f"Ошибка LLM при генерации: {e}") from e

    if not content or len(content.strip()) < 10:
        raise OutreachError("LLM вернул пустой или слишком короткий ответ")

    # 7. сохраняем черновик
    draft = OutreachDraft(
        lead_id=lead_id,
        channel=channel,
        content=content.strip(),
        model=llm.model,
    )
    session.add(draft)
    from app.db.models import LeadEvent

    session.add(
        LeadEvent(
            lead_id=lead_id,
            type="draft_generated",
            payload={
                "channel": channel.value,
                "draft_id": None,  # id появится после flush
                "char_count": len(content),
            },
        )
    )
    await session.commit()
    await session.refresh(draft)
    return draft, content.strip()


async def mark_draft_used(session: AsyncSession, draft_id: int) -> OutreachDraft | None:
    """Отметить, что пользователь скопировал/использовал черновик."""
    draft = (
        await session.execute(
            select(OutreachDraft).where(OutreachDraft.id == draft_id)
        )
    ).scalar_one_or_none()
    if draft is None:
        return None
    draft.used_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(draft)
    return draft


async def list_drafts(session: AsyncSession, lead_id: int, limit: int = 20) -> list[OutreachDraft]:
    """История черновиков лида."""
    stmt = (
        select(OutreachDraft)
        .where(OutreachDraft.lead_id == lead_id)
        .order_by(OutreachDraft.created_at.desc())
        .limit(limit)
    )
    return list((await session.execute(stmt)).scalars().all())
