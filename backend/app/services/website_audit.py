"""Аудит сайта лида: проверка resolve + классификация + извлечение сигналов.

Цель — понять, в каком состоянии сайт бизнеса, чтобы скорить его как лид.
Возвращает WebsiteAuditResult (не БД-модель), который потом сохраняется.

Категории (используются в скоринге):
- no_site      — website пустой в данных лида
- dead         — URL не резолвится / DNS fail / timeout / 5xx
- parked       — парковочная страница (редирект на sedo/bodis/godaddy-parking)
- social_only  — редирект на соцсеть (FB/IG/VK/TG)
- outdated     — живой, но с плохими сигналами (старый copyright, нет viewport)
- ok           — живой и нормальный

Тяжёлый Lighthouse-аудит (PageSpeed Insights) — отдельно, см. pagespeed.py,
т.к. занимает 30-60s на URL. Здесь — только быстрые проверки (1-3s на URL).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import httpx
from selectolax.parser import HTMLParser

from app.config import get_settings

log = logging.getLogger(__name__)

# Хосты, на которые редиректят "без-сайта" / соцсети
SOCIAL_HOSTS = (
    "facebook.com",
    "instagram.com",
    "vk.com",
    "vkontakte.ru",
    "ok.ru",
    "t.me",
    "telegram.me",
    "wa.me",
    "whatsapp.com",
    "linktr.ee",
    "taplink.cc",
)

# Домены парковочных страниц
PARKED_HOSTS = (
    "sedoparking.com",
    "bodis.com",
    "above.com",
    "parkingcrew.net",
    "domaincontrol.com",
    "namesilo.com",
    "hugedomains.com",
    "afternic.com",
    "dan.com",
    "undeveloped.com",
)

# Признаки парковки в HTML/URL
PARKED_URL_HINTS = (
    "/parking/",
    "parked",
    "forsale",
    "for-sale",
    "buythisdomain",
)
PARKED_HTML_HINTS_STRONG = (
    "domain is for sale",
    "is for sale",
    "buy this domain",
    "purchase this domain",
    "make an offer",
    "sedo parking",
    "parked by",
    "parked free",
    "this domain name",
    "domain has been parked",
)
# Дополнительные слабые сигналы — учитываются только в комбинации с маленьким
# размером страницы (припаркованные страницы почти всегда крошечные).
PARKED_HTML_HINTS_WEAK = (
    "this domain",
    "is parked",
    "domain parking",
)
# Порог "маленькой страницы" для срабатывания слабых сигналов.
# Реальные парковочные страницы обычно < 3KB; простые лендинги от 10KB.
PARKED_TINY_HTML_BYTES = 3000

# Regex для года в copyright (© 2020-2024, (c) 2019, Copyright 2018)
COPYRIGHT_RE = re.compile(
    r"(?:©|\(c\)|copyright)\s*(?:\d{4}\s*[-–]\s*)?(\d{4})",
    re.IGNORECASE,
)


@dataclass
class WebsiteAuditResult:
    """Результат аудита сайта (DTO, не БД)."""

    # resolve
    resolved: bool = False
    http_status: int | None = None
    final_url: str | None = None
    redirects_to_social: bool = False
    is_parked: bool = False

    # сигналы качества
    https_ok: bool = False
    generator: str | None = None
    viewport_present: bool = False
    copyright_year: int | None = None

    # классификация
    category: str = "no_site"
    notes: str | None = None

    # raw HTML размер (для эвристики "tiny page")
    html_size_bytes: int | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    def to_db_dict(self) -> dict[str, Any]:
        """Словарь полей для создания/обновления WebsiteAudit."""
        return {
            "resolved": self.resolved,
            "http_status": self.http_status,
            "final_url": self.final_url,
            "redirects_to_social": self.redirects_to_social,
            "is_parked": self.is_parked,
            "https_ok": self.https_ok,
            "generator": self.generator,
            "viewport_present": self.viewport_present,
            "copyright_year": self.copyright_year,
            "category": self.category,
            "notes": self.notes,
        }


def _host_of(url: str) -> str:
    """Извлечь хост из URL в нижнем регистре (без www)."""
    try:
        from urllib.parse import urlparse

        host = (urlparse(url).hostname or "").lower()
        if host.startswith("www."):
            host = host[4:]
        return host
    except Exception:
        return ""


def _classify(
    *,
    website: str | None,
    resolved: bool,
    final_url: str | None,
    html_text: str | None,
    http_status: int | None,
    viewport_present: bool,
    copyright_year: int | None,
) -> tuple[str, str | None]:
    """Определить категорию сайта. Возвращает (category, notes)."""
    if not website:
        return "no_site", None

    if not resolved:
        return "dead", "URL не резолвится / timeout / connection error"

    final_host = _host_of(final_url or "")

    # редирект на соцсеть
    if any(sh in final_host for sh in SOCIAL_HOSTS):
        return "social_only", f"Редирект на {final_host}"

    # парковка (по хосту)
    if any(ph in final_host for ph in PARKED_HOSTS):
        return "parked", f"Парковочный домен: {final_host}"

    # парковка (по URL-паттерну)
    if final_url and any(h in final_url.lower() for h in PARKED_URL_HINTS):
        return "parked", "Парковочный URL-паттерн"

    # парковка (по HTML)
    if html_text:
        lower = html_text.lower()
        # сильные сигналы — срабатывают всегда
        for hint in PARKED_HTML_HINTS_STRONG:
            if hint in lower:
                return "parked", f"Признак парковки в HTML: '{hint}'"
        # слабые сигналы — только на маленьких страницах
        if len(html_text) < PARKED_TINY_HTML_BYTES:
            for hint in PARKED_HTML_HINTS_WEAK:
                if hint in lower:
                    return "parked", f"Признак парковки в HTML (tiny page): '{hint}'"

    # 5xx / 4xx
    if http_status is not None and http_status >= 500:
        return "dead", f"HTTP {http_status}"
    if http_status is not None and http_status == 404:
        return "dead", "HTTP 404"

    # эвристика "устаревший"
    current_year = datetime.now(timezone.utc).year
    outdated_signals = []
    if not viewport_present:
        outdated_signals.append("нет viewport meta")
    if copyright_year is not None and copyright_year <= current_year - 3:
        outdated_signals.append(f"copyright {copyright_year}")
    if outdated_signals:
        return "outdated", "; ".join(outdated_signals)

    return "ok", None


async def audit_website(website: str | None) -> WebsiteAuditResult:
    """Аудит одного URL. Быстро: 1-3s. Без Lighthouse (он отдельно).

    Если website is None/empty — возвращает категорию no_site.
    """
    result = WebsiteAuditResult()

    if not website or not website.strip():
        result.category = "no_site"
        return result

    url = website.strip()
    # гарантируем схему
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    settings = get_settings()
    timeout = settings.website_audit_timeout

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (compatible; clientsearch-bot/0.1; "
            "+https://github.com/lead-discovery) "
            "website audit for B2B outreach research"
        ),
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "ru,en;q=0.8",
    }

    html_text: str | None = None

    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=True,
        verify=True,  # проверяем TLS
    ) as client:
        try:
            # GET (HEAD многие сайты блокят/не поддерживают)
            resp = await client.get(url, headers=headers)
            result.http_status = resp.status_code
            result.final_url = str(resp.url)
            result.resolved = True
            # https_ok: финальный URL на https
            result.https_ok = result.final_url.startswith("https://")
            # парсим HTML только если это HTML-ответ
            ctype = resp.headers.get("content-type", "").lower()
            if "html" in ctype or "text" in ctype:
                html_text = resp.text
                result.html_size_bytes = len(resp.content)
            else:
                result.html_size_bytes = len(resp.content)
        except httpx.TimeoutException:
            result.notes = f"timeout ({timeout}s)"
            # timeout не всегда = dead, но классифицируем как dead для простоты
            result.category = _classify(
                website=url,
                resolved=False,
                final_url=None,
                html_text=None,
                http_status=None,
                viewport_present=False,
                copyright_year=None,
            )[0]
            return result
        except (httpx.ConnectError, httpx.NetworkError):
            result.notes = "connection error / DNS fail"
            result.category = "dead"
            return result
        except httpx.HTTPError as e:
            log.warning("audit http error for %s: %s", url, e)
            result.notes = f"http error: {type(e).__name__}"
            result.category = "dead"
            return result

    # --- парсинг HTML для сигналов ---
    if html_text:
        try:
            tree = HTMLParser(html_text)
        except Exception as e:  # noqa: BLE001
            log.warning("html parse error for %s: %s", url, e)
            tree = None

        if tree is not None:
            # meta generator (Wix/Tilda/Squarespace/GoDaddy/WordPress)
            gen_node = tree.css_first('meta[name="generator"]')
            if gen_node:
                content = gen_node.attributes.get("content")
                if content:
                    result.generator = content.strip()[:200]

            # viewport
            vp_node = tree.css_first('meta[name="viewport"]')
            if vp_node and vp_node.attributes.get("content"):
                result.viewport_present = True

            # copyright year — ищем в тексте (обычно в футере)
            text = tree.body.text() if tree.body else html_text
            matches = COPYRIGHT_RE.findall(text)
            if matches:
                # берём самый свежий год из найденных
                years = [int(y) for y in matches if y.isdigit()]
                if years:
                    result.copyright_year = max(years)

    # --- классификация ---
    category, notes = _classify(
        website=url,
        resolved=result.resolved,
        final_url=result.final_url,
        html_text=html_text,
        http_status=result.http_status,
        viewport_present=result.viewport_present,
        copyright_year=result.copyright_year,
    )
    result.category = category
    if notes and not result.notes:
        result.notes = notes
    elif notes and result.notes:
        result.notes = f"{result.notes}; {notes}"

    result.raw = {
        "url": url,
        "html_size": result.html_size_bytes,
        "generator": result.generator,
    }
    return result
