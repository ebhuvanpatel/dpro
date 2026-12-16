from __future__ import annotations

import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from . import database as db_module
from .routers import bookings, dashboard, explorer, guests, hotels, rooms, sql_console
from .seed import seed_if_needed


def initialize_database() -> None:
    db_module.init_schema(db_module.engine)
    with db_module.SessionLocal() as db:
        seed_if_needed(db)


def get_allowed_origins() -> list[str]:
    origins = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]
    frontend_url = os.environ.get("FRONTEND_URL", "").strip().rstrip("/")
    if frontend_url and frontend_url not in origins:
        origins.append(frontend_url)
    extra = os.environ.get("CORS_ORIGINS", "")
    for item in extra.split(","):
        cleaned = item.strip().rstrip("/")
        if cleaned and cleaned not in origins:
            origins.append(cleaned)
    return origins


@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize_database()
    yield


def create_app() -> FastAPI:
    is_prod = os.environ.get("ENVIRONMENT", "development").lower() == "production"
    app = FastAPI(
        title="DPRO Hotel Management System API",
        version="1.0.0",
        description="Full-stack Hotel Management System backed by SQLAlchemy & persistent database.",
        lifespan=lifespan,
        debug=not is_prod,
    )

    origin_regex = os.environ.get("CORS_ORIGIN_REGEX", "").strip() or None
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_allowed_origins(),
        allow_origin_regex=origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(dashboard.router)
    app.include_router(hotels.router)
    app.include_router(rooms.router)
    app.include_router(guests.router)
    app.include_router(bookings.router)
    app.include_router(sql_console.router)
    app.include_router(explorer.router)

    @app.get("/health")
    @app.get("/api/health")
    def health_check():
        with db_module.SessionLocal() as db:
            db.execute(text("SELECT 1"))
        dialect = db_module.engine.dialect.name
        return {
            "status": "ok",
            "dialect": dialect,
            "database": str(db_module.get_db_path()) if dialect == "sqlite" else "postgresql",
        }

    return app


app = create_app()
