"""Конфигурация приложения через переменные окружения (pydantic-settings).

Все значения имеют дефолты, чтобы локальный запуск работал из коробки
(после копирования .env.example -> .env). Секретные ключи (OPENAI_API_KEY и т.д.)
обязательно задаются через .env и не хардкодятся.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Приложение ---
    app_env: Literal["development", "production"] = "development"
    app_user: str = "admin"
    app_password: str = "changeme"
    public_url: str = "http://localhost:8080"

    # --- БД ---
    database_url: str = "postgresql+psycopg://clientsearch:changeme@postgres:5432/clientsearch"

    # --- Redis ---
    redis_url: str = "redis://redis:6379/0"

    # --- LLM ---
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    # --- Источники данных ---
    osm_overpass_url: str = "https://overpass-api.de/api/interpreter"
    twogis_api_key: str = ""
    yandex_geocoder_api_key: str = ""

    # --- Website audit ---
    pagespeed_insights_api_key: str = ""
    website_audit_timeout: int = 15

    # --- Outreach / Этика ---
    daily_contact_cap: int = 20
    contact_tz: str = "Europe/Moscow"

    # --- Контроль нагрузки ---
    audit_concurrency: int = 4

    @property
    def is_dev(self) -> bool:
        return self.app_env == "development"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Кэшированный синглтон настроек."""
    return Settings()  # type: ignore[call-arg]
