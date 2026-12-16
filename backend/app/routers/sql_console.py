from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..queries import execute_predefined_query, list_queries
from ..schemas import SqlExecuteRequest, SqlExecuteResult, SqlQueryMeta

router = APIRouter(prefix="/api/sql", tags=["sql"])


@router.get("/queries", response_model=list[SqlQueryMeta])
def get_allowlisted_queries():
    return [
        SqlQueryMeta(
            id=q.id,
            title=q.title,
            description=q.description,
            category=q.category,
            is_write=q.is_write,
            sql=q.sql,
        )
        for q in list_queries()
    ]


@router.post("/execute/{query_id}", response_model=SqlExecuteResult)
def run_allowlisted_query(
    query_id: int,
    payload: SqlExecuteRequest = SqlExecuteRequest(),
    db: Session = Depends(get_db),
):
    try:
        result = execute_predefined_query(db, query_id, confirm_write=payload.confirm_write)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return SqlExecuteResult(**result)
