"""Абстракция над LLM-провайдером.

Сейчас реализован OpenAI (через ключ пользователя). Интерфейс `LLMClient`
спроектирован так, чтобы потом добавить GigaChat/YandexGPT без переделки
вызывающего кода (services/scoring.py, services/outreach.py).

Методы:
- complete: простой текстовый ответ (используется для fit_reason).
- complete_structured: ответ в виде JSON по схеме (для будущего расширения).
"""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from typing import Any

from openai import AsyncOpenAI

from app.config import get_settings

log = logging.getLogger(__name__)


class LLMError(Exception):
    """Ошибка LLM-вызова (нет ключа, rate limit, неверный ответ)."""


class LLMClient(ABC):
    """Общий интерфейс LLM."""

    model: str

    @abstractmethod
    async def complete(self, system: str, user: str, temperature: float = 0.7) -> str:
        """Простой текстовый промпт -> текстовый ответ."""
        raise NotImplementedError


class OpenAIClient(LLMClient):
    """Реализация на OpenAI (gpt-4o-mini по умолчанию)."""

    def __init__(self) -> None:
        settings = get_settings()
        if not settings.openai_api_key:
            raise LLMError("OPENAI_API_KEY не задан в .env")
        self._client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model

    async def complete(self, system: str, user: str, temperature: float = 0.7) -> str:
        try:
            resp = await self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=temperature,
            )
            return (resp.choices[0].message.content or "").strip()
        except Exception as e:  # noqa: BLE001
            log.warning("openai complete failed: %s", e)
            raise LLMError(str(e)) from e


# --- синглтон с lazy init ---
_client: LLMClient | None = None


def get_llm() -> LLMClient:
    """Получить настроенный LLM-клиент.

    Поднимает LLMError если ключ не задан. Вызывающий код должен обрабатывать
    это и делать graceful fallback (например, использовать только
    детерминированный скоринг без LLM-объяснения).
    """
    global _client  # noqa: PLW0603
    if _client is None:
        _client = OpenAIClient()
    return _client


def has_llm() -> bool:
    """Доступна ли LLM (ключ задан)? Без вызова сети."""
    return bool(get_settings().openai_api_key)


def parse_json_response(text: str) -> dict[str, Any]:
    """Извлечь JSON из ответа LLM (терпимо к markdown-обёртке ```json ... ```)."""
    cleaned = text.strip()
    # срываем markdown-обёртку
    if cleaned.startswith("```"):
        cleaned = cleaned.split("```", 2)
        # ['' , 'json\n{...}\n', '...']
        if len(cleaned) >= 2:
            inner = cleaned[1]
            # срываем язык
            if inner.startswith("json"):
                inner = inner[4:]
            cleaned = inner.strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as e:
        raise LLMError(f"LLM вернул невалидный JSON: {e}") from e
