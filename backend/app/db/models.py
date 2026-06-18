"""SQLModel-модели БД.

Единая схема: модели одновременно являются SQLAlchemy-таблицами и Pydantic-схемами.

Состав:
- Lead — основной лид (бизнес)
- WebsiteAudit — результат аудита сайта лида
- LeadEvent — история событий лида (смена статуса, заметки)
- OutreachDraft — сгенерированный черновик первого сообщения
- SuppressionEntry — opt-out реестр (не беспокоить)

Пайплайн статусов лида:
  найден -> подходит -> написали -> ответил -> нужен демо-сайт -> клиент
  (переход 'отказ' возможен из любого статуса)
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, Column, DateTime
from sqlalchemy.dialects import postgresql
from sqlmodel import Field, SQLModel


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# JSON-колонка, совместимая с Postgres (JSONB) и fallback на JSON для других БД.
def _json_column() -> Any:
    return Column(postgresql.JSONB().with_variant(JSON(), "sqlite"), nullable=False, default=dict)


# Timestamp с таймзоной (TIMESTAMPTZ в Postgres). Важно: asyncpg не сможет
# вставить offset-aware datetime в naive-колонку, поэтому все временные поля
# должны быть timezone-aware и на уровне БД.
def _ts_column() -> Any:
    return Column(DateTime(timezone=True), nullable=False)


def _ts_column_nullable() -> Any:
    return Column(DateTime(timezone=True), nullable=True)


class LeadStatus(StrEnum):
    """Статусы воронки. Имена на русском — отображаются в UI как есть."""

    FOUND = "найден"
    QUALIFIED = "подходит"
    CONTACTED = "написали"
    REPLIED = "ответил"
    DEMO_NEEDED = "нужен демо-сайт"
    WON = "клиент"
    LOST = "отказ"


class LeadChannel(StrEnum):
    """Каналы первого контакта."""

    TELEGRAM = "telegram"
    WHATSAPP = "whatsapp"
    PHONE = "phone"
    EMAIL = "email"


class LeadSource(StrEnum):
    """Источник данных о лиде."""

    OSM = "osm"
    TWOGIS = "2gis"
    YANDEX = "yandex"
    MANUAL = "manual"
    CSV = "csv"


class Lead(SQLModel, table=True):
    __tablename__ = "leads"

    id: int | None = Field(default=None, primary_key=True)

    # Происхождение
    source: LeadSource = Field(default=LeadSource.MANUAL, index=True)
    external_id: str | None = Field(default=None, index=True)
    # Дата+источник получения контакта — доказательство происхождения (152-ФЗ)
    discovered_at: datetime = Field(default_factory=_utcnow, sa_column=_ts_column())

    # Базовая информация о бизнесе
    name: str
    niche: str | None = Field(default=None, index=True)
    city: str | None = Field(default=None, index=True)
    address: str | None = None
    phone: str | None = None
    email: str | None = None
    website: str | None = None

    # Соцсети/мессенджеры. Пример: {"facebook": "...", "instagram": "..."}
    social_links: dict[str, Any] = Field(default_factory=dict, sa_column=_json_column())

    # Рейтинги (если источник даёт)
    rating: float | None = None
    reviews_count: int | None = None
    description: str | None = None

    # Воронка
    status: LeadStatus = Field(default=LeadStatus.FOUND, index=True)

    # Скоринг (заполняется джобом scoring)
    fit_score: int | None = Field(default=None, index=True)
    fit_reason: str | None = None
    scored_at: datetime | None = Field(default=None, sa_column=_ts_column_nullable())

    created_at: datetime = Field(default_factory=_utcnow, sa_column=_ts_column())
    updated_at: datetime = Field(default_factory=_utcnow, sa_column=_ts_column())


class WebsiteAudit(SQLModel, table=True):
    __tablename__ = "website_audits"

    id: int | None = Field(default=None, primary_key=True)
    lead_id: int = Field(foreign_key="leads.id", index=True)

    # Результат resolve
    resolved: bool = False
    http_status: int | None = None
    final_url: str | None = None
    redirects_to_social: bool = False
    is_parked: bool = False

    # Сигналы качества
    https_ok: bool = False
    generator: str | None = None  # meta generator (Wix, Tilda, ...)
    viewport_present: bool = False
    copyright_year: int | None = None

    # Lighthouse (если включён PageSpeed Insights)
    lighthouse_perf: int | None = None
    lighthouse_a11y: int | None = None

    # Классификация (для скоринга):
    # no_site | dead | parked | social_only | outdated | ok
    category: str | None = Field(default=None, index=True)
    notes: str | None = None

    audited_at: datetime = Field(default_factory=_utcnow, sa_column=_ts_column())


class LeadEvent(SQLModel, table=True):
    __tablename__ = "lead_events"

    id: int | None = Field(default=None, primary_key=True)
    lead_id: int = Field(foreign_key="leads.id", index=True)

    # type: status_change | note | draft_generated | audited | scored | suppressed
    type: str = Field(index=True)
    payload: dict[str, Any] = Field(default_factory=dict, sa_column=_json_column())

    created_at: datetime = Field(default_factory=_utcnow, sa_column=_ts_column())


class OutreachDraft(SQLModel, table=True):
    __tablename__ = "outreach_drafts"

    id: int | None = Field(default=None, primary_key=True)
    lead_id: int = Field(foreign_key="leads.id", index=True)

    channel: LeadChannel = Field(index=True)
    content: str
    model: str | None = None  # какая LLM генерировала
    created_at: datetime = Field(default_factory=_utcnow, sa_column=_ts_column())
    used_at: datetime | None = Field(default=None, sa_column=_ts_column_nullable())  # когда скопировал/отправил


class SuppressionEntry(SQLModel, table=True):
    """Opt-out реестр. Проверяется перед генерацией любого черновика."""

    __tablename__ = "suppression"

    id: int | None = Field(default=None, primary_key=True)
    # value — идентификатор: email / phone / website / lead_id
    value: str = Field(index=True)
    reason: str | None = None  # 'opt-out' | 'bounce' | 'manual' | 'lost'
    lead_id: int | None = Field(default=None, foreign_key="leads.id")
    created_at: datetime = Field(default_factory=_utcnow, sa_column=_ts_column())
