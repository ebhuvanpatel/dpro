from __future__ import annotations


def test_guest_crud_and_dependencies(client):
    # Create guest
    res = client.post(
        "/api/guests",
        json={
            "first_name": "Karan",
            "last_name": "Verma",
            "email": "karan.verma@example.com",
            "phone": "+91-99000-12345",
            "id_proof_number": "PASS-IN-90123",
            "nationality": "India",
        },
    )
    assert res.status_code == 201
    guest = res.json()
    gid = guest["guest_id"]

    # Duplicate email rejected
    dup = client.post(
        "/api/guests",
        json={
            "first_name": "Other",
            "last_name": "User",
            "email": "KARAN.VERMA@example.com",
            "phone": "12345",
        },
    )
    assert dup.status_code == 409

    # Search guest
    search = client.get("/api/guests", params={"search": "Karan Verma"})
    assert search.status_code == 200
    assert len(search.json()) == 1

    # Update guest
    upd = client.put(
        f"/api/guests/{gid}",
        json={
            "first_name": "Karan",
            "last_name": "Verma-Singh",
            "email": "karan.verma@example.com",
            "phone": "+91-99000-99999",
            "id_proof_number": "PASS-IN-90123",
            "nationality": "India",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["last_name"] == "Verma-Singh"

    # Details & history
    det = client.get(f"/api/guests/{gid}")
    assert det.status_code == 200
    assert det.json()["bookings"] == []

    # Delete guest with no bookings succeeds
    del_ok = client.delete(f"/api/guests/{gid}")
    assert del_ok.status_code == 200

    # Seeded guest #1 has bookings -> delete blocked
    del_blocked = client.delete("/api/guests/1")
    assert del_blocked.status_code == 409
