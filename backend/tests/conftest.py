from __future__ import annotations

import os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app import database as db_module
from app.main import create_app, initialize_database


@pytest.fixture()
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "test_hotel.db"


@pytest.fixture()
def client(db_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("HMS_DB_PATH", str(db_path))
    db_module.reset_engine(db_path)
    app = create_app()
    with TestClient(app) as c:
        yield c
    db_module.engine.dispose()


@pytest.fixture()
def empty_client(db_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Client initialized with schema + seeded=1 flag, but zero rows for clean unit tests."""
    monkeypatch.setenv("HMS_DB_PATH", str(db_path))
    db_module.reset_engine(db_path)
    db_module.init_schema(db_module.engine)
    from app.models import SystemMeta

    with db_module.SessionLocal() as db:
        db.merge(SystemMeta(key="seeded", value="1"))
        db.commit()
    app = create_app()
    with TestClient(app) as c:
        yield c
    db_module.engine.dispose()
