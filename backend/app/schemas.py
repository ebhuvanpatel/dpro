from __future__ import annotations

import re
from datetime import date
from typing import Any, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ROOM_TYPES = ("Standard", "Deluxe", "Suite", "Executive", "Penthouse")
ROOM_STATUSES = ("Active", "Maintenance")
BOOKING_STATUSES = ("Confirmed", "Cancelled")


def _clean_required_str(value: str, field_name: str, max_len: int = 255) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be empty")
    if len(cleaned) > max_len:
        raise ValueError(f"{field_name} cannot exceed {max_len} characters")
    return cleaned


def _validate_email(value: str) -> str:
    cleaned = _clean_required_str(value, "Email", 120).lower()
    if not EMAIL_RE.match(cleaned):
        raise ValueError("Invalid email address format")
    return cleaned


def _parse_iso_date(value: str, field_name: str) -> date:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be YYYY-MM-DD")
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a valid date in YYYY-MM-DD format") from exc


# ---------------- Hotel Schemas ----------------


class HotelBase(BaseModel):
    name: str
    city: str
    address: str
    rating: float = Field(default=4.0, ge=1.0, le=5.0)
    phone: str
    email: str

    @field_validator("name")
    @classmethod
    def check_name(cls, v: str) -> str:
        return _clean_required_str(v, "Hotel name", 120)

    @field_validator("city")
    @classmethod
    def check_city(cls, v: str) -> str:
        return _clean_required_str(v, "City", 80)

    @field_validator("address")
    @classmethod
    def check_address(cls, v: str) -> str:
        return _clean_required_str(v, "Address", 255)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _clean_required_str(v, "Phone", 40)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)


class HotelCreate(HotelBase):
    hotel_id: Optional[int] = Field(default=None, ge=1)


class HotelUpdate(HotelBase):
    pass


class HotelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    hotel_id: int
    name: str
    city: str
    address: str
    rating: float
    phone: str
    email: str
    created_at: str
    room_count: int = 0
    active_bookings_count: int = 0
    total_revenue: float = 0.0


# ---------------- Room Schemas ----------------


class RoomBase(BaseModel):
    hotel_id: int = Field(ge=1)
    room_number: str
    room_type: Literal["Standard", "Deluxe", "Suite", "Executive", "Penthouse"] = "Standard"
    price: float
    capacity: int = Field(default=2, ge=1, le=20)
    floor: int = Field(default=1, ge=0, le=200)
    amenities: str = ""
    status: Literal["Active", "Maintenance"] = "Active"

    @field_validator("room_number")
    @classmethod
    def check_room_number(cls, v: str) -> str:
        return _clean_required_str(v, "Room number", 20)

    @field_validator("price")
    @classmethod
    def check_price(cls, v: float) -> float:
        if v is None or v <= 0:
            raise ValueError("Room price must be greater than 0")
        return round(float(v), 2)

    @field_validator("amenities")
    @classmethod
    def check_amenities(cls, v: str) -> str:
        return (v or "").strip()


class RoomCreate(RoomBase):
    room_id: Optional[int] = Field(default=None, ge=1)


class RoomUpdate(RoomBase):
    pass


class RoomPricePatch(BaseModel):
    price: float

    @field_validator("price")
    @classmethod
    def check_price(cls, v: float) -> float:
        if v is None or v <= 0:
            raise ValueError("Room price must be greater than 0")
        return round(float(v), 2)


class RoomOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    room_id: int
    hotel_id: int
    hotel_name: str = ""
    hotel_city: str = ""
    room_number: str
    room_type: str
    price: float
    capacity: int
    floor: int
    amenities: str
    status: str
    is_available_for_dates: Optional[bool] = None
    booking_count: int = 0


# ---------------- Guest Schemas ----------------


class GuestBase(BaseModel):
    first_name: str
    last_name: str
    email: str
    phone: str
    id_proof_number: str = ""
    nationality: str = ""

    @field_validator("first_name")
    @classmethod
    def check_first_name(cls, v: str) -> str:
        return _clean_required_str(v, "First name", 80)

    @field_validator("last_name")
    @classmethod
    def check_last_name(cls, v: str) -> str:
        return _clean_required_str(v, "Last name", 80)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _clean_required_str(v, "Phone", 40)

    @field_validator("id_proof_number", "nationality")
    @classmethod
    def check_optional(cls, v: str) -> str:
        return (v or "").strip()


class GuestCreate(GuestBase):
    guest_id: Optional[int] = Field(default=None, ge=1)


class GuestUpdate(GuestBase):
    pass


class GuestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    guest_id: int
    first_name: str
    last_name: str
    email: str
    phone: str
    id_proof_number: str
    nationality: str
    created_at: str
    total_bookings: int = 0
    active_bookings: int = 0
    total_spent: float = 0.0


# ---------------- Booking Schemas ----------------


class BookingCreate(BaseModel):
    booking_id: Optional[int] = Field(default=None, ge=1)
    hotel_id: int = Field(ge=1)
    room_id: int = Field(ge=1)
    guest_id: int = Field(ge=1)
    check_in_date: str
    check_out_date: str
    notes: str = ""

    @model_validator(mode="after")
    def validate_dates(self):
        ci = _parse_iso_date(self.check_in_date, "Check-in date")
        co = _parse_iso_date(self.check_out_date, "Check-out date")
        if co <= ci:
            raise ValueError("Check-out date must be strictly after check-in date (minimum 1 night)")
        self.check_in_date = ci.isoformat()
        self.check_out_date = co.isoformat()
        self.notes = (self.notes or "").strip()
        return self


class BookingCancelRequest(BaseModel):
    reason: str = ""


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    booking_id: int
    hotel_id: int
    hotel_name: str = ""
    room_id: int
    room_number: str = ""
    room_type: str = ""
    room_price: float = 0.0
    guest_id: int
    guest_name: str = ""
    guest_email: str = ""
    check_in_date: str
    check_out_date: str
    nights: int
    total_amount: float
    status: str
    notes: str
    created_at: str
    updated_at: str


# ---------------- SQL Console Schemas ----------------


class SqlExecuteRequest(BaseModel):
    confirm_write: bool = False


class SqlQueryMeta(BaseModel):
    id: int
    title: str
    description: str
    category: str
    is_write: bool
    sql: str


class SqlExecuteResult(BaseModel):
    query_id: int
    title: str
    sql: str
    is_write: bool
    status: Literal["success", "error"]
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int
    affected_rows: int = 0
    execution_time_ms: float
    error: Optional[str] = None
