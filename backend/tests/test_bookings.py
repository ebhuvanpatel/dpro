from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta


def test_booking_validation_overlap_and_cancellation(client):
    # Room 4 (hotel 1) has no seeded bookings, price 22000.0
    ci = (date.today() + timedelta(days=20)).isoformat()
    co = (date.today() + timedelta(days=24)).isoformat()

    # Check-out before or equal check-in rejected
    bad_dates = client.post(
        "/api/bookings",
        json={
            "hotel_id": 1,
            "room_id": 4,
            "guest_id": 1,
            "check_in_date": co,
            "check_out_date": ci,
        },
    )
    assert bad_dates.status_code == 422

    same_day = client.post(
        "/api/bookings",
        json={
            "hotel_id": 1,
            "room_id": 4,
            "guest_id": 1,
            "check_in_date": ci,
            "check_out_date": ci,
        },
    )
    assert same_day.status_code == 422

    # Missing guest rejected
    missing_guest = client.post(
        "/api/bookings",
        json={
            "hotel_id": 1,
            "room_id": 4,
            "guest_id": 9999,
            "check_in_date": ci,
            "check_out_date": co,
        },
    )
    assert missing_guest.status_code == 404

    # Room belonging to different hotel rejected
    wrong_hotel = client.post(
        "/api/bookings",
        json={
            "hotel_id": 2,
            "room_id": 4,
            "guest_id": 1,
            "check_in_date": ci,
            "check_out_date": co,
        },
    )
    assert wrong_hotel.status_code == 400

    # Create valid booking (4 nights * 22000 = 88000)
    ok_res = client.post(
        "/api/bookings",
        json={
            "hotel_id": 1,
            "room_id": 4,
            "guest_id": 1,
            "check_in_date": ci,
            "check_out_date": co,
            "notes": "VIP stay",
        },
    )
    assert ok_res.status_code == 201
    booking = ok_res.json()
    bid = booking["booking_id"]
    assert booking["nights"] == 4
    assert booking["total_amount"] == 88000.0
    assert booking["status"] == "Confirmed"

    # Overlapping booking rejected
    ov_ci = (date.today() + timedelta(days=22)).isoformat()
    ov_co = (date.today() + timedelta(days=26)).isoformat()
    overlap = client.post(
        "/api/bookings",
        json={
            "hotel_id": 1,
            "room_id": 4,
            "guest_id": 2,
            "check_in_date": ov_ci,
            "check_out_date": ov_co,
        },
    )
    assert overlap.status_code == 409
    assert "already booked" in overlap.json()["detail"].lower()

    # Back-to-back check-in on previous check-out date ALLOWED
    b2b_co = (date.today() + timedelta(days=26)).isoformat()
    b2b = client.post(
        "/api/bookings",
        json={
            "hotel_id": 1,
            "room_id": 4,
            "guest_id": 2,
            "check_in_date": co,
            "check_out_date": b2b_co,
        },
    )
    assert b2b.status_code == 201

    # Cancel original booking -> frees dates [ci, co)
    cancel_res = client.post(f"/api/bookings/{bid}/cancel", json={"reason": "Plan changed"})
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "Cancelled"

    # Cancelling twice rejected
    cancel_again = client.post(f"/api/bookings/{bid}/cancel", json={})
    assert cancel_again.status_code == 409

    # Re-booking same [ci, co) now SUCCEEDS because cancelled booking does not block availability
    rebook = client.post(
        "/api/bookings",
        json={
            "hotel_id": 1,
            "room_id": 4,
            "guest_id": 3,
            "check_in_date": ci,
            "check_out_date": co,
        },
    )
    assert rebook.status_code == 201

    # CSV export returns real CSV data
    csv_res = client.get("/api/bookings/export", params={"hotel_id": 1})
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "VIP stay" in csv_res.text


def test_concurrent_booking_requests_only_one_succeeds(client):
    ci = (date.today() + timedelta(days=40)).isoformat()
    co = (date.today() + timedelta(days=43)).isoformat()

    def attempt(guest_id: int) -> int:
        res = client.post(
            "/api/bookings",
            json={
                "hotel_id": 1,
                "room_id": 4,
                "guest_id": guest_id,
                "check_in_date": ci,
                "check_out_date": co,
            },
        )
        return res.status_code

    with ThreadPoolExecutor(max_workers=5) as pool:
        statuses = list(pool.map(attempt, [1, 2, 3, 4, 5]))

    assert statuses.count(201) == 1
    assert statuses.count(409) == 4
