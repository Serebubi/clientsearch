"""Сервис скоринга: объединяет детерминированный score + LLM-объяснение.

- score_lead: запускает compute_fit_score + (опционально) LLM fit_reason,
  сохраняет в lead.fit_score / lead.fit_reason, пишет LeadEvent.
- Без аудита: использует последний аудит или возвращается к no_site-логике.
- Без LLM (нет ключа): сохраняет только числовой score + детерминированное
  объяснение из сигналов.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Lead, LeadEvent, WebsiteAudit
from app.llm import LLMError, get_llm, has_llm
from app.llm.prompts import fit_reason_system, fit_reason_user
from app.services.scoring import FitScoreResult, compute_fit_score

log = logging.getLogger(__name__)


async def _get_latest_audit(session: AsyncSession, lead_id: int) -> WebsiteAudit | None:
    stmt = (
        select(WebsiteAudit)
        .where(WebsiteAudit.lead_id == lead_id)
        .order_by(WebsiteAudit.audited_at.desc())
        .limit(1)
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def score_lead(
    session: AsyncSession,
    lead_id: int,
    use_llm: bool = True,
) -> tuple[Lead, FitScoreResult] | None:
    """Посчитать fit-score лида и сгенерировать объяснение.

    Returns:
        (lead, result) или None если лид не найден.
    """
    lead = (
        await session.execute(select(Lead).where(Lead.id == lead_id))
    ).scalar_one_or_none()
    if lead is None:
        return None

    audit = await _get_latest_audit(session, lead_id)
    result = compute_fit_score(lead, audit)

    # --- объяснение (LLM для тёплых/горячих, детерминированное для холодных) ---
    fit_reason: str | None = None
    is_cold = result.category == "ok" or result.score < 30

    if is_cold:
        # Холодный лид (рабочий современный сайт) — НЕ推销ляем, даём объективную
        # оценку. LLM не вызываем (экономия токенов + нечего персонализировать).
        if result.category == "ok":
            extras = []
            if audit and audit.lighthouse_perf is not None and audit.lighthouse_perf >= 90:
                extras.append(f"быстрый (perf {audit.lighthouse_perf}/100)")
            if audit and audit.https_ok:
                extras.append("есть HTTPS")
            extra_str = f" ({', '.join(extras)})" if extras else ""
            fit_reason = (
                f"Сайт рабочий и современный{extra_str} — приоритет низкий. "
                "Может заинтересовать при расширении, ребрендинге или SEO-продвижении."
            )
        else:
            # ok-категория нет, но score < 30 — мало данных
            fit_reason = "Недостаточно сигналов для сильной рекомендации."
    elif use_llm and has_llm():
        # Тёплый/горячий лид — LLM генерирует персонализированное объяснение.
        try:
            llm = get_llm()
            fit_reason = await llm.complete(
                system=fit_reason_system(),
                user=fit_reason_user(lead, result.signals, result.score),
                temperature=0.7,
            )
        except LLMError as e:
            log.warning("fit_reason LLM failed for lead %s: %s", lead_id, e)
            fit_reason = None

    # fallback для тёплых/горячих без LLM: детерминированное из сигналов
    if not fit_reason and not is_cold:
        if result.signals:
            fit_reason = "Почему нужен сайт: " + "; ".join(result.signals) + "."
        else:
            fit_reason = "Есть признаки, что бизнесу нужен сайт или редизайн."

    # --- сохраняем ---
    lead.fit_score = result.score
    lead.fit_reason = fit_reason
    lead.scored_at = datetime.now(timezone.utc)
    lead.updated_at = datetime.now(timezone.utc)

    session.add(
        LeadEvent(
            lead_id=lead_id,
            type="scored",
            payload={
                "score": result.score,
                "category": result.category,
                "tier": result.tier,
                "via_llm": fit_reason is not None and use_llm and has_llm(),
            },
        )
    )
    await session.commit()
    await session.refresh(lead)
    return lead, result


async def score_unscored_leads(
    session: AsyncSession,
    *,
    use_llm: bool = True,
    limit: int = 20,
) -> dict[str, int]:
    """Оценить партией лидов без fit_score.

    Возвращает {'scored': N, 'errors': M}. Полезно для bulk-операции после
    импорта группы лидов из поиска.

    Примечание: идёт последовательно (не asyncio.gather), чтобы не превышать
    rate limit OpenAI и не перегружать OSM/PSI.
    """
    from sqlalchemy import select

    stmt = (
        select(Lead)
        .where(Lead.fit_score.is_(None))
        .order_by(Lead.created_at.asc())
        .limit(limit)
    )
    leads = list((await session.execute(stmt)).scalars().all())

    scored = 0
    errors = 0
    for lead in leads:
        try:
            res = await score_lead(session, lead.id, use_llm=use_llm)
            if res is not None:
                scored += 1
            else:
                errors += 1
        except Exception as e:  # noqa: BLE001
            log.warning("bulk score failed for lead %s: %s", lead.id, e)
            errors += 1
    return {"scored": scored, "errors": errors}
