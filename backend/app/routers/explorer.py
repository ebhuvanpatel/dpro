from __future__ import annotations

import math
import sqlite3
import tempfile
from pathlib import Path
from typing import Any, Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from sqlalchemy import text
from sqlalchemy.orm import Session

from .. import database as db_module
from ..database import get_db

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
    rows = db.execute(
        text(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
            "ORDER BY name ASC"
        )
    ).fetchall()
    return [r[0] for r in rows]


@router.get("/schema")
def get_database_schema(db: Session = Depends(get_db)):
    table_names = _get_live_table_names(db)
    tables: list[dict[str, Any]] = []
    relationships: list[dict[str, Any]] = []

    for tbl in table_names:
        cols_raw = db.execute(text(f'PRAGMA table_info("{tbl}")')).fetchall()
        fks_raw = db.execute(text(f'PRAGMA foreign_key_list("{tbl}")')).fetchall()
        row_count = db.execute(text(f'SELECT COUNT(*) FROM "{tbl}"')).scalar() or 0

        fk_by_col = {
            fk[3]: {
                "target_table": fk[2],
                "target_column": fk[4],
                "on_delete": fk[6],
                "on_update": fk[5],
            }
            for fk in fks_raw
        }

        columns = []
        primary_keys = []
        for col in cols_raw:
            col_name = col[1]
            is_pk = bool(col[5])
            if is_pk:
                primary_keys.append(col_name)
            fk_info = fk_by_col.get(col_name)
            columns.append(
                {
                    "cid": col[0],
                    "name": col_name,
                    "type": col[2],
                    "notnull": bool(col[3]),
                    "default_value": col[4],
                    "is_primary_key": is_pk,
                    "foreign_key": fk_info,
                }
            )

        foreign_keys = [
            {
                "id": fk[0],
                "from_table": tbl,
                "from_column": fk[3],
                "to_table": fk[2],
                "to_column": fk[4],
                "on_delete": fk[6],
            }
            for fk in fks_raw
        ]
        relationships.extend(foreign_keys)

        tables.append(
            {
                "name": tbl,
                "row_count": int(row_count),
                "primary_keys": primary_keys,
                "columns": columns,
                "foreign_keys": foreign_keys,
            }
        )

    return {
        "database_path": str(db_module.get_db_path()),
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

    cols_raw = db.execute(text(f'PRAGMA table_info("{table_name}")')).fetchall()
    col_names = [c[1] for c in cols_raw]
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
        likes = " OR ".join([f'CAST("{c}" AS TEXT) LIKE :term' for c in col_names])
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


@router.get("/backup")
def backup_database():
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


@router.post("/restore")
async def restore_database(request: Request):
    raw_bytes = await request.body()
    if not raw_bytes or len(raw_bytes) < 100:
        raise HTTPException(status_code=400, detail="Uploaded backup file is empty or too small")

    if not raw_bytes.startswith(b"SQLite format 3\x00"):
        raise HTTPException(
            status_code=400,
            detail="Invalid file format: uploaded file is not a valid SQLite 3 database",
        )

    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp_path = Path(tmp.name)
    try:
        tmp.write(raw_bytes)
        tmp.close()

        # Validate SQLite integrity, schema, and foreign keys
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

        # Restore safely via SQLite online backup API into the active DB path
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
