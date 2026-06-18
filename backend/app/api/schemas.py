"""Pydantic-схемы для API-ввода/вывода.

Отделены от SQLModel-моделей, чтобы:
- не утекали служебные поля (raw и т.д.)
- версионировать API-контракт отдельно от схемы БД
- точно контролировать что принимает и возвращает каждый эндпоинт
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import LeadChannel, LeadSource, LeadStatus


# ----------------- Search -----------------

class SearchRequest(BaseModel):
    niche: str = Field(..., description="Ниша: 'стоматологии', 'кафе', 'салоны красоты'...")
    city: str = Field(..., description="Город: 'Казань', 'Москва'...")
    source: str = Field("osm", description="Источник: osm | 2gis | yandex")
    limit: int = Field(50, ge=1, le=200)
    has_website: bool | None = Field(None, description="True — только с сайтом; False — без сайта")
    has_social_only: bool | None = Field(None, description="Только соцсети, без сайта")
    has_contact: bool | None = Field(None, description="True — только с контактом (phone/email/соцсети)")


class PlaceOut(BaseModel):
    source: str
    external_id: str | None = None
    name: str
    niche: str | None = None
    city: str | None = None
    address: str | None = None
    phone: str | None = None
    email: str | None = None
    website: str | None = None
    social_links: dict[str, str] = {}
    rating: float | None = None
    reviews_count: int | None = None
    description: str | None = None
    has_website: bool
    has_social_only: bool
    has_contact: bool
    lat: float | None = None
    lon: float | None = None


class SearchResponse(BaseModel):
    city: str
    niche: str
    source: str
    count: int
    results: list[PlaceOut]


# ----------------- Leads -----------------

class LeadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: LeadSource
    external_id: str | None = None
    name: str
    niche: str | None = None
    city: str | None = None
    address: str | None = None
    phone: str | None = None
    email: str | None = None
    website: str | None = None
    social_links: dict[str, str] = {}
    rating: float | None = None
    reviews_count: int | None = None
    description: str | None = None
    status: LeadStatus
    fit_score: int | None = None
    fit_reason: str | None = None
    created_at: datetime
    updated_at: datetime


class LeadListResponse(BaseModel):
    items: list[LeadOut]
    total: int


class AddLeadRequest(BaseModel):
    """Добавление лида из результата поиска (по данным места)."""

    source: str = "manual"
    external_id: str | None = None
    name: str
    niche: str | None = None
    city: str | None = None
    address: str | None = None
    phone: str | None = None
    email: str | None = None
    website: str | None = None
    social_links: dict[str, str] = {}
    rating: float | None = None
    reviews_count: int | None = None
    description: str | None = None


class AddLeadResponse(BaseModel):
    lead: LeadOut
    created: bool


class UpdateStatusRequest(BaseModel):
    status: LeadStatus
    note: str | None = None


class AddNoteRequest(BaseModel):
    text: str


class LeadEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lead_id: int
    type: str
    payload: dict
    created_at: datetime


# ----------------- Outreach -----------------

class OutreachRequest(BaseModel):
    lead_id: int
    channel: LeadChannel
    extra_context: str | None = Field(None, description="Доп. пожелания к сообщению")


class OutreachResponse(BaseModel):
    draft_id: int
    channel: LeadChannel
    content: str
    model: str | None = None


# ----------------- Misc -----------------

class MessageResponse(BaseModel):
    message: str


class StatsResponse(BaseModel):
    by_status: dict[str, int]
    total: int
    today_drafts: int
    daily_cap: int


# ----------------- Website audit -----------------

class WebsiteAuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lead_id: int
    resolved: bool
    http_status: int | None = None
    final_url: str | None = None
    redirects_to_social: bool
    is_parked: bool
    https_ok: bool
    generator: str | None = None
    viewport_present: bool
    copyright_year: int | None = None
    lighthouse_perf: int | None = None
    lighthouse_a11y: int | None = None
    category: str
    notes: str | None = None
    audited_at: datetime


class AuditResponse(BaseModel):
    audit: WebsiteAuditOut
    category: str
    message: str
