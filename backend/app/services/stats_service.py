"""Статистика для дашборда: распределение по статусам и тирам."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import Lead, LeadStatus, OutreachDraft, SuppressionEntry


async def get_stats(session: AsyncSession) -> dict:
    """Сводная статистика для дашборда."""
    # по статусам
    stmt_status = select(Lead.status, func.count(Lead.id)).group_by(Lead.status)
    status_rows = (await session.execute(stmt_status)).all()
    by_status: dict[str, int] = {row[0].value: row[1] for row in status_rows}

    # по тирам (на основе fit_score)
    hot = (
        await session.execute(
            select(func.count(Lead.id)).where(Lead.fit_score >= 60)
        )
    ).scalar_one()
    warm = (
        await session.execute(
            select(func.count(Lead.id)).where(
                Lead.fit_score >= 30,
                Lead.fit_score < 60,
            )
        )
    ).scalar_one()
    cold = (
        await session.execute(
            select(func.count(Lead.id)).where(
                Lead.fit_score < 30,
                Lead.fit_score.is_not(None),
            )
        )
    ).scalar_one()
    unscored = (
        await session.execute(
            select(func.count(Lead.id)).where(Lead.fit_score.is_(None))
        )
    ).scalar_one()

    total = sum(by_status.values())

    # сколько лидов создано сегодня
    now = datetime.now(timezone.utc)
    today_start = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
    today_leads = (
        await session.execute(
            select(func.count(Lead.id)).where(Lead.created_at >= today_start)
        )
    ).scalar_one()

    # черновики сегодня (для лимита контактов)
    today_drafts = (
        await session.execute(
            select(func.count(OutreachDraft.id)).where(
                OutreachDraft.created_at >= today_start
            )
        )
    ).scalar_one()

    # suppression размер
    suppressed = (
        await session.execute(select(func.count(SuppressionEntry.id)))
    ).scalar_one()

    settings = get_settings()

    return {
        "by_status": by_status,
        "by_tier": {"hot": hot, "warm": warm, "cold": cold, "unscored": unscored},
        "total": total,
        "today_leads": today_leads,
        "today_drafts": today_drafts,
        "daily_cap": settings.daily_contact_cap,
        "suppressed": suppressed,
    }
