"""PageSpeed Insights API — тяжёлый аудит производительности/доступности.

Google запускает Lighthouse server-side и отдаёт perf + accessibility scores.
Бесплатно, ~25 000 запросов/день, но МЕДЛЕННО: 30-60s на URL.

Стратегия использования:
- Вызывается только для URL, которые прошли быстрый аудит как 'ok' или 'outdated'
  (для dead/parked/no_site это бесполезно).
- Запускается в фоне (Arq-таск), не блокируя ответ API.

Без ключа PAGESPEED_INSIGHTS_API_KEY — модуль отключен (возвращает None).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import httpx

from app.config import get_settings

log = logging.getLogger(__name__)

PSI_URL = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"


@dataclass
class LighthouseScores:
    perf: int | None
    accessibility: int | None


async def fetch_lighthouse_scores(url: str, strategy: str = "mobile") -> LighthouseScores | None:
    """Получить perf + accessibility scores (0-100) через PageSpeed Insights.

    Args:
        url: финальный URL сайта (после редиректов)
        strategy: 'mobile' (по умолчанию, релевантнее для SMB) или 'desktop'

    Returns:
        LighthouseScores или None если ключ не настроен / запрос упал.
    """
    settings = get_settings()
    if not settings.pagespeed_insights_api_key:
        log.debug("pagespeed disabled: no API key")
        return None

    params = {
        "url": url,
        "strategy": strategy,
        "category": "performance",
        "category": "accessibility",
        "key": settings.pagespeed_insights_api_key,
    }
    # note: повтор category выше перезапишет — исправляем явно одним списком категорий
    params = {
        "url": url,
        "strategy": strategy,
        "category": ["performance", "accessibility"],
        "key": settings.pagespeed_insights_api_key,
    }

    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.get(PSI_URL, params=params)
            if resp.status_code != 200:
                log.warning("pagespeed non-200 for %s: %s", url, resp.status_code)
                return None
            data = resp.json()
    except (httpx.HTTPError, ValueError) as e:
        log.warning("pagespeed failed for %s: %s", url, e)
        return None

    # Структура PSI v5: lighthouse.categories.{key}.score (0..1)
    cats = (
        data.get("lighthouseResult", {})
        .get("categories", {})
    )
    perf_raw = cats.get("performance", {}).get("score")
    a11y_raw = cats.get("accessibility", {}).get("score")

    def _to_int(v):
        return int(round(v * 100)) if isinstance(v, (int, float)) else None

    return LighthouseScores(
        perf=_to_int(perf_raw),
        accessibility=_to_int(a11y_raw),
    )
