from __future__ import annotations

from datetime import date, timedelta


def test_dashboard_live_metrics_reflect_db_changes(client):
    dash1 = client.get("/api/dashboard").json()
    assert dash1["total_hotels"] == 4
    assert dash1["total_rooms"] == 12
    assert dash1["total_guests"] == 5
    assert dash1["total_bookings"] == 6
    assert dash1["active_bookings"] == 5
    assert dash1["cancelled_bookings"] == 1
    assert dash1["currently_occupied_rooms"] == 3
    assert dash1["available_rooms"] == 12 - 3

    # Create a booking starting today on room 4 -> occupied increases by 1
    today = date.today()
    b_res = client.post(
        "/api/bookings",
        json={
            "hotel_id": 1,
            "room_id": 4,
            "guest_id": 1,
            "check_in_date": today.isoformat(),
            "check_out_date": (today + timedelta(days=2)).isoformat(),
        },
    )
    assert b_res.status_code == 201
    bid = b_res.json()["booking_id"]

    dash2 = client.get("/api/dashboard").json()
    assert dash2["total_bookings"] == dash1["total_bookings"] + 1
    assert dash2["active_bookings"] == dash1["active_bookings"] + 1
    assert dash2["currently_occupied_rooms"] == dash1["currently_occupied_rooms"] + 1
    assert dash2["available_rooms"] == dash1["available_rooms"] - 1
    assert dash2["total_booking_revenue"] > dash1["total_booking_revenue"]

    # Cancel that booking -> occupied decreases back
    client.post(f"/api/bookings/{bid}/cancel", json={})
    dash3 = client.get("/api/dashboard").json()
    assert dash3["active_bookings"] == dash1["active_bookings"]
    assert dash3["cancelled_bookings"] == dash1["cancelled_bookings"] + 1
    assert dash3["currently_occupied_rooms"] == dash1["currently_occupied_rooms"]


def test_explorer_schema_records_backup_and_restore(client):
    schema = client.get("/api/explorer/schema").json()
    table_names = {t["name"] for t in schema["tables"]}
    assert {"hotels", "rooms", "guests", "bookings", "system_meta"}.issubset(table_names)

    # Check foreign keys reflected in relationships
    rel_pairs = {(r["from_table"], r["from_column"], r["to_table"]) for r in schema["relationships"]}
    assert ("rooms", "hotel_id", "hotels") in rel_pairs
    assert ("bookings", "hotel_id", "hotels") in rel_pairs
    assert ("bookings", "room_id", "rooms") in rel_pairs
    assert ("bookings", "guest_id", "guests") in rel_pairs

    # Table records with pagination and search
    rec_res = client.get(
        "/api/explorer/tables/rooms/records", params={"page": 1, "page_size": 5, "search": "Suite"}
    )
    assert rec_res.status_code == 200
    rec_body = rec_res.json()
    assert len(rec_body["rows"]) <= 5
    assert all("Suite" in str(row.values()) for row in rec_body["rows"])

    # Backup DB
    backup_res = client.get("/api/explorer/backup")
    assert backup_res.status_code == 200
    backup_bytes = backup_res.content
    assert backup_bytes.startswith(b"SQLite format 3\x00")

    # Modify data (add hotel)
    new_hotel = client.post(
        "/api/hotels",
        json={
            "name": "Temp Hotel Before Restore",
            "city": "Pune",
            "address": "1 FC Road",
            "rating": 4.1,
            "phone": "1234567",
            "email": "temp@pune.example.com",
        },
    )
    assert new_hotel.status_code == 201
    assert any(h["name"] == "Temp Hotel Before Restore" for h in client.get("/api/hotels").json())

    # Invalid restore rejected
    bad_restore = client.post("/api/explorer/restore", content=b"not a sqlite file")
    assert bad_restore.status_code == 400

    # Valid restore rolls back to backup state
    good_restore = client.post("/api/explorer/restore", content=backup_bytes)
    assert good_restore.status_code == 200
    assert good_restore.json()["restored"] is True

    hotels_after = client.get("/api/hotels").json()
    assert not any(h["name"] == "Temp Hotel Before Restore" for h in hotels_after)


def test_database_url_normalization_and_json_restore(client, monkeypatch):
    import json
    from app import database as db_module

    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@host:5432/db")
    assert db_module.get_database_url() == "postgresql+psycopg://u:p@host:5432/db"

    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@host:5432/db")
    assert db_module.get_database_url() == "postgresql+psycopg://u:p@host:5432/db"

    # Reject invalid JSON backup format
    bad_json = client.post("/api/explorer/restore", content=b'{"format":"wrong"}')
    assert bad_json.status_code == 400

    # Valid JSON restore roundtrip
    hotels = client.get("/api/hotels").json()
    snap = {
        "format": "dpro-hms-backup-v1",
        "tables": {
            "hotels": [
                {
                    "hotel_id": h["hotel_id"],
                    "name": h["name"],
                    "city": h["city"],
                    "address": h["address"],
                    "rating": h["rating"],
                    "phone": h["phone"],
                    "email": h["email"],
                    "created_at": h["created_at"],
                }
                for h in hotels
            ],
            "rooms": [],
            "guests": [],
            "bookings": [],
        },
    }
    res = client.post("/api/explorer/restore", content=json.dumps(snap).encode("utf-8"))
    assert res.status_code == 200
    assert res.json()["restored"] is True
    assert len(client.get("/api/rooms").json()) == 0
