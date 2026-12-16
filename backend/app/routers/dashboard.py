from __future__ import annotations

from datetime import date
from fastapi import APIRouter, Depends
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Booking, Guest, Hotel, Room

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("")
def get_dashboard(db: Session = Depends(get_db)):
    today_str = date.today().isoformat()

    total_hotels = db.scalar(select(func.count(Hotel.hotel_id))) or 0
    total_rooms = db.scalar(select(func.count(Room.room_id))) or 0
    active_rooms_count = db.scalar(select(func.count(Room.room_id)).where(Room.status == "Active")) or 0
    maintenance_rooms_count = total_rooms - active_rooms_count
    total_guests = db.scalar(select(func.count(Guest.guest_id))) or 0

    total_bookings = db.scalar(select(func.count(Booking.booking_id))) or 0
    active_bookings = (
        db.scalar(select(func.count(Booking.booking_id)).where(Booking.status != "Cancelled")) or 0
    )
    cancelled_bookings = (
        db.scalar(select(func.count(Booking.booking_id)).where(Booking.status == "Cancelled")) or 0
    )

    currently_occupied_rooms = (
        db.scalar(
            select(func.count(func.distinct(Booking.room_id))).where(
                Booking.status != "Cancelled",
                Booking.check_in_date <= today_str,
                Booking.check_out_date > today_str,
            )
        )
        or 0
    )
    available_rooms = max(0, active_rooms_count - currently_occupied_rooms)

    total_booking_revenue = round(
        float(
            db.scalar(
                select(func.coalesce(func.sum(Booking.total_amount), 0.0)).where(
                    Booking.status != "Cancelled"
                )
            )
            or 0.0
        ),
        2,
    )

    rev_rows = db.execute(
        select(
            Hotel.hotel_id,
            Hotel.name,
            Hotel.city,
            func.count(case((Booking.status != "Cancelled", 1))).label("active_bookings"),
            func.coalesce(
                func.sum(case((Booking.status != "Cancelled", Booking.total_amount), else_=0.0)),
                0.0,
            ).label("revenue"),
        )
        .outerjoin(Booking, Hotel.hotel_id == Booking.hotel_id)
        .group_by(Hotel.hotel_id, Hotel.name, Hotel.city)
        .order_by(Hotel.name.asc())
    ).all()

    revenue_by_hotel = [
        {
            "hotel_id": r.hotel_id,
            "hotel_name": r.name,
            "city": r.city,
            "active_bookings": int(r.active_bookings or 0),
            "revenue": round(float(r.revenue or 0.0), 2),
        }
        for r in rev_rows
    ]

    room_type_rows = db.execute(
        select(
            Room.room_type,
            func.count(Room.room_id).label("count"),
            func.coalesce(func.avg(Room.price), 0.0).label("avg_price"),
        )
        .group_by(Room.room_type)
        .order_by(func.count(Room.room_id).desc())
    ).all()

    rooms_by_type = [
        {
            "room_type": r.room_type,
            "count": int(r.count or 0),
            "avg_price": round(float(r.avg_price or 0.0), 2),
        }
        for r in room_type_rows
    ]

    status_rows = db.execute(
        select(
            Booking.status,
            func.count(Booking.booking_id).label("count"),
            func.coalesce(func.sum(Booking.total_amount), 0.0).label("total_amount"),
        ).group_by(Booking.status)
    ).all()

    bookings_by_status = [
        {
            "status": r.status,
            "count": int(r.count or 0),
            "total_amount": round(float(r.total_amount or 0.0), 2),
        }
        for r in status_rows
    ]

    recent_rows = db.execute(
        select(
            Booking.booking_id,
            Hotel.name.label("hotel_name"),
            Room.room_number,
            Guest.first_name,
            Guest.last_name,
            Booking.check_in_date,
            Booking.check_out_date,
            Booking.total_amount,
            Booking.status,
        )
        .join(Hotel, Booking.hotel_id == Hotel.hotel_id)
        .join(Room, Booking.room_id == Room.room_id)
        .join(Guest, Booking.guest_id == Guest.guest_id)
        .order_by(Booking.booking_id.desc())
        .limit(5)
    ).all()

    recent_bookings = [
        {
            "booking_id": r.booking_id,
            "hotel_name": r.hotel_name,
            "room_number": r.room_number,
            "guest_name": f"{r.first_name} {r.last_name}",
            "check_in_date": r.check_in_date,
            "check_out_date": r.check_out_date,
            "total_amount": round(float(r.total_amount), 2),
            "status": r.status,
        }
        for r in recent_rows
    ]

    return {
        "as_of_date": today_str,
        "total_hotels": int(total_hotels),
        "total_rooms": int(total_rooms),
        "active_rooms_count": int(active_rooms_count),
        "maintenance_rooms_count": int(maintenance_rooms_count),
        "total_guests": int(total_guests),
        "total_bookings": int(total_bookings),
        "active_bookings": int(active_bookings),
        "cancelled_bookings": int(cancelled_bookings),
        "currently_occupied_rooms": int(currently_occupied_rooms),
        "available_rooms": int(available_rooms),
        "total_booking_revenue": total_booking_revenue,
        "revenue_by_hotel": revenue_by_hotel,
        "rooms_by_type": rooms_by_type,
        "bookings_by_status": bookings_by_status,
        "recent_bookings": recent_bookings,
    }
