"""Источник данных — OpenStreetMap (Overpass API + Nominatim).

Почему OSM для MVP:
- Бесплатно, без ключа (для разумных объёмов).
- ODbL-лицензия — юридически чисто для B2B discovery (нет персональных данных).
- Покрытие по РФ/СНГ в городах рабочее; поле `website`/`contact:website` —
  наш главный сигнал «есть ли сайт».

Лимиты Overpass (public instance):
- ~2 concurrent слота на IP
- fair use ~10 000 запросов/день
- timeout по умолчанию 180s на сложный запрос

Лимиты Nominatim:
- 1 запрос/сек на IP
- обязателен описательный User-Agent
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

from app.config import get_settings
from app.services.places.base import PlaceResult, PlaceSource
from app.services.places.niche_map import resolve_niche

log = logging.getLogger(__name__)

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "clientsearch/0.1 (lead-discovery tool for web designers)"

# Размер bbox вокруг центра города (градусы). ~0.15° ≈ 16 км — покрывает средний город.
DEFAULT_BBOX_DEG = 0.15


class OsmSource(PlaceSource):
    name = "osm"

    def __init__(self) -> None:
        self._settings = get_settings()
        self._overpass_url = self._settings.osm_overpass_url

    async def search(
        self,
        niche: str,
        city: str,
        limit: int = 50,
        extras: dict[str, Any] | None = None,
    ) -> list[PlaceResult]:
        """Поиск бизнесов в городе.

        Шаги:
        1. Геокодинг города -> (lat, lon, bbox) через Nominatim.
        2. Построение Overpass QL запроса по OSM-тегам ниши (или text-search fallback).
        3. Парсинг ответа в PlaceResult.
        """
        extras = extras or {}
        bbox = await self._geocode_city_bbox(city)
        if bbox is None:
            log.warning("city not found via Nominatim: %s", city)
            return []

        tags, exact = resolve_niche(niche)
        # Если есть пост-фильтры — запрашиваем у Overpass больше, чтобы после
        # фильтрации осталось ~limit результатов. Иначе — ровно limit.
        has_filter = any(
            extras.get(k) is not None
            for k in ("has_website", "has_social_only", "has_contact")
        )
        overpass_limit = limit * 4 if has_filter else limit
        overpass_query = self._build_query(tags, niche, exact, bbox, overpass_limit)
        raw = await self._run_overpass(overpass_query)
        results = self._parse(raw, city=city, niche=niche)

        # Пост-фильтры (до обрезки по лимиту)
        if extras.get("has_website") is False:
            results = [r for r in results if not r.has_website]
        if extras.get("has_website") is True:
            results = [r for r in results if r.has_website]
        if extras.get("has_social_only") is True:
            results = [r for r in results if r.has_social_only]
        if extras.get("has_contact") is True:
            results = [r for r in results if r.has_contact]
        if extras.get("has_contact") is False:
            results = [r for r in results if not r.has_contact]

        return results[:limit]

    # -------- Nominatim: город -> bbox --------

    async def _geocode_city_bbox(self, city: str) -> tuple[float, float, float, float] | None:
        """Возвращает (south, west, north, east) bbox города."""
        params = {
            "q": city,
            "format": "json",
            "limit": 1,
            "accept-language": "ru",
            "countrycodes": "ru,by,kz,ua,ge,am,az,kg,uz,tj,tm,md",  # приоритет СНГ
        }
        headers = {"User-Agent": USER_AGENT}
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                # Nominatim требует не чаще 1 req/sec — добавляем мини-паузу
                await asyncio.sleep(1.0)
                resp = await client.get(NOMINATIM_URL, params=params, headers=headers)
                resp.raise_for_status()
                data = resp.json()
        except (httpx.HTTPError, ValueError) as e:
            log.error("nominatim failed for %s: %s", city, e)
            return None

        if not data:
            return None

        item = data[0]
        # boundingbox приходит как [south, north, west, east] (строки)
        bb = item.get("boundingbox")
        if bb and len(bb) == 4:
            south, north, west, east = (float(x) for x in bb)
            return (south, west, north, east)

        # fallback: строим bbox из точки + DEFAULT_BBOX_DEG
        lat = float(item["lat"])
        lon = float(item["lon"])
        d = DEFAULT_BBOX_DEG
        return (lat - d, lon - d, lat + d, lon + d)

    # -------- Overpass: построение запроса --------

    @staticmethod
    def _build_query(
        tags: list[tuple[str, str]],
        niche: str,
        exact: bool,
        bbox: tuple[float, float, float, float],
        limit: int,
    ) -> str:
        """Overpass QL. bbox = (south, west, north, east)."""
        south, west, north, east = bbox
        bbox_str = f"{south},{west},{north},{east}"

        lines: list[str] = ['[out:json][timeout:60];']

        if exact and tags:
            # Запрос по конкретным тегам
            union_parts: list[str] = []
            for k, v in tags:
                union_parts.append(f'node["{k}"="{v}"]({bbox_str});')
                union_parts.append(f'way["{k}"="{v}"]({bbox_str});')
            lines.append("(" + "".join(union_parts) + ");")
        else:
            # Fallback: text-search по имени (медленнее, менее точно)
            safe = niche.replace('"', "")
            lines.append(
                f'node["name"~"{safe}",i]({bbox_str});'
                f'way["name"~"{safe}",i]({bbox_str});'
            )

        # out center — для way/polygon отдаёт центроид; tags + geom meta
        lines.append(f"out center tags {limit};")
        return "\n".join(lines)

    # -------- Overpass: вызов --------

    async def _run_overpass(self, query: str) -> dict[str, Any]:
        headers = {"User-Agent": USER_AGENT}
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                resp = await client.post(self._overpass_url, data={"data": query}, headers=headers)
                resp.raise_for_status()
                return resp.json()
        except (httpx.HTTPError, ValueError) as e:
            log.error("overpass failed: %s", e)
            return {"elements": []}

    # -------- Парсинг Overpass-ответа --------

    @staticmethod
    def _parse(
        raw: dict[str, Any],
        city: str | None = None,
        niche: str | None = None,
    ) -> list[PlaceResult]:
        results: list[PlaceResult] = []
        for el in raw.get("elements", []):
            tags = el.get("tags") or {}
            name = tags.get("name") or tags.get("name:ru")
            if not name:
                continue

            # координаты
            if el.get("type") == "node":
                lat = el.get("lat")
                lon = el.get("lon")
            else:
                center = el.get("center") or {}
                lat = center.get("lat")
                lon = center.get("lon")

            # сайт: OSM хранит в разных полях
            website = (
                tags.get("website")
                or tags.get("contact:website")
                or tags.get("url")
                or tags.get("contact:url")
            )
            # нормализация одного website на всякий случай
            if website and not website.startswith(("http://", "https://")):
                website = "https://" + website

            phone = (
                tags.get("phone")
                or tags.get("contact:phone")
                or tags.get("contact:mobile")
            )
            email = tags.get("email") or tags.get("contact:email")

            # соцсети
            social: dict[str, str] = {}
            for key in (
                "contact:facebook",
                "facebook",
                "contact:instagram",
                "instagram",
                "contact:vk",
                "contact:vkontakte",
                "vk",
                "contact:telegram",
                "contact:whatsapp",
                "contact:ok",
                "contact:twitter",
                "contact:youtube",
                "contact:tiktok",
            ):
                val = tags.get(key)
                if val:
                    short = key.split(":")[-1]
                    social[short] = val

            # адрес (упрощённо)
            addr_parts = [
                tags.get("addr:street"),
                tags.get("addr:housenumber"),
            ]
            address = " ".join(p for p in addr_parts if p) or None

            # niche из тегов OSM, чтобы знать настоящую категорию
            osm_niche = None
            for k in ("amenity", "shop", "craft", "office", "healthcare", "tourism", "leisure"):
                if k in tags:
                    osm_niche = tags[k]
                    break

            results.append(
                PlaceResult(
                    source="osm",
                    external_id=str(el.get("id")),
                    name=name,
                    niche=osm_niche or niche,
                    city=city,
                    address=address,
                    phone=phone,
                    email=email,
                    website=website,
                    social_links=social,
                    description=tags.get("description") or tags.get("note"),
                    lat=lat,
                    lon=lon,
                    raw=tags,
                )
            )
        return results
