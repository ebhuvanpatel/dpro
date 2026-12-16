from __future__ import annotations

from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db, sync_pg_sequence
from ..models import Booking, Guest, Hotel, Room, utc_now_iso
from ..schemas import HotelCreate, HotelOut, HotelUpdate

router = APIRouter(prefix="/api/hotels", tags=["hotels"])


def _hotel_to_out(db: Session, hotel: Hotel) -> HotelOut:
    room_count = db.scalar(select(func.count(Room.room_id)).where(Room.hotel_id == hotel.hotel_id)) or 0
    stats = db.execute(
        select(
            func.count(case((Booking.status != "Cancelled", 1))).label("active_cnt"),
            func.coalesce(
                func.sum(case((Booking.status != "Cancelled", Booking.total_amount), else_=0.0)),
                0.0,
            ).label("revenue"),
        ).where(Booking.hotel_id == hotel.hotel_id)
    ).one()
    return HotelOut(
        hotel_id=hotel.hotel_id,
        name=hotel.name,
        city=hotel.city,
        address=hotel.address,
        rating=float(hotel.rating),
        phone=hotel.phone,
        email=hotel.email,
        created_at=hotel.created_at,
        room_count=int(room_count),
        active_bookings_count=int(stats.active_cnt or 0),
        total_revenue=round(float(stats.revenue or 0.0), 2),
    )


@router.get("/cities", response_model=list[str])
def list_cities(db: Session = Depends(get_db)):
    rows = db.scalars(select(func.distinct(Hotel.city)).order_by(Hotel.city.asc())).all()
    return list(rows)


@router.get("", response_model=list[HotelOut])
def list_hotels(
    search: Optional[str] = Query(default=None),
    city: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = select(Hotel)
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Hotel.name.ilike(term),
                Hotel.city.ilike(term),
                Hotel.address.ilike(term),
            )
        )
    if city and city.strip():
        stmt = stmt.where(func.lower(Hotel.city) == city.strip().lower())

    hotels = db.scalars(stmt.order_by(Hotel.hotel_id.asc())).all()
    return [_hotel_to_out(db, h) for h in hotels]


@router.get("/{hotel_id}")
def get_hotel_details(hotel_id: int, db: Session = Depends(get_db)):
    hotel = db.get(Hotel, hotel_id)
    if not hotel:
        raise HTTPException(status_code=404, detail=f"Hotel #{hotel_id} not found")

    today_str = date.today().isoformat()
    rooms = db.scalars(
        select(Room).where(Room.hotel_id == hotel_id).order_by(Room.room_number.asc())
    ).all()

    booking_stats = db.execute(
        select(
            func.count(Booking.booking_id).label("total"),
            func.count(case((Booking.status != "Cancelled", 1))).label("active"),
            func.count(case((Booking.status == "Cancelled", 1))).label("cancelled"),
            func.coalesce(
                func.sum(case((Booking.status != "Cancelled", Booking.total_amount), else_=0.0)),
                0.0,
            ).label("revenue"),
        ).where(Booking.hotel_id == hotel_id)
    ).one()

    occupied_today = (
        db.scalar(
            select(func.count(func.distinct(Booking.room_id))).where(
                Booking.hotel_id == hotel_id,
                Booking.status != "Cancelled",
                Booking.check_in_date <= today_str,
                Booking.check_out_date > today_str,
            )
        )
        or 0
    )

    recent_bookings = db.execute(
        select(
            Booking.booking_id,
            Room.room_number,
            Guest.first_name,
            Guest.last_name,
            Booking.check_in_date,
            Booking.check_out_date,
            Booking.nights,
            Booking.total_amount,
            Booking.status,
        )
        .join(Room, Booking.room_id == Room.room_id)
        .join(Guest, Booking.guest_id == Guest.guest_id)
        .where(Booking.hotel_id == hotel_id)
        .order_by(Booking.booking_id.desc())
        .limit(10)
    ).all()

    return {
        "hotel": _hotel_to_out(db, hotel),
        "rooms": [
            {
                "room_id": r.room_id,
                "hotel_id": r.hotel_id,
                "room_number": r.room_number,
                "room_type": r.room_type,
                "price": float(r.price),
                "capacity": r.capacity,
                "floor": r.floor,
                "amenities": r.amenities,
                "status": r.status,
            }
            for r in rooms
        ],
        "statistics": {
            "total_rooms": len(rooms),
            "occupied_today": int(occupied_today),
            "total_bookings": int(booking_stats.total or 0),
            "active_bookings": int(booking_stats.active or 0),
            "cancelled_bookings": int(booking_stats.cancelled or 0),
            "total_revenue": round(float(booking_stats.revenue or 0.0), 2),
        },
        "recent_bookings": [
            {
                "booking_id": b.booking_id,
                "room_number": b.room_number,
                "guest_name": f"{b.first_name} {b.last_name}",
                "check_in_date": b.check_in_date,
                "check_out_date": b.check_out_date,
                "nights": b.nights,
                "total_amount": round(float(b.total_amount), 2),
                "status": b.status,
            }
            for b in recent_bookings
        ],
    }


@router.post("", response_model=HotelOut, status_code=status.HTTP_201_CREATED)
def create_hotel(payload: HotelCreate, db: Session = Depends(get_db)):
    if payload.hotel_id is not None and db.get(Hotel, payload.hotel_id) is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Hotel with primary key hotel_id={payload.hotel_id} already exists",
        )

    hotel = Hotel(
        name=payload.name,
        city=payload.city,
        address=payload.address,
        rating=payload.rating,
        phone=payload.phone,
        email=payload.email,
        created_at=utc_now_iso(),
    )
    if payload.hotel_id is not None:
        hotel.hotel_id = payload.hotel_id

    db.add(hotel)
    try:
        db.flush()
        if payload.hotel_id is not None:
            sync_pg_sequence(db, "hotels", "hotel_id")
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Database constraint error: {exc.orig}") from exc
    db.refresh(hotel)
    return _hotel_to_out(db, hotel)


@router.put("/{hotel_id}", response_model=HotelOut)
def update_hotel(hotel_id: int, payload: HotelUpdate, db: Session = Depends(get_db)):
    hotel = db.get(Hotel, hotel_id)
    if not hotel:
        raise HTTPException(status_code=404, detail=f"Hotel #{hotel_id} not found")

    hotel.name = payload.name
    hotel.city = payload.city
    hotel.address = payload.address
    hotel.rating = payload.rating
    hotel.phone = payload.phone
    hotel.email = payload.email

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Database constraint error: {exc.orig}") from exc
    db.refresh(hotel)
    return _hotel_to_out(db, hotel)


@router.delete("/{hotel_id}")
def delete_hotel(hotel_id: int, db: Session = Depends(get_db)):
    hotel = db.get(Hotel, hotel_id)
    if not hotel:
        raise HTTPException(status_code=404, detail=f"Hotel #{hotel_id} not found")

    room_count = db.scalar(select(func.count(Room.room_id)).where(Room.hotel_id == hotel_id)) or 0
    booking_count = db.scalar(select(func.count(Booking.booking_id)).where(Booking.hotel_id == hotel_id)) or 0

    if room_count > 0 or booking_count > 0:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Cannot delete hotel '{hotel.name}' (#{hotel_id}): "
                f"it has {room_count} associated room(s) and {booking_count} booking record(s). "
                "Delete dependent rooms/bookings first."
            ),
        )

    db.delete(hotel)
    db.commit()
    return {"deleted": True, "hotel_id": hotel_id, "message": f"Hotel '{hotel.name}' deleted."}
