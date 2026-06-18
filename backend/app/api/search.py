"""Поиск локальных бизнесов через источники Places (OSM/2GIS/Yandex).

Возвращает нормализованные PlaceResult — без сохранения в БД.
Сохранение — через POST /api/leads (AddLeadRequest).
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import SearchRequest, SearchResponse, PlaceOut
from app.db.session import get_session
from app.services.places import get_source

log = logging.getLogger(__name__)
router = APIRouter()


@router.post("", response_model=SearchResponse)
async def search_places(req: SearchRequest) -> SearchResponse:
    """Поиск бизнесов по городу + нише через указанный источник."""
    source = get_source(req.source)
    if source is None:
        raise HTTPException(
            status_code=400,
            detail=f"Источник '{req.source}' недоступен. Используйте osm (или 2gis/yandex если настроены).",
        )

    extras = {}
    if req.has_website is not None:
        extras["has_website"] = req.has_website
    if req.has_social_only is not None:
        extras["has_social_only"] = req.has_social_only
    if req.has_contact is not None:
        extras["has_contact"] = req.has_contact

    try:
        places = await source.search(
            niche=req.niche,
            city=req.city,
            limit=req.limit,
            extras=extras,
        )
    except Exception as e:  # noqa: BLE001
        log.exception("search failed")
        raise HTTPException(status_code=502, detail=f"Ошибка источника данных: {e}") from e

    results = [
        PlaceOut(
            source=p.source,
            external_id=p.external_id,
            name=p.name,
            niche=p.niche,
            city=p.city,
            address=p.address,
            phone=p.phone,
            email=p.email,
            website=p.website,
            social_links=p.social_links,
            rating=p.rating,
            reviews_count=p.reviews_count,
            description=p.description,
            has_website=p.has_website,
            has_social_only=p.has_social_only,
            has_contact=p.has_contact,
            lat=p.lat,
            lon=p.lon,
        )
        for p in places
    ]

    return SearchResponse(
        city=req.city,
        niche=req.niche,
        source=req.source,
        count=len(results),
        results=results,
    )
