from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db, sync_pg_sequence
from ..models import Booking, Guest, Hotel, Room, utc_now_iso
from ..schemas import GuestCreate, GuestOut, GuestUpdate

router = APIRouter(prefix="/api/guests", tags=["guests"])


def _guest_to_out(db: Session, guest: Guest) -> GuestOut:
    stats = db.execute(
        select(
            func.count(Booking.booking_id).label("total"),
            func.count(case((Booking.status != "Cancelled", 1))).label("active"),
            func.coalesce(
                func.sum(case((Booking.status != "Cancelled", Booking.total_amount), else_=0.0)),
                0.0,
            ).label("spent"),
        ).where(Booking.guest_id == guest.guest_id)
    ).one()

    return GuestOut(
        guest_id=guest.guest_id,
        first_name=guest.first_name,
        last_name=guest.last_name,
        email=guest.email,
        phone=guest.phone,
        id_proof_number=guest.id_proof_number,
        nationality=guest.nationality,
        created_at=guest.created_at,
        total_bookings=int(stats.total or 0),
        active_bookings=int(stats.active or 0),
        total_spent=round(float(stats.spent or 0.0), 2),
    )


@router.get("", response_model=list[GuestOut])
def list_guests(search: Optional[str] = Query(default=None), db: Session = Depends(get_db)):
    stmt = select(Guest)
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Guest.first_name.ilike(term),
                Guest.last_name.ilike(term),
                (Guest.first_name + " " + Guest.last_name).ilike(term),
                Guest.email.ilike(term),
                Guest.phone.ilike(term),
                Guest.nationality.ilike(term),
            )
        )
    guests = db.scalars(stmt.order_by(Guest.guest_id.asc())).all()
    return [_guest_to_out(db, g) for g in guests]


@router.get("/{guest_id}")
def get_guest_details(guest_id: int, db: Session = Depends(get_db)):
    guest = db.get(Guest, guest_id)
    if not guest:
        raise HTTPException(status_code=404, detail=f"Guest #{guest_id} not found")

    bookings = db.execute(
        select(
            Booking.booking_id,
            Hotel.hotel_id,
            Hotel.name.label("hotel_name"),
            Room.room_id,
            Room.room_number,
            Room.room_type,
            Booking.check_in_date,
            Booking.check_out_date,
            Booking.nights,
            Booking.total_amount,
            Booking.status,
            Booking.notes,
            Booking.created_at,
        )
        .join(Hotel, Booking.hotel_id == Hotel.hotel_id)
        .join(Room, Booking.room_id == Room.room_id)
        .where(Booking.guest_id == guest_id)
        .order_by(Booking.check_in_date.desc(), Booking.booking_id.desc())
    ).all()

    return {
        "guest": _guest_to_out(db, guest),
        "bookings": [
            {
                "booking_id": b.booking_id,
                "hotel_id": b.hotel_id,
                "hotel_name": b.hotel_name,
                "room_id": b.room_id,
                "room_number": b.room_number,
                "room_type": b.room_type,
                "check_in_date": b.check_in_date,
                "check_out_date": b.check_out_date,
                "nights": b.nights,
                "total_amount": round(float(b.total_amount), 2),
                "status": b.status,
                "notes": b.notes,
                "created_at": b.created_at,
            }
            for b in bookings
        ],
    }


@router.post("", response_model=GuestOut, status_code=status.HTTP_201_CREATED)
def create_guest(payload: GuestCreate, db: Session = Depends(get_db)):
    if payload.guest_id is not None and db.get(Guest, payload.guest_id) is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Guest with primary key guest_id={payload.guest_id} already exists",
        )

    existing_email = db.scalar(select(Guest).where(func.lower(Guest.email) == payload.email.lower()))
    if existing_email:
        raise HTTPException(
            status_code=409,
            detail=f"A guest with email '{payload.email}' already exists (#{existing_email.guest_id})",
        )

    guest = Guest(
        first_name=payload.first_name,
        last_name=payload.last_name,
        email=payload.email,
        phone=payload.phone,
        id_proof_number=payload.id_proof_number,
        nationality=payload.nationality,
        created_at=utc_now_iso(),
    )
    if payload.guest_id is not None:
        guest.guest_id = payload.guest_id

    db.add(guest)
    try:
        db.flush()
        if payload.guest_id is not None:
            sync_pg_sequence(db, "guests", "guest_id")
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Database constraint error: {exc.orig}") from exc
    db.refresh(guest)
    return _guest_to_out(db, guest)


@router.put("/{guest_id}", response_model=GuestOut)
def update_guest(guest_id: int, payload: GuestUpdate, db: Session = Depends(get_db)):
    guest = db.get(Guest, guest_id)
    if not guest:
        raise HTTPException(status_code=404, detail=f"Guest #{guest_id} not found")

    dup_email = db.scalar(
        select(Guest).where(func.lower(Guest.email) == payload.email.lower(), Guest.guest_id != guest_id)
    )
    if dup_email:
        raise HTTPException(
            status_code=409,
            detail=f"Email '{payload.email}' is already registered to another guest",
        )

    guest.first_name = payload.first_name
    guest.last_name = payload.last_name
    guest.email = payload.email
    guest.phone = payload.phone
    guest.id_proof_number = payload.id_proof_number
    guest.nationality = payload.nationality

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Database constraint error: {exc.orig}") from exc
    db.refresh(guest)
    return _guest_to_out(db, guest)


@router.delete("/{guest_id}")
def delete_guest(guest_id: int, db: Session = Depends(get_db)):
    guest = db.get(Guest, guest_id)
    if not guest:
        raise HTTPException(status_code=404, detail=f"Guest #{guest_id} not found")

    booking_count = (
        db.scalar(select(func.count(Booking.booking_id)).where(Booking.guest_id == guest_id)) or 0
    )
    if booking_count > 0:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Cannot delete guest '{guest.first_name} {guest.last_name}' (#{guest_id}): "
                f"guest has {booking_count} dependent booking record(s)."
            ),
        )

    db.delete(guest)
    db.commit()
    return {
        "deleted": True,
        "guest_id": guest_id,
        "message": f"Guest '{guest.first_name} {guest.last_name}' deleted.",
    }
