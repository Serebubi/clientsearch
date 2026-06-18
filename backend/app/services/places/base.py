"""Общий интерфейс источника данных о бизнесах.

Конкретные адаптеры (osm.py, twogis.py, yandex.py) реализуют PlaceSource.
UI/роутер работают с любым зарегистрированным источником единообразно.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class PlaceResult:
    """Нормализованное представление найденного бизнеса (не зависящее от источника).

    Поля соответствуют Lead, но это чистая DTO — без БД/SQLModel. Источник
    наполняет то, что умеет; остальное остаётся None.
    """

    source: str
    external_id: str | None = None
    name: str = ""
    niche: str | None = None
    city: str | None = None
    address: str | None = None
    phone: str | None = None
    email: str | None = None
    website: str | None = None
    social_links: dict[str, str] = field(default_factory=dict)
    rating: float | None = None
    reviews_count: int | None = None
    description: str | None = None
    lat: float | None = None
    lon: float | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def has_website(self) -> bool:
        """Есть ли у бизнеса полноценный сайт (не только соцсеть)."""
        if not self.website:
            return False
        w = self.website.lower()
        return not any(
            s in w
            for s in ("facebook.com", "instagram.com", "vk.com", "ok.ru", "t.me", "wa.me")
        )

    @property
    def has_social_only(self) -> bool:
        """Только соцсети, без сайта — отличный lead для редизайна."""
        return not self.website and bool(self.social_links)

    @property
    def has_contact(self) -> bool:
        """Есть ли хотя бы один способ связи: телефон/email/соцсети."""
        return bool(self.phone or self.email or self.social_links)


class PlaceSource(ABC):
    """Абстракция над источником мест (OSM / 2GIS / Yandex)."""

    #: короткое имя (соответствует LeadSource)
    name: str = "abstract"

    @abstractmethod
    async def search(
        self,
        niche: str,
        city: str,
        limit: int = 50,
        extras: dict[str, Any] | None = None,
    ) -> list[PlaceResult]:
        """Найти бизнесы по нише в городе.

        Args:
            niche: ключевое слово ниши (например 'стоматологии', 'кафе', 'салоны')
            city: название города (например 'Казань')
            limit: максимальное число результатов
            extras: доп. фильтры (например {'has_website': False})

        Returns:
            список нормализованных PlaceResult
        """
        raise NotImplementedError
