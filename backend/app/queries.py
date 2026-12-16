from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any
from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class PredefinedQuery:
    id: int
    title: str
    description: str
    category: str
    is_write: bool
    sql: str


PREDEFINED_QUERIES: dict[int, PredefinedQuery] = {
    1: PredefinedQuery(
        id=1,
        title="Hotels Overview with Room Count & Average Price",
        description="Joins hotels with rooms using LEFT JOIN, counting total rooms and calculating average nightly rate per hotel.",
        category="Joins & Aggregation",
        is_write=False,
        sql=(
            "SELECT h.hotel_id, h.name AS hotel_name, h.city, h.rating,\n"
            "       COUNT(r.room_id) AS total_rooms,\n"
            "       ROUND(COALESCE(AVG(r.price), 0), 2) AS avg_room_price\n"
            "FROM hotels h\n"
            "LEFT JOIN rooms r ON h.hotel_id = r.hotel_id\n"
            "GROUP BY h.hotel_id, h.name, h.city, h.rating\n"
            "ORDER BY h.rating DESC, h.name ASC;"
        ),
    ),
    2: PredefinedQuery(
        id=2,
        title="Currently Available Active Rooms (Today)",
        description="Subquery finding all Active rooms not occupied today (check-in inclusive, check-out exclusive).",
        category="Subqueries & Availability",
        is_write=False,
        sql=(
            "SELECT r.room_id, h.name AS hotel_name, h.city, r.room_number,\n"
            "       r.room_type, r.price, r.capacity\n"
            "FROM rooms r\n"
            "JOIN hotels h ON r.hotel_id = h.hotel_id\n"
            "WHERE r.status = 'Active'\n"
            "  AND r.room_id NOT IN (\n"
            "    SELECT b.room_id FROM bookings b\n"
            "    WHERE b.status != 'Cancelled'\n"
            "      AND b.check_in_date <= DATE('now', 'localtime')\n"
            "      AND b.check_out_date > DATE('now', 'localtime')\n"
            "  )\n"
            "ORDER BY h.name ASC, r.price ASC;"
        ),
    ),
    3: PredefinedQuery(
        id=3,
        title="Active Bookings Full Itinerary Report",
        description="Multi-table JOIN across bookings, hotels, rooms, and guests for all non-cancelled reservations.",
        category="Multi-Table Joins",
        is_write=False,
        sql=(
            "SELECT b.booking_id, h.name AS hotel_name, r.room_number, r.room_type,\n"
            "       g.first_name || ' ' || g.last_name AS guest_name, g.email AS guest_email,\n"
            "       b.check_in_date, b.check_out_date, b.nights, b.total_amount, b.status\n"
            "FROM bookings b\n"
            "JOIN hotels h ON b.hotel_id = h.hotel_id\n"
            "JOIN rooms r ON b.room_id = r.room_id\n"
            "JOIN guests g ON b.guest_id = g.guest_id\n"
            "WHERE b.status != 'Cancelled'\n"
            "ORDER BY b.check_in_date DESC, b.booking_id DESC;"
        ),
    ),
    4: PredefinedQuery(
        id=4,
        title="Hotel Revenue & Booking Status Breakdown",
        description="Conditional aggregation showing active vs cancelled bookings and earned revenue per hotel.",
        category="Revenue Analytics",
        is_write=False,
        sql=(
            "SELECT h.hotel_id, h.name AS hotel_name, h.city,\n"
            "       COUNT(CASE WHEN b.status != 'Cancelled' THEN 1 END) AS active_bookings,\n"
            "       COUNT(CASE WHEN b.status = 'Cancelled' THEN 1 END) AS cancelled_bookings,\n"
            "       ROUND(COALESCE(SUM(CASE WHEN b.status != 'Cancelled' THEN b.total_amount ELSE 0 END), 0), 2) AS total_revenue\n"
            "FROM hotels h\n"
            "LEFT JOIN bookings b ON h.hotel_id = b.hotel_id\n"
            "GROUP BY h.hotel_id, h.name, h.city\n"
            "ORDER BY total_revenue DESC;"
        ),
    ),
    5: PredefinedQuery(
        id=5,
        title="Top Guests by Total Spend (HAVING Filter)",
        description="Aggregates guest stays and filters guests with positive active spending using GROUP BY and HAVING.",
        category="GROUP BY & HAVING",
        is_write=False,
        sql=(
            "SELECT g.guest_id, g.first_name || ' ' || g.last_name AS guest_name,\n"
            "       g.email, g.nationality,\n"
            "       COUNT(b.booking_id) AS total_bookings,\n"
            "       SUM(CASE WHEN b.status != 'Cancelled' THEN b.nights ELSE 0 END) AS total_nights,\n"
            "       ROUND(SUM(CASE WHEN b.status != 'Cancelled' THEN b.total_amount ELSE 0 END), 2) AS total_spent\n"
            "FROM guests g\n"
            "JOIN bookings b ON g.guest_id = b.guest_id\n"
            "GROUP BY g.guest_id, g.first_name, g.last_name, g.email, g.nationality\n"
            "HAVING total_spent > 0\n"
            "ORDER BY total_spent DESC;"
        ),
    ),
    6: PredefinedQuery(
        id=6,
        title="Room Type Pricing & Capacity Statistics",
        description="Computes MIN, AVG, MAX nightly price and total guest capacity grouped by room type.",
        category="Aggregation",
        is_write=False,
        sql=(
            "SELECT r.room_type,\n"
            "       COUNT(*) AS room_count,\n"
            "       ROUND(MIN(r.price), 2) AS min_price,\n"
            "       ROUND(AVG(r.price), 2) AS avg_price,\n"
            "       ROUND(MAX(r.price), 2) AS max_price,\n"
            "       SUM(r.capacity) AS total_guest_capacity\n"
            "FROM rooms r\n"
            "GROUP BY r.room_type\n"
            "ORDER BY avg_price DESC;"
        ),
    ),
    7: PredefinedQuery(
        id=7,
        title="Unbooked Rooms (Zero Booking History)",
        description="LEFT JOIN anti-pattern query identifying rooms that have never been booked.",
        category="Outer Joins",
        is_write=False,
        sql=(
            "SELECT r.room_id, h.name AS hotel_name, r.room_number, r.room_type, r.price\n"
            "FROM rooms r\n"
            "JOIN hotels h ON r.hotel_id = h.hotel_id\n"
            "LEFT JOIN bookings b ON r.room_id = b.room_id\n"
            "WHERE b.booking_id IS NULL\n"
            "ORDER BY h.name ASC, r.room_number ASC;"
        ),
    ),
    8: PredefinedQuery(
        id=8,
        title="Premium Rooms Priced Above Average",
        description="Scalar subquery comparing each room's price against the system-wide average room price.",
        category="Scalar Subqueries",
        is_write=False,
        sql=(
            "SELECT r.room_id, h.name AS hotel_name, r.room_number, r.room_type, r.price,\n"
            "       ROUND((SELECT AVG(price) FROM rooms), 2) AS overall_avg_price\n"
            "FROM rooms r\n"
            "JOIN hotels h ON r.hotel_id = h.hotel_id\n"
            "WHERE r.price > (SELECT AVG(price) FROM rooms)\n"
            "ORDER BY r.price DESC;"
        ),
    ),
    9: PredefinedQuery(
        id=9,
        title="Cancelled Bookings Audit Log",
        description="Lists all cancelled bookings with guest, room, hotel, and cancellation notes.",
        category="Audit & Reporting",
        is_write=False,
        sql=(
            "SELECT b.booking_id, h.name AS hotel_name, r.room_number,\n"
            "       g.first_name || ' ' || g.last_name AS guest_name,\n"
            "       b.check_in_date, b.check_out_date, b.total_amount, b.notes, b.updated_at\n"
            "FROM bookings b\n"
            "JOIN hotels h ON b.hotel_id = h.hotel_id\n"
            "JOIN rooms r ON b.room_id = r.room_id\n"
            "JOIN guests g ON b.guest_id = g.guest_id\n"
            "WHERE b.status = 'Cancelled'\n"
            "ORDER BY b.updated_at DESC;"
        ),
    ),
    10: PredefinedQuery(
        id=10,
        title="Increase All Room Prices by 5% (UPDATE)",
        description="Executes a real transactional UPDATE increasing every room's nightly price by 5% across the SQLite database.",
        category="Data Modification (DML)",
        is_write=True,
        sql="UPDATE rooms\nSET price = ROUND(price * 1.05, 2);",
    ),
}


def list_queries() -> list[PredefinedQuery]:
    return [PREDEFINED_QUERIES[k] for k in sorted(PREDEFINED_QUERIES.keys())]


def execute_predefined_query(db: Session, query_id: int, confirm_write: bool = False) -> dict[str, Any]:
    if query_id not in PREDEFINED_QUERIES:
        raise KeyError(f"Query ID {query_id} is not in the allowlisted queries (1-10)")

    q = PREDEFINED_QUERIES[query_id]
    if q.is_write and not confirm_write:
        raise PermissionError("Write query requires explicit confirmation (confirm_write=true)")

    start = time.perf_counter()
    try:
        if q.is_write:
            db.execute(text("BEGIN IMMEDIATE"))
            res = db.execute(text(q.sql))
            affected = res.rowcount if res.rowcount is not None and res.rowcount >= 0 else 0
            db.commit()

            # Fetch updated rooms snapshot to return concrete rows
            verify = db.execute(
                text(
                    "SELECT r.room_id, h.name AS hotel_name, r.room_number, r.room_type, r.price "
                    "FROM rooms r JOIN hotels h ON r.hotel_id = h.hotel_id "
                    "ORDER BY r.room_id ASC"
                )
            )
            columns = list(verify.keys())
            rows = [dict(row._mapping) for row in verify.fetchall()]
            elapsed_ms = round((time.perf_counter() - start) * 1000, 3)
            return {
                "query_id": q.id,
                "title": q.title,
                "sql": q.sql,
                "is_write": True,
                "status": "success",
                "columns": columns,
                "rows": rows,
                "row_count": len(rows),
                "affected_rows": affected,
                "execution_time_ms": elapsed_ms,
                "error": None,
            }

        res = db.execute(text(q.sql))
        columns = list(res.keys())
        rows = [dict(row._mapping) for row in res.fetchall()]
        elapsed_ms = round((time.perf_counter() - start) * 1000, 3)
        return {
            "query_id": q.id,
            "title": q.title,
            "sql": q.sql,
            "is_write": False,
            "status": "success",
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
            "affected_rows": 0,
            "execution_time_ms": elapsed_ms,
            "error": None,
        }
    except Exception as exc:
        db.rollback()
        elapsed_ms = round((time.perf_counter() - start) * 1000, 3)
        return {
            "query_id": q.id,
            "title": q.title,
            "sql": q.sql,
            "is_write": q.is_write,
            "status": "error",
            "columns": [],
            "rows": [],
            "row_count": 0,
            "affected_rows": 0,
            "execution_time_ms": elapsed_ms,
            "error": str(exc),
        }
