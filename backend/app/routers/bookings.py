from __future__ import annotations

import csv
import io
from contextlib import contextmanager
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import database as db_module
from ..database import get_db, sync_pg_sequence
from ..models import Booking, Guest, Hotel, Room, utc_now_iso
from ..schemas import BookingCancelRequest, BookingCreate, BookingOut

router = APIRouter(prefix="/api/bookings", tags=["bookings"])


@contextmanager
def _write_tx():
    """Open a write-serialized transaction for both SQLite (BEGIN IMMEDIATE) and PostgreSQL."""
    if db_module.is_sqlite():
        with db_module.engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            conn.exec_driver_sql("BEGIN IMMEDIATE")
            tx_session = Session(bind=conn, autoflush=False, autocommit=False, expire_on_commit=False)
            try:
                yield tx_session
                conn.exec_driver_sql("COMMIT")
            except Exception:
                conn.exec_driver_sql("ROLLBACK")
                raise
            finally:
                tx_session.close()
    else:
        with db_module.engine.begin() as conn:
            tx_session = Session(bind=conn, autoflush=False, autocommit=False, expire_on_commit=False)
            try:
                yield tx_session
            finally:
                tx_session.close()


def _booking_to_out(
    b: Booking,
    hotel: Hotel | None = None,
    room: Room | None = None,
    guest: Guest | None = None,
) -> BookingOut:
    return BookingOut(
        booking_id=b.booking_id,
        hotel_id=b.hotel_id,
        hotel_name=hotel.name if hotel else "",
        room_id=b.room_id,
        room_number=room.room_number if room else "",
        room_type=room.room_type if room else "",
        room_price=round(float(room.price), 2) if room else 0.0,
        guest_id=b.guest_id,
        guest_name=f"{guest.first_name} {guest.last_name}" if guest else "",
        guest_email=guest.email if guest else "",
        check_in_date=b.check_in_date,
        check_out_date=b.check_out_date,
        nights=b.nights,
        total_amount=round(float(b.total_amount), 2),
        status=b.status,
        notes=b.notes,
        created_at=b.created_at,
        updated_at=b.updated_at,
    )


def _query_filtered_bookings(
    db: Session,
    hotel_id: Optional[int] = None,
    guest_id: Optional[int] = None,
    room_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    search: Optional[str] = None,
) -> list[BookingOut]:
    stmt = (
        select(Booking, Hotel, Room, Guest)
        .join(Hotel, Booking.hotel_id == Hotel.hotel_id)
        .join(Room, Booking.room_id == Room.room_id)
        .join(Guest, Booking.guest_id == Guest.guest_id)
    )
    if hotel_id is not None:
        stmt = stmt.where(Booking.hotel_id == hotel_id)
    if guest_id is not None:
        stmt = stmt.where(Booking.guest_id == guest_id)
    if room_id is not None:
        stmt = stmt.where(Booking.room_id == room_id)
    if status_filter and status_filter.strip():
        stmt = stmt.where(Booking.status == status_filter.strip())
    if from_date and from_date.strip():
        try:
            date.fromisoformat(from_date.strip())
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="from_date must be YYYY-MM-DD") from exc
        stmt = stmt.where(Booking.check_out_date > from_date.strip())
    if to_date and to_date.strip():
        try:
            date.fromisoformat(to_date.strip())
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="to_date must be YYYY-MM-DD") from exc
        stmt = stmt.where(Booking.check_in_date < to_date.strip())
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Hotel.name.ilike(term),
                Room.room_number.ilike(term),
                Guest.first_name.ilike(term),
                Guest.last_name.ilike(term),
                (Guest.first_name + " " + Guest.last_name).ilike(term),
                Guest.email.ilike(term),
            )
        )

    rows = db.execute(stmt.order_by(Booking.booking_id.desc())).all()
    return [_booking_to_out(b, h, r, g) for b, h, r, g in rows]


@router.get("", response_model=list[BookingOut])
def list_bookings(
    hotel_id: Optional[int] = Query(default=None, ge=1),
    guest_id: Optional[int] = Query(default=None, ge=1),
    room_id: Optional[int] = Query(default=None, ge=1),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    from_date: Optional[str] = Query(default=None),
    to_date: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    return _query_filtered_bookings(
        db,
        hotel_id=hotel_id,
        guest_id=guest_id,
        room_id=room_id,
        status_filter=status_filter,
        from_date=from_date,
        to_date=to_date,
        search=search,
    )


@router.get("/export")
def export_bookings_csv(
    hotel_id: Optional[int] = Query(default=None, ge=1),
    guest_id: Optional[int] = Query(default=None, ge=1),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    from_date: Optional[str] = Query(default=None),
    to_date: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    items = _query_filtered_bookings(
        db,
        hotel_id=hotel_id,
        guest_id=guest_id,
        status_filter=status_filter,
        from_date=from_date,
        to_date=to_date,
        search=search,
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "booking_id",
            "hotel_name",
            "room_number",
            "room_type",
            "guest_name",
            "guest_email",
            "check_in_date",
            "check_out_date",
            "nights",
            "total_amount",
            "status",
            "notes",
            "created_at",
        ]
    )
    for b in items:
        writer.writerow(
            [
                b.booking_id,
                b.hotel_name,
                b.room_number,
                b.room_type,
                b.guest_name,
                b.guest_email,
                b.check_in_date,
                b.check_out_date,
                b.nights,
                b.total_amount,
                b.status,
                b.notes,
                b.created_at,
            ]
        )

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="bookings_export.csv"'},
    )


@router.get("/{booking_id}", response_model=BookingOut)
def get_booking(booking_id: int, db: Session = Depends(get_db)):
    row = db.execute(
        select(Booking, Hotel, Room, Guest)
        .join(Hotel, Booking.hotel_id == Hotel.hotel_id)
        .join(Room, Booking.room_id == Room.room_id)
        .join(Guest, Booking.guest_id == Guest.guest_id)
        .where(Booking.booking_id == booking_id)
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail=f"Booking #{booking_id} not found")
    b, h, r, g = row
    return _booking_to_out(b, h, r, g)


@router.post("", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def create_booking(payload: BookingCreate):
    """Create a booking inside a serialized transaction (BEGIN IMMEDIATE on SQLite, FOR UPDATE on PostgreSQL)."""
    ci = date.fromisoformat(payload.check_in_date)
    co = date.fromisoformat(payload.check_out_date)
    nights = (co - ci).days

    try:
        with _write_tx() as tx_session:
            if payload.booking_id is not None and tx_session.get(Booking, payload.booking_id) is not None:
                raise HTTPException(
                    status_code=409,
                    detail=f"Booking with primary key booking_id={payload.booking_id} already exists",
                )

            hotel = tx_session.get(Hotel, payload.hotel_id)
            if not hotel:
                raise HTTPException(
                    status_code=404,
                    detail=f"Invalid hotel reference: hotel_id={payload.hotel_id} does not exist",
                )

            room_stmt = select(Room).where(Room.room_id == payload.room_id)
            if not db_module.is_sqlite():
                room_stmt = room_stmt.with_for_update()
            room = tx_session.scalar(room_stmt)
            if not room:
                raise HTTPException(
                    status_code=404,
                    detail=f"Invalid room reference: room_id={payload.room_id} does not exist",
                )

            if room.hotel_id != hotel.hotel_id:
                raise HTTPException(
                    status_code=400,
                    detail=f"Room #{room.room_id} ({room.room_number}) does not belong to hotel '{hotel.name}'",
                )

            if room.status != "Active":
                raise HTTPException(
                    status_code=409,
                    detail=f"Room {room.room_number} is currently marked '{room.status}' and cannot be booked",
                )

            guest = tx_session.get(Guest, payload.guest_id)
            if not guest:
                raise HTTPException(
                    status_code=404,
                    detail=f"Missing guest: guest_id={payload.guest_id} does not exist",
                )

            overlapping = tx_session.scalar(
                select(Booking).where(
                    Booking.room_id == room.room_id,
                    Booking.status != "Cancelled",
                    Booking.check_in_date < payload.check_out_date,
                    Booking.check_out_date > payload.check_in_date,
                )
            )
            if overlapping is not None:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Room {room.room_number} is already booked from "
                        f"{overlapping.check_in_date} to {overlapping.check_out_date} "
                        f"(Booking #{overlapping.booking_id})"
                    ),
                )

            now_iso = utc_now_iso()
            total_amount = round(nights * float(room.price), 2)
            booking = Booking(
                hotel_id=hotel.hotel_id,
                room_id=room.room_id,
                guest_id=guest.guest_id,
                check_in_date=payload.check_in_date,
                check_out_date=payload.check_out_date,
                nights=nights,
                total_amount=total_amount,
                status="Confirmed",
                notes=payload.notes,
                created_at=now_iso,
                updated_at=now_iso,
            )
            if payload.booking_id is not None:
                booking.booking_id = payload.booking_id

            tx_session.add(booking)
            tx_session.flush()
            if payload.booking_id is not None:
                sync_pg_sequence(tx_session, "bookings", "booking_id")
            return _booking_to_out(booking, hotel, room, guest)
    except IntegrityError as exc:
        raise HTTPException(status_code=409, detail=f"Database constraint error: {exc.orig}") from exc


@router.post("/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(booking_id: int, payload: Optional[BookingCancelRequest] = None):
    with _write_tx() as tx_session:
        stmt = select(Booking).where(Booking.booking_id == booking_id)
        if not db_module.is_sqlite():
            stmt = stmt.with_for_update()
        booking = tx_session.scalar(stmt)
        if not booking:
            raise HTTPException(status_code=404, detail=f"Booking #{booking_id} not found")

        if booking.status == "Cancelled":
            raise HTTPException(
                status_code=409,
                detail=f"Booking #{booking_id} is already cancelled",
            )

        booking.status = "Cancelled"
        booking.updated_at = utc_now_iso()
        reason = payload.reason.strip() if payload and payload.reason else ""
        if reason:
            booking.notes = f"{booking.notes} | Cancelled: {reason}".strip(" |")

        hotel = tx_session.get(Hotel, booking.hotel_id)
        room = tx_session.get(Room, booking.room_id)
        guest = tx_session.get(Guest, booking.guest_id)

        tx_session.flush()
        return _booking_to_out(booking, hotel, room, guest)
