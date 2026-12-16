from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import CheckConstraint, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class SystemMeta(Base):
    __tablename__ = "system_meta"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)


class Hotel(Base):
    __tablename__ = "hotels"
    __table_args__ = (
        CheckConstraint("rating >= 1.0 AND rating <= 5.0", name="ck_hotels_rating_range"),
        CheckConstraint("length(trim(name)) > 0", name="ck_hotels_name_nonempty"),
        CheckConstraint("length(trim(city)) > 0", name="ck_hotels_city_nonempty"),
    )

    hotel_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    rating: Mapped[float] = mapped_column(Float, nullable=False, default=4.0)
    phone: Mapped[str] = mapped_column(String(40), nullable=False)
    email: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=utc_now_iso)

    rooms: Mapped[list["Room"]] = relationship("Room", back_populates="hotel", passive_deletes=True)
    bookings: Mapped[list["Booking"]] = relationship("Booking", back_populates="hotel", passive_deletes=True)


class Room(Base):
    __tablename__ = "rooms"
    __table_args__ = (
        UniqueConstraint("hotel_id", "room_number", name="uq_rooms_hotel_room_number"),
        CheckConstraint("price > 0", name="ck_rooms_price_positive"),
        CheckConstraint("capacity >= 1", name="ck_rooms_capacity_positive"),
        CheckConstraint("length(trim(room_number)) > 0", name="ck_rooms_number_nonempty"),
    )

    room_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hotel_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("hotels.hotel_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    room_number: Mapped[str] = mapped_column(String(20), nullable=False)
    room_type: Mapped[str] = mapped_column(String(40), nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    floor: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    amenities: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Active")

    hotel: Mapped["Hotel"] = relationship("Hotel", back_populates="rooms")
    bookings: Mapped[list["Booking"]] = relationship("Booking", back_populates="room", passive_deletes=True)


class Guest(Base):
    __tablename__ = "guests"
    __table_args__ = (
        CheckConstraint("length(trim(first_name)) > 0", name="ck_guests_first_name_nonempty"),
        CheckConstraint("length(trim(last_name)) > 0", name="ck_guests_last_name_nonempty"),
        CheckConstraint("length(trim(email)) > 0", name="ck_guests_email_nonempty"),
    )

    guest_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    first_name: Mapped[str] = mapped_column(String(80), nullable=False)
    last_name: Mapped[str] = mapped_column(String(80), nullable=False)
    email: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    phone: Mapped[str] = mapped_column(String(40), nullable=False)
    id_proof_number: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    nationality: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=utc_now_iso)

    bookings: Mapped[list["Booking"]] = relationship("Booking", back_populates="guest", passive_deletes=True)


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("check_out_date > check_in_date", name="ck_bookings_date_order"),
        CheckConstraint("nights >= 1", name="ck_bookings_nights_positive"),
        CheckConstraint("total_amount >= 0", name="ck_bookings_total_nonnegative"),
    )

    booking_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hotel_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("hotels.hotel_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    room_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("rooms.room_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    guest_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("guests.guest_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    check_in_date: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    check_out_date: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    nights: Mapped[int] = mapped_column(Integer, nullable=False)
    total_amount: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Confirmed", index=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=utc_now_iso)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False, default=utc_now_iso)

    hotel: Mapped["Hotel"] = relationship("Hotel", back_populates="bookings")
    room: Mapped["Room"] = relationship("Room", back_populates="bookings")
    guest: Mapped["Guest"] = relationship("Guest", back_populates="bookings")
