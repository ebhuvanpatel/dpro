from __future__ import annotations

from datetime import date, timedelta


def test_room_crud_filtering_sorting_and_price_update(client):
    # Invalid hotel reference rejected
    bad_hotel = client.post(
        "/api/rooms",
        json={
            "hotel_id": 9999,
            "room_number": "999",
            "room_type": "Standard",
            "price": 3000,
            "capacity": 2,
            "floor": 1,
        },
    )
    assert bad_hotel.status_code == 400

    # Negative price rejected
    neg_price = client.post(
        "/api/rooms",
        json={
            "hotel_id": 1,
            "room_number": "998",
            "room_type": "Standard",
            "price": -150,
            "capacity": 2,
            "floor": 1,
        },
    )
    assert neg_price.status_code == 422

    # Create valid room
    create_res = client.post(
        "/api/rooms",
        json={
            "hotel_id": 1,
            "room_number": "777",
            "room_type": "Executive",
            "price": 9500.0,
            "capacity": 3,
            "floor": 7,
            "amenities": "Balcony, Espresso",
            "status": "Active",
        },
    )
    assert create_res.status_code == 201
    room = create_res.json()
    room_id = room["room_id"]

    # Duplicate room_number in same hotel rejected
    dup_num = client.post(
        "/api/rooms",
        json={
            "hotel_id": 1,
            "room_number": "777",
            "room_type": "Standard",
            "price": 5000.0,
            "capacity": 2,
            "floor": 7,
        },
    )
    assert dup_num.status_code == 409

    # Search by room number
    search_res = client.get("/api/rooms", params={"search": "777"})
    assert search_res.status_code == 200
    assert len(search_res.json()) == 1

    # Filter by hotel, type, price range, sort_by price_desc
    filt = client.get(
        "/api/rooms",
        params={"hotel_id": 1, "min_price": 7000, "max_price": 15000, "sort_by": "price_desc"},
    )
    assert filt.status_code == 200
    prices = [r["price"] for r in filt.json()]
    assert prices == sorted(prices, reverse=True)
    assert all(7000 <= p <= 15000 for p in prices)

    # Update room price via PATCH
    patch_res = client.patch(f"/api/rooms/{room_id}/price", json={"price": 10250.5})
    assert patch_res.status_code == 200
    assert patch_res.json()["price"] == 10250.5

    # Room details & history
    det_res = client.get(f"/api/rooms/{room_id}")
    assert det_res.status_code == 200
    assert det_res.json()["room"]["price"] == 10250.5
    assert det_res.json()["booking_history"] == []

    # Delete room without bookings succeeds
    del_res = client.delete(f"/api/rooms/{room_id}")
    assert del_res.status_code == 200

    # Seeded room #2 has bookings, delete must fail with 409
    del_booked = client.delete("/api/rooms/2")
    assert del_booked.status_code == 409


def test_room_availability_for_dates(client):
    # Room 2 in seeded data is booked from today-1 to today+2
    today = date.today()
    ci = today.isoformat()
    co = (today + timedelta(days=1)).isoformat()

    res = client.get("/api/rooms", params={"hotel_id": 1, "check_in": ci, "check_out": co})
    assert res.status_code == 200
    rooms = {r["room_id"]: r for r in res.json()}
    assert rooms[2]["is_available_for_dates"] is False
    assert rooms[1]["is_available_for_dates"] is True  # Room 1's seeded booking is Cancelled

    # Back-to-back check-in on today+2 should be available
    ci2 = (today + timedelta(days=2)).isoformat()
    co2 = (today + timedelta(days=4)).isoformat()
    res2 = client.get("/api/rooms", params={"hotel_id": 1, "check_in": ci2, "check_out": co2})
    assert res2.status_code == 200
    rooms2 = {r["room_id"]: r for r in res2.json()}
    assert rooms2[2]["is_available_for_dates"] is True
