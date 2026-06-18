"""Сервис работы с лидами: добавление, список, обновление, история событий.

Граница между API-роутерами и БД. Здесь же — защита от дублей (по external_id +
source) и запись lead_events для аудита.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Text, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Lead, LeadEvent, LeadSource, LeadStatus
from app.services.places.base import PlaceResult

log = logging.getLogger(__name__)


async def add_lead_from_place(
    session: AsyncSession,
    place: PlaceResult,
    status: LeadStatus = LeadStatus.FOUND,
) -> tuple[Lead, bool]:
    """Добавить лида из PlaceResult. Возвращает (lead, created).

    Если лид с таким (source, external_id) уже есть — возвращаем существующий,
    не дублируем (created=False).
    """
    existing = None
    if place.external_id:
        stmt = select(Lead).where(
            Lead.source == place.source,
            Lead.external_id == place.external_id,
        )
        existing = (await session.execute(stmt)).scalar_one_or_none()

    if existing:
        return existing, False

    lead = Lead(
        source=LeadSource(place.source) if place.source in [s.value for s in LeadSource] else LeadSource.MANUAL,
        external_id=place.external_id,
        name=place.name,
        niche=place.niche,
        city=place.city,
        address=place.address,
        phone=place.phone,
        email=place.email,
        website=place.website,
        social_links=place.social_links or {},
        rating=place.rating,
        reviews_count=place.reviews_count,
        description=place.description,
        status=status,
    )
    session.add(lead)
    await session.flush()  # получаем lead.id

    # событие создания
    session.add(
        LeadEvent(
            lead_id=lead.id,
            type="created",
            payload={"source": place.source, "external_id": place.external_id},
        )
    )
    await session.commit()
    await session.refresh(lead)
    return lead, True


async def list_leads(
    session: AsyncSession,
    *,
    status: LeadStatus | None = None,
    city: str | None = None,
    niche: str | None = None,
    has_website: bool | None = None,
    has_contact: bool | None = None,
    min_score: int | None = None,
    exclude_suppressed: bool = False,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[Lead], int]:
    """Список лидов с фильтрами. Возвращает (items, total_count).

    has_contact=True  — только лиды с хотя бы одним контактом (phone/email/social_links)
    exclude_suppressed=True — исключить лидов, попавших в suppression-реестр
    """
    stmt = select(Lead)
    count_stmt = select(func.count(Lead.id))

    if status is not None:
        stmt = stmt.where(Lead.status == status)
        count_stmt = count_stmt.where(Lead.status == status)
    if city:
        stmt = stmt.where(Lead.city.ilike(f"%{city}%"))
        count_stmt = count_stmt.where(Lead.city.ilike(f"%{city}%"))
    if niche:
        stmt = stmt.where(Lead.niche.ilike(f"%{niche}%"))
        count_stmt = count_stmt.where(Lead.niche.ilike(f"%{niche}%"))
    if has_website is True:
        stmt = stmt.where(Lead.website.is_not(None))
        count_stmt = count_stmt.where(Lead.website.is_not(None))
    if has_website is False:
        stmt = stmt.where(Lead.website.is_(None))
        count_stmt = count_stmt.where(Lead.website.is_(None))
    if min_score is not None:
        stmt = stmt.where(Lead.fit_score >= min_score)
        count_stmt = count_stmt.where(Lead.fit_score >= min_score)
    if has_contact is True:
        # хотя бы один из контактов заполнен
        contact_cond = (
            Lead.phone.is_not(None)
            | Lead.email.is_not(None)
            | (cast(Lead.social_links, Text) != "{}")
        )
        stmt = stmt.where(contact_cond)
        count_stmt = count_stmt.where(contact_cond)

    # исключить suppressed: лиды, у которых есть запись lead:{id} в suppression
    if exclude_suppressed:
        from app.db.models import SuppressionEntry

        suppressed_ids_subq = (
            select(SuppressionEntry.lead_id)
            .where(SuppressionEntry.lead_id.is_not(None))
            .distinct()
            .scalar_subquery()
        )
        stmt = stmt.where(~Lead.id.in_(suppressed_ids_subq))
        count_stmt = count_stmt.where(~Lead.id.in_(suppressed_ids_subq))

    total = (await session.execute(count_stmt)).scalar_one()
    stmt = stmt.order_by(Lead.fit_score.desc().nullslast(), Lead.created_at.desc()).limit(limit).offset(offset)
    items = list((await session.execute(stmt)).scalars().all())
    return items, total


async def get_lead(session: AsyncSession, lead_id: int) -> Lead | None:
    return (await session.execute(select(Lead).where(Lead.id == lead_id))).scalar_one_or_none()


async def update_lead_status(
    session: AsyncSession,
    lead_id: int,
    new_status: LeadStatus,
    note: str | None = None,
) -> Lead | None:
    lead = await get_lead(session, lead_id)
    if lead is None:
        return None
    old_status = lead.status
    lead.status = new_status
    lead.updated_at = datetime.now(timezone.utc)
    payload: dict[str, Any] = {"from": old_status.value, "to": new_status.value}
    if note:
        payload["note"] = note
    session.add(LeadEvent(lead_id=lead.id, type="status_change", payload=payload))
    await session.commit()
    await session.refresh(lead)
    return lead


async def add_note(session: AsyncSession, lead_id: int, note: str) -> LeadEvent | None:
    lead = await get_lead(session, lead_id)
    if lead is None:
        return None
    event = LeadEvent(lead_id=lead.id, type="note", payload={"text": note})
    session.add(event)
    lead.updated_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(event)
    return event


async def list_events(session: AsyncSession, lead_id: int, limit: int = 50) -> list[LeadEvent]:
    stmt = (
        select(LeadEvent)
        .where(LeadEvent.lead_id == lead_id)
        .order_by(LeadEvent.created_at.desc())
        .limit(limit)
    )
    return list((await session.execute(stmt)).scalars().all())
