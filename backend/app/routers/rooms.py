from __future__ import annotations

from datetime import date
from typing import Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db, sync_pg_sequence
from ..models import Booking, Guest, Hotel, Room
from ..schemas import RoomCreate, RoomOut, RoomPricePatch, RoomUpdate

router = APIRouter(prefix="/api/rooms", tags=["rooms"])


def _room_to_out(
    db: Session,
    room: Room,
    hotel: Hotel | None = None,
    check_in: Optional[str] = None,
    check_out: Optional[str] = None,
) -> RoomOut:
    h = hotel or db.get(Hotel, room.hotel_id)
    booking_count = (
        db.scalar(select(func.count(Booking.booking_id)).where(Booking.room_id == room.room_id)) or 0
    )

    is_available: Optional[bool] = None
    if check_in and check_out:
        if room.status != "Active":
            is_available = False
        else:
            conflict = db.scalar(
                select(func.count(Booking.booking_id)).where(
                    Booking.room_id == room.room_id,
                    Booking.status != "Cancelled",
                    Booking.check_in_date < check_out,
                    Booking.check_out_date > check_in,
                )
            )
            is_available = (conflict or 0) == 0

    return RoomOut(
        room_id=room.room_id,
        hotel_id=room.hotel_id,
        hotel_name=h.name if h else "",
        hotel_city=h.city if h else "",
        room_number=room.room_number,
        room_type=room.room_type,
        price=round(float(room.price), 2),
        capacity=room.capacity,
        floor=room.floor,
        amenities=room.amenities,
        status=room.status,
        is_available_for_dates=is_available,
        booking_count=int(booking_count),
    )


@router.get("", response_model=list[RoomOut])
def list_rooms(
    search: Optional[str] = Query(default=None),
    hotel_id: Optional[int] = Query(default=None, ge=1),
    room_type: Optional[str] = Query(default=None),
    min_price: Optional[float] = Query(default=None, ge=0),
    max_price: Optional[float] = Query(default=None, ge=0),
    sort_by: Literal["room_id", "price_asc", "price_desc", "room_number"] = Query(default="room_id"),
    check_in: Optional[str] = Query(default=None),
    check_out: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    ci_str: Optional[str] = None
    co_str: Optional[str] = None
    if (check_in and not check_out) or (check_out and not check_in):
        raise HTTPException(
            status_code=422,
            detail="Both check_in and check_out dates must be provided together to check availability.",
        )
    if check_in and check_out:
        try:
            ci = date.fromisoformat(check_in.strip())
            co = date.fromisoformat(check_out.strip())
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Dates must be valid YYYY-MM-DD format") from exc
        if co <= ci:
            raise HTTPException(
                status_code=422, detail="check_out date must be strictly after check_in date"
            )
        ci_str = ci.isoformat()
        co_str = co.isoformat()

    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(status_code=422, detail="min_price cannot exceed max_price")

    stmt = select(Room).join(Hotel, Room.hotel_id == Hotel.hotel_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Room.room_number.ilike(term),
                Room.amenities.ilike(term),
                Hotel.name.ilike(term),
            )
        )
    if hotel_id is not None:
        stmt = stmt.where(Room.hotel_id == hotel_id)
    if room_type and room_type.strip():
        stmt = stmt.where(Room.room_type == room_type.strip())
    if min_price is not None:
        stmt = stmt.where(Room.price >= min_price)
    if max_price is not None:
        stmt = stmt.where(Room.price <= max_price)

    if sort_by == "price_asc":
        stmt = stmt.order_by(Room.price.asc(), Room.room_id.asc())
    elif sort_by == "price_desc":
        stmt = stmt.order_by(Room.price.desc(), Room.room_id.asc())
    elif sort_by == "room_number":
        stmt = stmt.order_by(Room.room_number.asc(), Room.room_id.asc())
    else:
        stmt = stmt.order_by(Room.room_id.asc())

    rooms = db.scalars(stmt).all()
    hotels_map = {h.hotel_id: h for h in db.scalars(select(Hotel)).all()}
    return [_room_to_out(db, r, hotels_map.get(r.hotel_id), ci_str, co_str) for r in rooms]


@router.get("/{room_id}")
def get_room_details(room_id: int, db: Session = Depends(get_db)):
    room = db.get(Room, room_id)
    if not room:
        raise HTTPException(status_code=404, detail=f"Room #{room_id} not found")

    today_str = date.today().isoformat()
    out = _room_to_out(db, room, check_in=today_str, check_out=date.fromordinal(date.today().toordinal() + 1).isoformat())

    history = db.execute(
        select(
            Booking.booking_id,
            Guest.guest_id,
            Guest.first_name,
            Guest.last_name,
            Guest.email,
            Booking.check_in_date,
            Booking.check_out_date,
            Booking.nights,
            Booking.total_amount,
            Booking.status,
            Booking.created_at,
        )
        .join(Guest, Booking.guest_id == Guest.guest_id)
        .where(Booking.room_id == room_id)
        .order_by(Booking.check_in_date.desc(), Booking.booking_id.desc())
    ).all()

    return {
        "room": out,
        "booking_history": [
            {
                "booking_id": b.booking_id,
                "guest_id": b.guest_id,
                "guest_name": f"{b.first_name} {b.last_name}",
                "guest_email": b.email,
                "check_in_date": b.check_in_date,
                "check_out_date": b.check_out_date,
                "nights": b.nights,
                "total_amount": round(float(b.total_amount), 2),
                "status": b.status,
                "created_at": b.created_at,
            }
            for b in history
        ],
    }


@router.post("", response_model=RoomOut, status_code=status.HTTP_201_CREATED)
def create_room(payload: RoomCreate, db: Session = Depends(get_db)):
    hotel = db.get(Hotel, payload.hotel_id)
    if not hotel:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid hotel reference: hotel_id={payload.hotel_id} does not exist",
        )

    if payload.room_id is not None and db.get(Room, payload.room_id) is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Room with primary key room_id={payload.room_id} already exists",
        )

    existing_num = db.scalar(
        select(Room).where(Room.hotel_id == payload.hotel_id, Room.room_number == payload.room_number)
    )
    if existing_num:
        raise HTTPException(
            status_code=409,
            detail=f"Room number '{payload.room_number}' already exists in hotel '{hotel.name}'",
        )

    room = Room(
        hotel_id=payload.hotel_id,
        room_number=payload.room_number,
        room_type=payload.room_type,
        price=payload.price,
        capacity=payload.capacity,
        floor=payload.floor,
        amenities=payload.amenities,
        status=payload.status,
    )
    if payload.room_id is not None:
        room.room_id = payload.room_id

    db.add(room)
    try:
        db.flush()
        if payload.room_id is not None:
            sync_pg_sequence(db, "rooms", "room_id")
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Database constraint error: {exc.orig}") from exc
    db.refresh(room)
    return _room_to_out(db, room, hotel)


@router.put("/{room_id}", response_model=RoomOut)
def update_room(room_id: int, payload: RoomUpdate, db: Session = Depends(get_db)):
    room = db.get(Room, room_id)
    if not room:
        raise HTTPException(status_code=404, detail=f"Room #{room_id} not found")

    hotel = db.get(Hotel, payload.hotel_id)
    if not hotel:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid hotel reference: hotel_id={payload.hotel_id} does not exist",
        )

    duplicate = db.scalar(
        select(Room).where(
            Room.hotel_id == payload.hotel_id,
            Room.room_number == payload.room_number,
            Room.room_id != room_id,
        )
    )
    if duplicate:
        raise HTTPException(
            status_code=409,
            detail=f"Room number '{payload.room_number}' already exists in hotel '{hotel.name}'",
        )

    room.hotel_id = payload.hotel_id
    room.room_number = payload.room_number
    room.room_type = payload.room_type
    room.price = payload.price
    room.capacity = payload.capacity
    room.floor = payload.floor
    room.amenities = payload.amenities
    room.status = payload.status

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Database constraint error: {exc.orig}") from exc
    db.refresh(room)
    return _room_to_out(db, room, hotel)


@router.patch("/{room_id}/price", response_model=RoomOut)
def update_room_price(room_id: int, payload: RoomPricePatch, db: Session = Depends(get_db)):
    room = db.get(Room, room_id)
    if not room:
        raise HTTPException(status_code=404, detail=f"Room #{room_id} not found")
    room.price = payload.price
    db.commit()
    db.refresh(room)
    return _room_to_out(db, room)


@router.delete("/{room_id}")
def delete_room(room_id: int, db: Session = Depends(get_db)):
    room = db.get(Room, room_id)
    if not room:
        raise HTTPException(status_code=404, detail=f"Room #{room_id} not found")

    booking_count = (
        db.scalar(select(func.count(Booking.booking_id)).where(Booking.room_id == room_id)) or 0
    )
    if booking_count > 0:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Cannot delete room '{room.room_number}' (#{room_id}): "
                f"it is referenced by {booking_count} booking record(s)."
            ),
        )

    db.delete(room)
    db.commit()
    return {"deleted": True, "room_id": room_id, "message": f"Room '{room.room_number}' deleted."}
