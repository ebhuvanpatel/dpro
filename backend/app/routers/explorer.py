from __future__ import annotations

import json
import math
import sqlite3
import tempfile
from pathlib import Path
from typing import Any, Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.background import BackgroundTask
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from .. import database as db_module
from ..database import get_db, sync_pg_sequence
from ..models import Booking, Guest, Hotel, Room, SystemMeta

router = APIRouter(prefix="/api/explorer", tags=["explorer"])

REQUIRED_APP_TABLES = {
    "hotels": {"hotel_id", "name", "city", "address", "rating", "phone", "email"},
    "rooms": {"room_id", "hotel_id", "room_number", "room_type", "price", "capacity", "status"},
    "guests": {"guest_id", "first_name", "last_name", "email", "phone"},
    "bookings": {
        "booking_id",
        "hotel_id",
        "room_id",
        "guest_id",
        "check_in_date",
        "check_out_date",
        "nights",
        "total_amount",
        "status",
    },
}


def _get_live_table_names(db: Session) -> list[str]:
    inspector = inspect(db.get_bind())
    return sorted(t for t in inspector.get_table_names() if not t.startswith("sqlite_"))


@router.get("/schema")
def get_database_schema(db: Session = Depends(get_db)):
    bind = db.get_bind()
    inspector = inspect(bind)
    table_names = _get_live_table_names(db)
    tables: list[dict[str, Any]] = []
    relationships: list[dict[str, Any]] = []

    for tbl in table_names:
        cols_raw = inspector.get_columns(tbl)
        pk_info = inspector.get_pk_constraint(tbl)
        pk_cols = set(pk_info.get("constrained_columns") or [])
        fks_raw = inspector.get_foreign_keys(tbl)
        row_count = db.execute(text(f'SELECT COUNT(*) FROM "{tbl}"')).scalar() or 0

        fk_by_col: dict[str, dict[str, Any]] = {}
        foreign_keys: list[dict[str, Any]] = []
        for idx, fk in enumerate(fks_raw):
            const_cols = fk.get("constrained_columns") or []
            ref_cols = fk.get("referred_columns") or []
            ref_tbl = fk.get("referred_table") or ""
            on_delete = (fk.get("options") or {}).get("ondelete") or "RESTRICT"
            for c_idx, col_name in enumerate(const_cols):
                ref_col = ref_cols[c_idx] if c_idx < len(ref_cols) else ""
                fk_by_col[col_name] = {
                    "target_table": ref_tbl,
                    "target_column": ref_col,
                    "on_delete": on_delete,
                    "on_update": (fk.get("options") or {}).get("onupdate") or "NO ACTION",
                }
                rel = {
                    "id": idx,
                    "from_table": tbl,
                    "from_column": col_name,
                    "to_table": ref_tbl,
                    "to_column": ref_col,
                    "on_delete": on_delete,
                }
                foreign_keys.append(rel)
                relationships.append(rel)

        columns = []
        for cid, col in enumerate(cols_raw):
            col_name = col["name"]
            columns.append(
                {
                    "cid": cid,
                    "name": col_name,
                    "type": str(col["type"]),
                    "notnull": not bool(col.get("nullable", True)),
                    "default_value": col.get("default"),
                    "is_primary_key": col_name in pk_cols,
                    "foreign_key": fk_by_col.get(col_name),
                }
            )

        tables.append(
            {
                "name": tbl,
                "row_count": int(row_count),
                "primary_keys": list(pk_cols),
                "columns": columns,
                "foreign_keys": foreign_keys,
            }
        )

    return {
        "dialect": bind.dialect.name,
        "database_path": str(db_module.get_db_path()) if bind.dialect.name == "sqlite" else "PostgreSQL (managed)",
        "tables": tables,
        "relationships": relationships,
    }


@router.get("/tables/{table_name}/records")
def get_table_records(
    table_name: str,
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    sort_col: Optional[str] = Query(default=None),
    sort_dir: Literal["asc", "desc"] = Query(default="asc"),
    db: Session = Depends(get_db),
):
    valid_tables = _get_live_table_names(db)
    if table_name not in valid_tables:
        raise HTTPException(status_code=404, detail=f"Table '{table_name}' does not exist")

    inspector = inspect(db.get_bind())
    col_names = [c["name"] for c in inspector.get_columns(table_name)]
    if not col_names:
        return {
            "table_name": table_name,
            "columns": [],
            "rows": [],
            "total_rows": 0,
            "page": page,
            "page_size": page_size,
            "total_pages": 1,
        }

    order_column = sort_col if (sort_col and sort_col in col_names) else col_names[0]
    order_direction = "DESC" if sort_dir == "desc" else "ASC"

    params: dict[str, Any] = {}
    where_clause = ""
    if search and search.strip():
        params["term"] = f"%{search.strip()}%"
        like_op = "LIKE" if db.get_bind().dialect.name == "sqlite" else "ILIKE"
        likes = " OR ".join([f'CAST("{c}" AS TEXT) {like_op} :term' for c in col_names])
        where_clause = f"WHERE ({likes})"

    total_rows = (
        db.execute(
            text(f'SELECT COUNT(*) FROM "{table_name}" {where_clause}'),
            params,
        ).scalar()
        or 0
    )

    total_pages = max(1, math.ceil(total_rows / page_size))
    safe_page = min(page, total_pages)
    offset = (safe_page - 1) * page_size

    rows_res = db.execute(
        text(
            f'SELECT * FROM "{table_name}" {where_clause} '
            f'ORDER BY "{order_column}" {order_direction} '
            f"LIMIT :limit OFFSET :offset"
        ),
        {**params, "limit": page_size, "offset": offset},
    )
    rows = [dict(r._mapping) for r in rows_res.fetchall()]

    return {
        "table_name": table_name,
        "columns": col_names,
        "rows": rows,
        "total_rows": int(total_rows),
        "page": safe_page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


def _export_json_snapshot(db: Session) -> dict[str, Any]:
    tables = ["hotels", "rooms", "guests", "bookings"]
    payload: dict[str, Any] = {"format": "dpro-hms-backup-v1", "tables": {}}
    for tbl in tables:
        res = db.execute(text(f'SELECT * FROM "{tbl}" ORDER BY 1 ASC'))
        payload["tables"][tbl] = [dict(r._mapping) for r in res.fetchall()]
    return payload


@router.get("/backup")
def backup_database(db: Session = Depends(get_db)):
    if not db_module.is_sqlite():
        snapshot = _export_json_snapshot(db)
        return JSONResponse(
            content=snapshot,
            headers={"Content-Disposition": 'attachment; filename="hotel_management_backup.json"'},
        )

    db_path = db_module.get_db_path()
    if not db_path.exists():
        raise HTTPException(status_code=404, detail="Database file does not exist")

    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp_path = Path(tmp.name)
    tmp.close()

    src_conn = sqlite3.connect(str(db_path))
    dst_conn = sqlite3.connect(str(tmp_path))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    return FileResponse(
        path=str(tmp_path),
        filename="hotel_management_backup.db",
        media_type="application/octet-stream",
        background=BackgroundTask(lambda p=tmp_path: p.unlink(missing_ok=True)),
    )


def _restore_from_json(db: Session, raw_bytes: bytes) -> dict[str, Any]:
    try:
        data = json.loads(raw_bytes.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON backup file") from exc

    if not isinstance(data, dict) or data.get("format") != "dpro-hms-backup-v1":
        raise HTTPException(status_code=400, detail="Unsupported backup format")

    tables_data = data.get("tables")
    if not isinstance(tables_data, dict):
        raise HTTPException(status_code=400, detail="Missing tables payload in backup")

    for req_tbl in REQUIRED_APP_TABLES:
        if req_tbl not in tables_data or not isinstance(tables_data[req_tbl], list):
            raise HTTPException(status_code=400, detail=f"Backup is missing table '{req_tbl}'")

    try:
        db.query(Booking).delete()
        db.query(Room).delete()
        db.query(Guest).delete()
        db.query(Hotel).delete()
        db.flush()

        for row in tables_data["hotels"]:
            db.add(Hotel(**row))
        db.flush()
        for row in tables_data["rooms"]:
            db.add(Room(**row))
        db.flush()
        for row in tables_data["guests"]:
            db.add(Guest(**row))
        db.flush()
        for row in tables_data["bookings"]:
            db.add(Booking(**row))
        db.merge(SystemMeta(key="seeded", value="1"))
        db.flush()

        sync_pg_sequence(db, "hotels", "hotel_id")
        sync_pg_sequence(db, "rooms", "room_id")
        sync_pg_sequence(db, "guests", "guest_id")
        sync_pg_sequence(db, "bookings", "booking_id")
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Failed to restore backup data: {exc}") from exc

    return {"restored": True, "message": "Database JSON backup validated and restored."}


@router.post("/restore")
async def restore_database(request: Request, db: Session = Depends(get_db)):
    raw_bytes = await request.body()
    if not raw_bytes or len(raw_bytes) < 20:
        raise HTTPException(status_code=400, detail="Uploaded backup file is empty or too small")

    if raw_bytes.lstrip().startswith(b"{"):
        return _restore_from_json(db, raw_bytes)

    if not db_module.is_sqlite():
        raise HTTPException(
            status_code=400,
            detail="Production PostgreSQL deployments accept JSON backups (.json) exported from this explorer.",
        )

    if not raw_bytes.startswith(b"SQLite format 3\x00"):
        raise HTTPException(
            status_code=400,
            detail="Invalid file format: uploaded file must be a valid SQLite 3 (.db) or JSON backup",
        )

    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp_path = Path(tmp.name)
    try:
        tmp.write(raw_bytes)
        tmp.close()

        check_conn = sqlite3.connect(str(tmp_path))
        try:
            integrity = check_conn.execute("PRAGMA integrity_check;").fetchone()
            if not integrity or integrity[0] != "ok":
                raise HTTPException(status_code=400, detail="SQLite integrity check failed")

            tables = {
                r[0]
                for r in check_conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            missing_tables = set(REQUIRED_APP_TABLES.keys()) - tables
            if missing_tables:
                raise HTTPException(
                    status_code=400,
                    detail=f"Backup is missing required tables: {', '.join(sorted(missing_tables))}",
                )

            for tbl, req_cols in REQUIRED_APP_TABLES.items():
                cols = {r[1] for r in check_conn.execute(f'PRAGMA table_info("{tbl}")').fetchall()}
                missing_cols = req_cols - cols
                if missing_cols:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Table '{tbl}' in backup is missing required columns: {', '.join(sorted(missing_cols))}",
                    )

            check_conn.execute("PRAGMA foreign_keys = ON;")
            fk_violations = check_conn.execute("PRAGMA foreign_key_check;").fetchall()
            if fk_violations:
                raise HTTPException(
                    status_code=400,
                    detail=f"Backup contains {len(fk_violations)} foreign key violation(s)",
                )
        except sqlite3.DatabaseError as exc:
            raise HTTPException(status_code=400, detail=f"Corrupt SQLite backup: {exc}") from exc
        finally:
            check_conn.close()

        target_path = db_module.get_db_path()
        db_module.engine.dispose()

        src_conn = sqlite3.connect(str(tmp_path))
        dst_conn = sqlite3.connect(str(target_path))
        try:
            src_conn.backup(dst_conn)
            dst_conn.execute("INSERT OR REPLACE INTO system_meta(key, value) VALUES ('seeded', '1')")
            dst_conn.commit()
        finally:
            dst_conn.close()
            src_conn.close()

        db_module.reset_engine(target_path)
        db_module.init_schema(db_module.engine)
        return {"restored": True, "message": "Database successfully validated and restored."}
    finally:
        tmp_path.unlink(missing_ok=True)
