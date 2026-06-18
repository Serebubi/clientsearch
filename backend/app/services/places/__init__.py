"""Адаптеры источников мест.

Экспортирует единый реестр источников, чтобы роутер/сервис могли переключаться
по имени. Новый источник добавляется: класс + регистрация в get_source().
"""

from __future__ import annotations

from app.services.places.base import PlaceResult, PlaceSource


def get_source(name: str) -> PlaceSource | None:
    """Получить источник по имени. None если не зарегистрирован/не настроен."""
    name = name.lower().strip()
    if name == "osm":
        from app.services.places.osm import OsmSource

        return OsmSource()
    # 2GIS / Yandex — будут добавлены на следующих этапах
    return None


def available_sources() -> list[str]:
    """Имена источников, которые можно использовать прямо сейчас."""
    out = ["osm"]
    # проверяем опциональные через конфиг (ключи в .env)
    from app.config import get_settings

    s = get_settings()
    if s.twogis_api_key:
        out.append("2gis")
    if s.yandex_geocoder_api_key:
        out.append("yandex")
    return out


__all__ = ["PlaceResult", "PlaceSource", "get_source", "available_sources"]
