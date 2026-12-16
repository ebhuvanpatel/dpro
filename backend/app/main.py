from __future__ import annotations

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


@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize_database()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Hotel Management System API",
        version="1.0.0",
        description="Full-stack Hotel Management System backed by SQLAlchemy & persistent SQLite.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
        ],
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

    @app.get("/api/health")
    def health_check():
        with db_module.SessionLocal() as db:
            db.execute(text("SELECT 1"))
        return {
            "status": "ok",
            "database": str(db_module.get_db_path()),
        }

    return app


app = create_app()
