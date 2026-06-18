"""Точка входа FastAPI-приложения.

Подключает роутеры, middleware (CORS, auth), инициализирует фоновые задачи.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import api_router
from app.config import get_settings
from app.db.session import get_engine


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    # startup
    yield
    # shutdown — освобождаем пул соединений
    engine = get_engine()
    await engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="clientsearch",
        description="Lead discovery + lightweight CRM для поиска клиентов на создание сайтов",
        version="0.1.0",
        lifespan=lifespan,
    )

    # CORS: в dev разрешаем localhost-фронтенды. В prod трафик идёт через Caddy.
    origins = ["http://localhost:5173", "http://localhost:8080", settings.public_url]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix="/api")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "env": settings.app_env}

    return app


app = create_app()
