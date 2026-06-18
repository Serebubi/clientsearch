"""CRUD лидов и их статусов."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import (
    AddLeadRequest,
    AddLeadResponse,
    AddNoteRequest,
    AuditResponse,
    LeadEventOut,
    LeadListResponse,
    LeadOut,
    UpdateStatusRequest,
    WebsiteAuditOut,
)
from app.db.models import LeadStatus
from app.db.session import get_session
from app.services import leads as leads_service

router = APIRouter()


@router.get("", response_model=LeadListResponse)
async def list_leads(
    status: LeadStatus | None = None,
    city: str | None = None,
    niche: str | None = None,
    has_website: bool | None = None,
    has_contact: bool | None = None,
    min_score: int | None = None,
    exclude_suppressed: bool = False,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
) -> LeadListResponse:
    items, total = await leads_service.list_leads(
        session,
        status=status,
        city=city,
        niche=niche,
        has_website=has_website,
        has_contact=has_contact,
        min_score=min_score,
        exclude_suppressed=exclude_suppressed,
        limit=limit,
        offset=offset,
    )
    return LeadListResponse(items=[LeadOut.model_validate(i) for i in items], total=total)


@router.post("", response_model=AddLeadResponse)
async def add_lead(
    req: AddLeadRequest,
    session: AsyncSession = Depends(get_session),
) -> AddLeadResponse:
    """Добавить лида (например, из результата поиска). Дубликаты по (source, external_id) игнорируются."""
    # Преобразуем схему -> PlaceResult-подобный объект через сервис
    from app.services.places.base import PlaceResult

    place = PlaceResult(
        source=req.source,
        external_id=req.external_id,
        name=req.name,
        niche=req.niche,
        city=req.city,
        address=req.address,
        phone=req.phone,
        email=req.email,
        website=req.website,
        social_links=req.social_links,
        rating=req.rating,
        reviews_count=req.reviews_count,
        description=req.description,
    )
    lead, created = await leads_service.add_lead_from_place(session, place)
    return AddLeadResponse(lead=LeadOut.model_validate(lead), created=created)


# --- Статические пути (ДО /{lead_id}, иначе FastAPI парсит 'stats' как int) ---


@router.post("/bulk-score")
async def bulk_score_endpoint(
    use_llm: bool = True,
    limit: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Оценить партией лидов без fit_score (bulk).

    По умолчанию использует LLM. ?use_llm=false — только детерминированный скоринг
    (быстро, бесплатно). limit — сколько лидов оценить за раз (макс 100).
    """
    from app.services.scoring_service import score_unscored_leads

    result = await score_unscored_leads(session, use_llm=use_llm, limit=limit)
    return result


@router.get("/stats")
async def stats_endpoint(session: AsyncSession = Depends(get_session)) -> dict:
    """Сводная статистика для дашборда."""
    from app.services.stats_service import get_stats

    return await get_stats(session)


# --- Динамические пути с {lead_id} ---


@router.get("/{lead_id}", response_model=LeadOut)
async def get_lead(lead_id: int, session: AsyncSession = Depends(get_session)) -> LeadOut:
    lead = await leads_service.get_lead(session, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Лид не найден")
    return LeadOut.model_validate(lead)


@router.patch("/{lead_id}/status", response_model=LeadOut)
async def update_status(
    lead_id: int,
    req: UpdateStatusRequest,
    session: AsyncSession = Depends(get_session),
) -> LeadOut:
    lead = await leads_service.update_lead_status(session, lead_id, req.status, req.note)
    if lead is None:
        raise HTTPException(status_code=404, detail="Лид не найден")
    return LeadOut.model_validate(lead)


@router.post("/{lead_id}/notes", response_model=LeadEventOut)
async def add_note(
    lead_id: int,
    req: AddNoteRequest,
    session: AsyncSession = Depends(get_session),
) -> LeadEventOut:
    event = await leads_service.add_note(session, lead_id, req.text)
    if event is None:
        raise HTTPException(status_code=404, detail="Лид не найден")
    return LeadEventOut.model_validate(event)


@router.get("/{lead_id}/events", response_model=list[LeadEventOut])
async def list_events(
    lead_id: int,
    session: AsyncSession = Depends(get_session),
) -> list[LeadEventOut]:
    events = await leads_service.list_events(session, lead_id)
    return [LeadEventOut.model_validate(e) for e in events]


@router.delete("/{lead_id}", status_code=204)
async def delete_lead(lead_id: int, session: AsyncSession = Depends(get_session)) -> None:
    from sqlalchemy import delete as sa_delete
    from app.db.models import (
        Lead,
        LeadEvent,
        OutreachDraft,
        SuppressionEntry,
        WebsiteAudit,
    )

    lead = await leads_service.get_lead(session, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Лид не найден")
    # Каскадное удаление связанных записей (FK constraints не дают удалить лида,
    # пока на него ссылаются events/audits/drafts/suppression).
    await session.execute(sa_delete(LeadEvent).where(LeadEvent.lead_id == lead_id))
    await session.execute(sa_delete(WebsiteAudit).where(WebsiteAudit.lead_id == lead_id))
    await session.execute(sa_delete(OutreachDraft).where(OutreachDraft.lead_id == lead_id))
    await session.execute(sa_delete(SuppressionEntry).where(SuppressionEntry.lead_id == lead_id))
    await session.execute(sa_delete(Lead).where(Lead.id == lead_id))
    await session.commit()


@router.post("/{lead_id}/audit", response_model=AuditResponse)
async def audit_lead_endpoint(
    lead_id: int,
    include_pagespeed: bool = True,
    session: AsyncSession = Depends(get_session),
) -> AuditResponse:
    """Запустить аудит сайта лида (быстрый resolve + опционально PageSpeed).

    Внимание: с PageSpeed занимает 30-60s. Без него — 1-3s.
    Параметр ?include_pagespeed=false отключает Lighthouse.
    """
    from app.services.audit_service import audit_lead

    result = await audit_lead(session, lead_id, include_pagespeed=include_pagespeed)
    if result is None:
        raise HTTPException(status_code=404, detail="Лид не найден")
    audit, raw = result
    messages = {
        "no_site": "У бизнеса нет сайта — отличный лид для создания сайта с нуля.",
        "dead": "Сайт не работает (не резолвится / 5xx / 404) — сильный лид.",
        "parked": "Домен припаркован (на продаже) — лид для нового сайта.",
        "social_only": "Только соцсети, без сайта — сильный лид для лендинга.",
        "outdated": "Сайт устаревший — лид для редизайна.",
        "ok": "Сайт рабочий и современный — слабый лид.",
    }
    return AuditResponse(
        audit=WebsiteAuditOut.model_validate(audit),
        category=raw.category,
        message=messages.get(raw.category, "Аудит завершён."),
    )


@router.get("/{lead_id}/audit", response_model=WebsiteAuditOut | None)
async def get_latest_audit_endpoint(
    lead_id: int,
    session: AsyncSession = Depends(get_session),
) -> WebsiteAuditOut | None:
    """Последний сохранённый аудит лида (или null)."""
    from app.services.audit_service import get_latest_audit

    audit = await get_latest_audit(session, lead_id)
    return WebsiteAuditOut.model_validate(audit) if audit else None


@router.post("/{lead_id}/score", response_model=LeadOut)
async def score_lead_endpoint(
    lead_id: int,
    use_llm: bool = True,
    session: AsyncSession = Depends(get_session),
) -> LeadOut:
    """Посчитать fit-score лида + сгенерировать объяснение 'почему нужен сайт'.

    Без OPENAI_API_KEY — используется только детерминированный score + сигналы.
    Параметр ?use_llm=false отключает LLM даже при наличии ключа.
    """
    from app.services.scoring_service import score_lead

    result = await score_lead(session, lead_id, use_llm=use_llm)
    if result is None:
        raise HTTPException(status_code=404, detail="Лид не найден")
    lead, _ = result
    return LeadOut.model_validate(lead)


@router.post("/{lead_id}/suppress")
async def suppress_lead_endpoint(
    lead_id: int,
    reason: str = "manual",
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Добавить лида в suppression-реестр (не беспокоить).

    Используется при отказе или когда не хотим больше контактировать.
    Проверяется перед генерацией outreach-черновиков.
    """
    from app.services.leads import get_lead
    from app.db.models import LeadEvent, SuppressionEntry

    lead = await get_lead(session, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Лид не найден")

    # добавляем все идентификаторы лида в suppression
    values = []
    if lead.phone:
        values.append(lead.phone)
    if lead.email:
        values.append(lead.email)
    if lead.website:
        values.append(lead.website)
    values.append(f"lead:{lead.id}")

    for v in values:
        existing = (
            await session.execute(
                select(SuppressionEntry).where(SuppressionEntry.value == v)
            )
        ).scalar_one_or_none()
        if existing is None:
            session.add(
                SuppressionEntry(value=v, reason=reason, lead_id=lead.id)
            )

    session.add(
        LeadEvent(
            lead_id=lead_id,
            type="suppressed",
            payload={"reason": reason, "values": values},
        )
    )
    await session.commit()
    return {"suppressed": len(values), "values": values}
