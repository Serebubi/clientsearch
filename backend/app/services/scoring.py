"""Детерминированный fit-score лида (0-100) на основе аудита сайта.

Чем выше score — тем лучше лид (тем сильнее бизнесу нужен сайт/редизайн).

Логика весов (подобрана эмпирически под pitch «делаю сайты для SMB»):
- no_site (вообще нет сайта)        → база 80
- dead (сайт не работает)            → база 75
- parked (домен припаркован)         → база 70
- social_only (только соцсети)       → база 65
- outdated (живой, но устаревший)    → база 50
- ok (живой и современный)           → база 15

Поверх базы — модификаторы:
- есть соцсети, но нет сайта          +10 (легко показать ценность лендинга)
- есть телефон (контакт достижим)    +5
- есть рейтинг/отзывы (реальный бизнес)+5 (если rating >= 4.0 или reviews >= 10)
- Lighthouse perf < 50                +15 (медленный = теряет клиентов)
- Lighthouse a11y < 80                +5
- нет HTTPS                           +5
- copyright старше 3 лет              +5

Score ограничивается диапазоном [0, 100].
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.db.models import Lead, WebsiteAudit


@dataclass
class FitScoreResult:
    """Результат скоринга: число + краткое объяснение сигналов."""

    score: int
    category: str | None
    signals: list[str] = field(default_factory=list)

    @property
    def tier(self) -> str:
        """Грубая классификация для UI/сортировки."""
        if self.score >= 70:
            return "hot"
        if self.score >= 40:
            return "warm"
        return "cold"


# Базовые баллы по категории аудита
BASE_BY_CATEGORY: dict[str, int] = {
    "no_site": 80,
    "dead": 75,
    "parked": 70,
    "social_only": 65,
    "outdated": 50,
    "ok": 15,
}


def compute_fit_score(lead: Lead, audit: WebsiteAudit | None) -> FitScoreResult:
    """Посчитать fit-score и собрать список сигналов для объяснения.

    Если аудита нет — score = None сигнализирует «не оценён», но функция всё
    равно возвращает категорию/сигналы (для no_site без аудита).
    """
    current_year = datetime.now(timezone.utc).year
    signals: list[str] = []

    # --- база по категории ---
    category = audit.category if audit else ("no_site" if not lead.website else None)

    if category is None or category not in BASE_BY_CATEGORY:
        # аудита нет, но сайт указан — не можем оценить, score = 0 (холодный)
        return FitScoreResult(score=0, category=category, signals=["нет данных аудита"])

    score = BASE_BY_CATEGORY[category]

    # --- человекочитаемые описания категории ---
    category_descriptions = {
        "no_site": "У бизнеса нет сайта",
        "dead": "Сайт не работает",
        "parked": "Домен припаркован/на продаже",
        "social_only": "Только соцсети, без сайта",
        "outdated": "Сайт устаревший",
        "ok": "Сайт рабочий и современный",
    }
    if category in category_descriptions:
        signals.append(category_descriptions[category])

    # --- модификаторы ---

    # соцсети есть, но нет сайта
    if lead.social_links and not lead.website:
        score += 10
        socials = ", ".join(lead.social_links.keys())
        signals.append(f"есть соцсети ({socials}) — лендинг усилит присутствие")

    # телефон есть (контакт достижим)
    if lead.phone:
        score += 5
        signals.append("есть телефон для связи")

    # реальный бизнес (рейтинг/отзывы)
    if lead.rating is not None and lead.rating >= 4.0:
        score += 5
        signals.append(f"хороший рейтинг {lead.rating}")
    elif lead.reviews_count is not None and lead.reviews_count >= 10:
        score += 5
        signals.append(f"много отзывов ({lead.reviews_count})")

    # сигналы из аудита
    if audit is not None:
        # Lighthouse
        if audit.lighthouse_perf is not None and audit.lighthouse_perf < 50:
            score += 15
            signals.append(f"медленный сайт (perf {audit.lighthouse_perf}/100) — теряет клиентов")
        if audit.lighthouse_a11y is not None and audit.lighthouse_a11y < 80:
            score += 5
            signals.append(f"проблемы доступности (a11y {audit.lighthouse_a11y}/100)")

        # HTTPS
        if category not in ("no_site", "dead", "parked") and not audit.https_ok:
            score += 5
            signals.append("нет HTTPS — небезопасно для клиентов")

        # copyright
        if audit.copyright_year is not None and audit.copyright_year <= current_year - 3:
            score += 5
            signals.append(f"copyright {audit.copyright_year} — давно не обновляли")

        # generator (бесплатный/старый билдер)
        if audit.generator:
            gen_lower = audit.generator.lower()
            free_builders = ("wix", "ucoz", "webnode", "weebly", "godaddy", " Jimdo")
            if any(b in gen_lower for b in free_builders):
                score += 5
                signals.append(f"сайт на бесплатном конструкторе ({audit.generator})")

    # ограничиваем диапазон
    score = max(0, min(100, score))
    return FitScoreResult(score=score, category=category, signals=signals)
