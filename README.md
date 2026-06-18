# clientsearch

Инструмент для **solo-веб-дизайнера**, который помогает находить локальные бизнесы
(РФ/СНГ), оценивать, кому нужен сайт или редизайн, и подготавливать
персональные черновики первого сообщения.

**Это НЕ спам-бот.** Сообщения не отправляются автоматически: AI генерирует
черновик, человек копирует и отправляет сам. Дневной лимит, suppression-реестр
opt-out, локализация данных в РФ — встроены по умолчанию.

---

## Что умеет (MVP)

| Функция | Описание |
|---|---|
| 🔍 **Поиск бизнесов** | По нише + городу через OSM Overpass (бесплатно). Фильтры: без сайта / с сайтом / только с контактами |
| 🌐 **Аудит сайта** | Проверка resolve, HTTPS, viewport, copyright, generator. Категории: нет сайта / мёртвый / припаркован / только соцсети / устаревший / рабочий |
| ⭐ **Fit-score 0-100** | Детерминированная оценка + AI-объяснение «почему нужен сайт» (или «приоритет низкий» для холодных) |
| 📊 **Пайплайн CRM** | Статусы: найден → подходит → написали → ответил → демо → клиент (+ отказ). Bulk-оценка, история событий |
| 💬 **AI-черновики** | Персонализированные сообщения под Telegram / WhatsApp / телефон (сценарий) / email |
| 🚫 **Suppression** | Реестр «не беспокоить» — лиды из него не видны в «Сообщениях» |
| 📈 **Дашборд** | Статистика по статусам, tier-распределение (горячие/тёплые/холодные), дневной лимит |

---

## Стек

| Слой | Технология |
|---|---|
| Backend | Python 3.12 · FastAPI · SQLModel · Alembic |
| Фоновые задачи | Arq (Redis) |
| Frontend | React 18 · Vite · TypeScript · Tailwind · shadcn-style UI · TanStack Query |
| БД | PostgreSQL 16 |
| Reverse proxy | Caddy (статика + `/api`, авто-HTTPS в проде) |
| LLM | OpenAI API (ключ пользователя) |
| Деплой | Docker Compose (один VPS в РФ) |

---

## 🚀 Быстрый старт (локально)

Нужны: Docker + Docker Compose, Node.js 20+ (для сборки фронта).

```bash
# 1. Конфигурация
cp .env.example .env
#    отредактируйте .env — впишите свой OPENAI_API_KEY

# 2. Собрать фронтенд (Caddy отдаёт готовую статику)
cd frontend && npm install && npm run build && cd ..

# 3. Поднять стек
docker compose up -d --build

# 4. Применить миграции БД (один раз)
docker compose exec backend alembic upgrade head
```

Откройте **http://localhost:8080**.

---

## 🌐 Деплой на VPS (production)

### Требования к серверу
- VPS в РФ (Timeweb / Selectel / Beget / Aeza — на выбор)
- Ubuntu 22.04+ или Debian 12+
- 1 vCPU, 1-2 ГБ RAM, 10 ГБ диск (достаточно для MVP)
- Docker + Docker Compose (`curl -fsSL https://get.docker.com | sh`)
- Домен, A-запись которого указывает на IP сервера

### Пошагово

```bash
# На VPS:
git clone <ваш-репозиторий> clientsearch
cd clientsearch

# 1. Конфигурация (ОБЯЗАТЕЛЬНО сменить пароли!)
cp .env.example .env
nano .env
#   APP_ENV=production
#   POSTGRES_PASSWORD=<сильный_пароль>
#   APP_PASSWORD=<сильный_пароль>
#   OPENAI_API_KEY=<ваш_ключ>
#   PUBLIC_URL=https://app.вашдомен.ru
#   PUBLIC_HOST=app.вашдомен.ru

# 2. Собрать фронт
cd frontend && npm ci && npm run build && cd ..

# 3. Поднять прод-стек (Caddy сам выпустит HTTPS-сертификат)
docker compose -f docker-compose.prod.yml up -d --build

# 4. Миграции БД
docker compose -f docker-compose.prod.yml exec backend alembic upgrade head

# 5. Проверить
curl https://app.вашдомен.ru/health
#   {"status":"ok","env":"production"}
```

Готово. Откройте `https://app.вашдомен.ru` в браузере.

### Бэкапы БД (настройте cron!)

```bash
# Тестовый бэкап вручную:
sh scripts/backup-db.sh

# Cron — каждую ночь в 03:00:
crontab -e
# добавьте строку (замените путь):
0 3 * * * cd /root/clientsearch && sh scripts/backup-db.sh >> backups/cron.log 2>&1

# Восстановление из бэкапа:
sh scripts/restore-db.sh backups/clientsearch_20260118_030000.dump
```

Хранятся последние 14 дампов, старые удаляются автоматически.

### Обновление

```bash
cd clientsearch
git pull
cd frontend && npm ci && npm run build && cd ..
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec backend alembic upgrade head
```

---

## 🛠 Разработка

### Backend (без Docker)

```bash
cd backend
python -m venv .venv && .venv\Scripts\activate  # Windows
pip install -e .
uvicorn app.main:app --reload --port 8000
# отдельным терминалом — worker:
arq app.jobs.worker.WorkerSettings
```

Нужны локальные PostgreSQL и Redis (или `docker compose up -d postgres redis`).

### Frontend

```bash
cd frontend
npm install
npm run dev    # http://localhost:5173, /api проксируется на :8000
```

### Hot-reload с Docker

`docker-compose.override.yml` (автоподхватывается) монтирует исходники backend
с хоста — меняйте код, достаточно `docker compose restart backend` (миграции
и фронт пересобираются отдельно).

---

## 📁 Структура проекта

```
clientsearch/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app
│   │   ├── config.py            # настройки (.env)
│   │   ├── api/                 # роутеры: leads, search, outreach, pipeline
│   │   │   └── schemas.py       # Pydantic-схемы API
│   │   ├── services/            # бизнес-логика
│   │   │   ├── places/          # источники: osm.py, (2gis, yandex — заготовки)
│   │   │   ├── website_audit.py # аудит сайта (resolve + meta + классификация)
│   │   │   ├── pagespeed.py     # PageSpeed Insights (опционально)
│   │   │   ├── scoring.py       # детерминированный fit-score
│   │   │   ├── scoring_service.py # score + LLM-объяснение
│   │   │   ├── outreach_service.py # генерация черновиков
│   │   │   └── stats_service.py # статистика для дашборда
│   │   ├── llm/                 # абстракция OpenAI + промпты
│   │   ├── db/                  # SQLModel-модели + сессии
│   │   └── jobs/                # Arq worker
│   ├── alembic/                 # миграции
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── pages/               # Dashboard, Search, Leads, Outreach, Settings
│   │   ├── components/ui/       # Button, Card, Badge, Input
│   │   └── lib/                 # api-клиент, utils
│   └── Dockerfile (через Caddy)
├── scripts/
│   ├── backup-db.sh             # бэкап PostgreSQL
│   └── restore-db.sh            # восстановление
├── docker-compose.yml           # dev
├── docker-compose.prod.yml      # production
├── docker-compose.override.yml  # dev hot-reload (автоподхват)
├── Caddyfile                    # dev (:80)
├── Caddyfile.prod               # prod (HTTPS + домен)
└── .env.example
```

---

## 🔌 Интеграции (опционально)

| Что | Как включить | Переменная в .env |
|---|---|---|
| OpenAI (AI-черновики, fit-reason) | Ключ в .env | `OPENAI_API_KEY` |
| PageSpeed Insights (полный аудит) | Ключ Google Cloud | `PAGESPEED_INSIGHTS_API_KEY` |
| 2GIS (лучшее покрытие РФ) | Ключ API 2GIS | `TWOGIS_API_KEY` |
| Yandex Maps | Ключ Yandex | `YANDEX_GEOCODER_API_KEY` |

Без ключей LLM — fit-score работает детерминированно, outreach отключён.

---

## ⚖️ Юридические оговорки

- Это инженерный инструмент, **не юридическая консультация**.
- Холодный outreach в РФ регулируется **38-ФЗ** (реклама требует согласия) и
  **152-ФЗ** (локализация данных граждан РФ с 01.07.2025).
- Архитектура снимает основные риски: **никакой авто-отправки** (human-in-the-loop),
  данные на **VPS в РФ**, suppression-реестр, дневной лимит.
- **Перед масштабированием — консультация с юристом по 38-ФЗ/152-ФЗ.**
- Источники данных: только официальные API (OSM/2GIS/Yandex). Скрапинг Google/
  Yandex/2GIS намеренно **не используется** (нарушение их ToS).

---

## 🗺 Roadmap (после MVP)

- [ ] One-click генерация демо-сайта под бизнес (главный wedge)
- [ ] Авто-отправка через Telegram API (после юр. ревью)
- [ ] Мульти-пользователи / команда
- [ ] Интеграции с внешними CRM (Bitrix24, AmoCRM)
- [ ] Аналитика конверсии воронки
- [ ] Гео-карта найденных лидов
