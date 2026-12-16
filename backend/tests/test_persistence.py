from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from fastapi.testclient import TestClient

from app import database as db_module
from app.main import create_app


def test_full_14_step_workflow_and_restart_persistence(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "persistent_hms.db"
    monkeypatch.setenv("HMS_DB_PATH", str(db_file))
    db_module.reset_engine(db_file)

    ci = (date.today() + timedelta(days=30)).isoformat()
    co = (date.today() + timedelta(days=33)).isoformat()

    # Boot #1: Run Steps 1-12
    app1 = create_app()
    with TestClient(app1) as c1:
        # 1. Create a hotel
        h_res = c1.post(
            "/api/hotels",
            json={
                "name": "Persistence Grand",
                "city": "Udaipur",
                "address": "Lake Pichola Road",
                "rating": 4.9,
                "phone": "+91-294-555-0001",
                "email": "persist@grand.example.com",
            },
        )
        assert h_res.status_code == 201
        hid = h_res.json()["hotel_id"]

        # 2. Add rooms to that hotel
        r1 = c1.post(
            "/api/rooms",
            json={
                "hotel_id": hid,
                "room_number": "901",
                "room_type": "Deluxe",
                "price": 10000.0,
                "capacity": 2,
                "floor": 9,
            },
        ).json()
        r2 = c1.post(
            "/api/rooms",
            json={
                "hotel_id": hid,
                "room_number": "902",
                "room_type": "Suite",
                "price": 15000.0,
                "capacity": 4,
                "floor": 9,
            },
        ).json()

        # 3. Create a guest
        g = c1.post(
            "/api/guests",
            json={
                "first_name": "Neha",
                "last_name": "Kapoor",
                "email": "neha.kapoor@example.com",
                "phone": "+91-98111-77777",
                "nationality": "India",
            },
        ).json()

        # 4. Book room 901
        b1 = c1.post(
            "/api/bookings",
            json={
                "hotel_id": hid,
                "room_id": r1["room_id"],
                "guest_id": g["guest_id"],
                "check_in_date": ci,
                "check_out_date": co,
            },
        )
        assert b1.status_code == 201
        bid = b1.json()["booking_id"]

        # 5. Verify booking in DB
        assert c1.get(f"/api/bookings/{bid}").status_code == 200

        # 6. Verify room unavailable during booking dates
        avail_check = c1.get("/api/rooms", params={"hotel_id": hid, "check_in": ci, "check_out": co}).json()
        avail_map = {r["room_id"]: r["is_available_for_dates"] for r in avail_check}
        assert avail_map[r1["room_id"]] is False
        assert avail_map[r2["room_id"]] is True

        # 7. Attempt overlapping booking and verify rejection
        ov = c1.post(
            "/api/bookings",
            json={
                "hotel_id": hid,
                "room_id": r1["room_id"],
                "guest_id": g["guest_id"],
                "check_in_date": ci,
                "check_out_date": co,
            },
        )
        assert ov.status_code == 409

        # 8. Cancel original booking
        canc = c1.post(f"/api/bookings/{bid}/cancel", json={"reason": "E2E test"})
        assert canc.status_code == 200
        assert canc.json()["status"] == "Cancelled"

        # 9. Verify room becomes available again
        avail_after = c1.get("/api/rooms", params={"hotel_id": hid, "check_in": ci, "check_out": co}).json()
        assert {r["room_id"]: r["is_available_for_dates"] for r in avail_after}[r1["room_id"]] is True

        # 10 & 11. Execute all 10 SQL queries (including 5% update in Q10)
        for qid in range(1, 10):
            qres = c1.post(f"/api/sql/execute/{qid}", json={"confirm_write": False})
            assert qres.status_code == 200
            assert qres.json()["status"] == "success"
        q10 = c1.post("/api/sql/execute/10", json={"confirm_write": True})
        assert q10.status_code == 200
        assert q10.json()["status"] == "success"

        # 12. Verify updated prices visible in Room Management API
        rooms_after = {r["room_id"]: r["price"] for r in c1.get("/api/rooms", params={"hotel_id": hid}).json()}
        assert rooms_after[r1["room_id"]] == 10500.0
        assert rooms_after[r2["room_id"]] == 15750.0

        # Also delete a seeded hotel's unused room? No, leave seeded count check
        total_hotels_before_restart = len(c1.get("/api/hotels").json())

    # 13. Simulate full application restart against the same persistent SQLite file
    db_module.reset_engine(db_file)
    app2 = create_app()
    with TestClient(app2) as c2:
        # 14. Verify all saved records remain intact and NO duplicate seeding occurred
        hotels = c2.get("/api/hotels").json()
        assert len(hotels) == total_hotels_before_restart
        assert any(h["hotel_id"] == hid and h["name"] == "Persistence Grand" for h in hotels)

        rooms = {r["room_id"]: r["price"] for r in c2.get("/api/rooms", params={"hotel_id": hid}).json()}
        assert rooms[r1["room_id"]] == 10500.0
        assert rooms[r2["room_id"]] == 15750.0

        persisted_booking = c2.get(f"/api/bookings/{bid}").json()
        assert persisted_booking["status"] == "Cancelled"
