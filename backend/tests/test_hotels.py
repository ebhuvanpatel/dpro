from __future__ import annotations


def test_hotel_crud_and_filters(client):
    # Initial seeded hotels exist
    res = client.get("/api/hotels")
    assert res.status_code == 200
    initial = res.json()
    assert len(initial) >= 4

    # Create a new hotel
    payload = {
        "name": "Alpine Crest Lodge",
        "city": "Shimla",
        "address": "10 Mall Road",
        "rating": 4.6,
        "phone": "+91-177-5550-9000",
        "email": "info@alpinecrest.example.com",
    }
    create_res = client.post("/api/hotels", json=payload)
    assert create_res.status_code == 201
    created = create_res.json()
    hotel_id = created["hotel_id"]
    assert created["name"] == "Alpine Crest Lodge"
    assert created["city"] == "Shimla"

    # Search by name
    search_res = client.get("/api/hotels", params={"search": "Alpine"})
    assert search_res.status_code == 200
    assert len(search_res.json()) == 1
    assert search_res.json()[0]["hotel_id"] == hotel_id

    # Filter by city
    city_res = client.get("/api/hotels", params={"city": "Shimla"})
    assert city_res.status_code == 200
    assert len(city_res.json()) == 1

    # Update hotel
    update_res = client.put(
        f"/api/hotels/{hotel_id}",
        json={
            "name": "Alpine Crest Grand Lodge",
            "city": "Shimla",
            "address": "12 Mall Road",
            "rating": 4.9,
            "phone": "+91-177-5550-9001",
            "email": "stay@alpinecrest.example.com",
        },
    )
    assert update_res.status_code == 200
    assert update_res.json()["name"] == "Alpine Crest Grand Lodge"
    assert update_res.json()["rating"] == 4.9

    # Details endpoint
    detail_res = client.get(f"/api/hotels/{hotel_id}")
    assert detail_res.status_code == 200
    assert detail_res.json()["hotel"]["name"] == "Alpine Crest Grand Lodge"
    assert detail_res.json()["statistics"]["total_rooms"] == 0

    # Delete hotel with no dependencies succeeds
    del_res = client.delete(f"/api/hotels/{hotel_id}")
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True

    # Confirm deleted
    assert client.get(f"/api/hotels/{hotel_id}").status_code == 404


def test_hotel_validation_and_dependency_checks(client):
    # Empty hotel name rejected
    bad_res = client.post(
        "/api/hotels",
        json={
            "name": "   ",
            "city": "Delhi",
            "address": "1 CP",
            "rating": 4.0,
            "phone": "123456",
            "email": "a@b.com",
        },
    )
    assert bad_res.status_code == 422

    # Duplicate primary key rejected
    dup_res = client.post(
        "/api/hotels",
        json={
            "hotel_id": 1,
            "name": "Duplicate PK Hotel",
            "city": "Delhi",
            "address": "1 CP",
            "rating": 4.0,
            "phone": "123456",
            "email": "dup@b.com",
        },
    )
    assert dup_res.status_code == 409

    # Cannot delete seeded hotel #1 which has rooms and bookings
    del_res = client.delete("/api/hotels/1")
    assert del_res.status_code == 409
    assert "associated room" in del_res.json()["detail"].lower()
