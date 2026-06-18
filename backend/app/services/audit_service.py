"""Сервис аудита: связывает WebsiteAuditResult с БД и лидом.

- audit_lead: запускает быстрый аудит + (опционально) PageSpeed, сохраняет
  WebsiteAudit, пишет LeadEvent.
- get_latest_audit: достаёт последний аудит лида.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Lead, LeadEvent, WebsiteAudit
from app.services.website_audit import WebsiteAuditResult, audit_website

log = logging.getLogger(__name__)


async def audit_lead(
    session: AsyncSession,
    lead_id: int,
    include_pagespeed: bool = True,
) -> tuple[WebsiteAudit, WebsiteAuditResult] | None:
    """Аудит сайта лида + сохранение результата.

    Returns:
        (db_audit, raw_result) или None если лид не найден.
    """
    lead = (
        await session.execute(select(Lead).where(Lead.id == lead_id))
    ).scalar_one_or_none()
    if lead is None:
        return None

    # быстрый аудит
    result = await audit_website(lead.website)

    # тяжёлый PageSpeed — только если сайт живой и пригоден для аудита
    if include_pagespeed and result.category in ("ok", "outdated") and result.final_url:
        try:
            from app.services.pagespeed import fetch_lighthouse_scores

            scores = await fetch_lighthouse_scores(result.final_url)
            if scores is not None:
                if scores.perf is not None:
                    result.raw["lighthouse_perf"] = scores.perf
                if scores.accessibility is not None:
                    result.raw["lighthouse_a11y"] = scores.accessibility
        except Exception as e:  # noqa: BLE001
            log.warning("pagespeed error for lead %s: %s", lead_id, e)

    # сохраняем аудит (новая строка — история аудитов)
    audit = WebsiteAudit(
        lead_id=lead_id,
        audited_at=datetime.now(timezone.utc),
        **result.to_db_dict(),
    )
    if "lighthouse_perf" in result.raw:
        audit.lighthouse_perf = result.raw["lighthouse_perf"]
    if "lighthouse_a11y" in result.raw:
        audit.lighthouse_a11y = result.raw["lighthouse_a11y"]

    session.add(audit)
    session.add(
        LeadEvent(
            lead_id=lead_id,
            type="audited",
            payload={"category": result.category, "http_status": result.http_status},
        )
    )
    lead.updated_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(audit)
    return audit, result


async def get_latest_audit(session: AsyncSession, lead_id: int) -> WebsiteAudit | None:
    """Последний аудит лида (по дате)."""
    stmt = (
        select(WebsiteAudit)
        .where(WebsiteAudit.lead_id == lead_id)
        .order_by(WebsiteAudit.audited_at.desc())
        .limit(1)
    )
    return (await session.execute(stmt)).scalar_one_or_none()
