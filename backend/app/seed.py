from __future__ import annotations

from datetime import date, timedelta
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .database import sync_pg_sequence
from .models import Booking, Guest, Hotel, Room, SystemMeta, utc_now_iso


def seed_if_needed(db: Session) -> bool:
    """Seed initial sample records strictly once when the database is brand new.

    Never resets, duplicates, or overwrites existing user data on subsequent restarts.
    Returns True if seeding was performed, False otherwise.
    """
    seeded_flag = db.get(SystemMeta, "seeded")
    if seeded_flag and seeded_flag.value == "1":
        return False

    has_any_data = (
        (db.scalar(select(func.count(Hotel.hotel_id))) or 0) > 0
        or (db.scalar(select(func.count(Room.room_id))) or 0) > 0
        or (db.scalar(select(func.count(Guest.guest_id))) or 0) > 0
        or (db.scalar(select(func.count(Booking.booking_id))) or 0) > 0
    )
    if has_any_data:
        db.merge(SystemMeta(key="seeded", value="1"))
        db.commit()
        return False

    now_iso = utc_now_iso()
    today = date.today()

    hotels = [
        Hotel(
            hotel_id=1,
            name="Grand Horizon Palace",
            city="Mumbai",
            address="14 Marine Drive, Nariman Point",
            rating=4.8,
            phone="+91-22-5550-1001",
            email="reservations@grandhorizon.example.com",
            created_at=now_iso,
        ),
        Hotel(
            hotel_id=2,
            name="Emerald Valley Resort",
            city="Bengaluru",
            address="88 MG Road, Indiranagar",
            rating=4.5,
            phone="+91-80-5550-2002",
            email="stay@emeraldvalley.example.com",
            created_at=now_iso,
        ),
        Hotel(
            hotel_id=3,
            name="Azure Bay Suites",
            city="Goa",
            address="205 Calangute Beach Road",
            rating=4.7,
            phone="+91-832-5550-3003",
            email="hello@azurebay.example.com",
            created_at=now_iso,
        ),
        Hotel(
            hotel_id=4,
            name="Royal Heritage Inn",
            city="Jaipur",
            address="42 Amer Fort Boulevard",
            rating=4.3,
            phone="+91-141-5550-4004",
            email="desk@royalheritage.example.com",
            created_at=now_iso,
        ),
    ]
    db.add_all(hotels)
    db.flush()

    rooms = [
        Room(room_id=1, hotel_id=1, room_number="101", room_type="Standard", price=4500.00, capacity=2, floor=1, amenities="Wi-Fi, AC, Smart TV", status="Active"),
        Room(room_id=2, hotel_id=1, room_number="202", room_type="Deluxe", price=7200.00, capacity=2, floor=2, amenities="Sea View, Wi-Fi, Mini Bar, Breakfast", status="Active"),
        Room(room_id=3, hotel_id=1, room_number="401", room_type="Suite", price=12500.00, capacity=4, floor=4, amenities="Panoramic Sea View, Lounge, Bathtub, Butler", status="Active"),
        Room(room_id=4, hotel_id=1, room_number="501", room_type="Penthouse", price=22000.00, capacity=6, floor=5, amenities="Private Terrace, Jacuzzi, Dining Room", status="Active"),
        Room(room_id=5, hotel_id=2, room_number="101", room_type="Standard", price=3800.00, capacity=2, floor=1, amenities="Garden View, Wi-Fi, Workspace", status="Active"),
        Room(room_id=6, hotel_id=2, room_number="205", room_type="Executive", price=8400.00, capacity=3, floor=2, amenities="Lounge Access, Ergonomic Desk, Espresso Machine", status="Active"),
        Room(room_id=7, hotel_id=2, room_number="303", room_type="Suite", price=11000.00, capacity=4, floor=3, amenities="Living Area, Balcony, Spa Discount", status="Active"),
        Room(room_id=8, hotel_id=3, room_number="104", room_type="Deluxe", price=6800.00, capacity=2, floor=1, amenities="Poolside Patio, Wi-Fi, Mini Fridge", status="Active"),
        Room(room_id=9, hotel_id=3, room_number="208", room_type="Suite", price=13500.00, capacity=4, floor=2, amenities="Oceanfront Balcony, Breakfast, Airport Transfer", status="Active"),
        Room(room_id=10, hotel_id=3, room_number="301", room_type="Standard", price=4200.00, capacity=2, floor=3, amenities="Wi-Fi, AC, Balcony", status="Active"),
        Room(room_id=11, hotel_id=4, room_number="102", room_type="Deluxe", price=5900.00, capacity=2, floor=1, amenities="Courtyard View, Heritage Decor, Wi-Fi", status="Active"),
        Room(room_id=12, hotel_id=4, room_number="201", room_type="Suite", price=9800.00, capacity=4, floor=2, amenities="Royal Canopy Bed, Sitting Room, Breakfast", status="Active"),
    ]
    db.add_all(rooms)
    db.flush()

    guests = [
        Guest(guest_id=1, first_name="Aarav", last_name="Sharma", email="aarav.sharma@example.com", phone="+91-98100-11001", id_proof_number="PASS-IN-88412", nationality="India", created_at=now_iso),
        Guest(guest_id=2, first_name="Priya", last_name="Nair", email="priya.nair@example.com", phone="+91-98100-22002", id_proof_number="PASS-IN-44319", nationality="India", created_at=now_iso),
        Guest(guest_id=3, first_name="Liam", last_name="Carter", email="liam.carter@example.com", phone="+1-415-555-0193", id_proof_number="PASS-US-77210", nationality="USA", created_at=now_iso),
        Guest(guest_id=4, first_name="Meera", last_name="Desai", email="meera.desai@example.com", phone="+91-98100-44004", id_proof_number="DL-MH-55910", nationality="India", created_at=now_iso),
        Guest(guest_id=5, first_name="Elena", last_name="Rossi", email="elena.rossi@example.com", phone="+39-02-5550-8812", id_proof_number="PASS-IT-61029", nationality="Italy", created_at=now_iso),
    ]
    db.add_all(guests)
    db.flush()

    def iso_offset(days: int) -> str:
        return (today + timedelta(days=days)).isoformat()

    bookings = [
        Booking(
            booking_id=1,
            hotel_id=1,
            room_id=2,
            guest_id=1,
            check_in_date=iso_offset(-1),
            check_out_date=iso_offset(2),
            nights=3,
            total_amount=round(7200.00 * 3, 2),
            status="Confirmed",
            notes="Early check-in requested",
            created_at=now_iso,
            updated_at=now_iso,
        ),
        Booking(
            booking_id=2,
            hotel_id=2,
            room_id=6,
            guest_id=2,
            check_in_date=iso_offset(0),
            check_out_date=iso_offset(3),
            nights=3,
            total_amount=round(8400.00 * 3, 2),
            status="Confirmed",
            notes="Business trip",
            created_at=now_iso,
            updated_at=now_iso,
        ),
        Booking(
            booking_id=3,
            hotel_id=3,
            room_id=9,
            guest_id=3,
            check_in_date=iso_offset(-2),
            check_out_date=iso_offset(2),
            nights=4,
            total_amount=round(13500.00 * 4, 2),
            status="Confirmed",
            notes="Airport pickup arranged",
            created_at=now_iso,
            updated_at=now_iso,
        ),
        Booking(
            booking_id=4,
            hotel_id=1,
            room_id=3,
            guest_id=5,
            check_in_date=iso_offset(5),
            check_out_date=iso_offset(9),
            nights=4,
            total_amount=round(12500.00 * 4, 2),
            status="Confirmed",
            notes="Anniversary stay",
            created_at=now_iso,
            updated_at=now_iso,
        ),
        Booking(
            booking_id=5,
            hotel_id=4,
            room_id=12,
            guest_id=4,
            check_in_date=iso_offset(7),
            check_out_date=iso_offset(10),
            nights=3,
            total_amount=round(9800.00 * 3, 2),
            status="Confirmed",
            notes="Heritage tour package",
            created_at=now_iso,
            updated_at=now_iso,
        ),
        Booking(
            booking_id=6,
            hotel_id=1,
            room_id=1,
            guest_id=4,
            check_in_date=iso_offset(1),
            check_out_date=iso_offset(4),
            nights=3,
            total_amount=round(4500.00 * 3, 2),
            status="Cancelled",
            notes="Cancelled by guest due to itinerary change",
            created_at=now_iso,
            updated_at=now_iso,
        ),
    ]
    db.add_all(bookings)
    db.merge(SystemMeta(key="seeded", value="1"))
    db.flush()

    sync_pg_sequence(db, "hotels", "hotel_id")
    sync_pg_sequence(db, "rooms", "room_id")
    sync_pg_sequence(db, "guests", "guest_id")
    sync_pg_sequence(db, "bookings", "booking_id")

    db.commit()
    return True
