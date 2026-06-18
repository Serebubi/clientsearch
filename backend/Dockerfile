# syntax=docker/dockerfile:1.7
# ============================================================
# clientsearch backend — FastAPI + Uvicorn + Arq
# ------------------------------------------------------------

FROM python:3.12-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    POETRY_VERSION=1.8.4 \
    POETRY_VIRTUALENVS_CREATE=false

# Системные зависимости для psycopg и lxml
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        libpq-dev \
        libxml2-dev \
        libxslt1-dev \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Сначала зависимости (кэш-слой)
COPY pyproject.toml ./
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --upgrade pip && \
    pip install \
      "fastapi>=0.115" \
      "uvicorn[standard]>=0.32" \
      "sqlmodel>=0.0.22" \
      "psycopg[binary]>=3.2" \
      "alembic>=1.14" \
      "pydantic-settings>=2.6" \
      "asyncpg>=0.30" \
      "arq>=0.26" \
      "redis>=5.2" \
      "httpx>=0.28" \
      "selectolax>=0.3.27" \
      "openai>=1.55" \
      "python-multipart>=0.0.17" \
      "tenacity>=9.0"

# Копируем код
COPY . .

# Делаем entrypoint исполняемым (на всякий случай, если git потерял бит)
RUN chmod +x entrypoint.sh

EXPOSE 8000

# Команда по умолчанию переопределяется в docker-compose
CMD ["./entrypoint.sh"]
