from __future__ import annotations


def test_all_10_sql_queries_and_price_update(client):
    list_res = client.get("/api/sql/queries")
    assert list_res.status_code == 200
    queries = list_res.json()
    assert len(queries) == 10
    assert [q["id"] for q in queries] == list(range(1, 11))

    # Execute Queries 1 to 9
    for qid in range(1, 10):
        res = client.post(f"/api/sql/execute/{qid}", json={"confirm_write": False})
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "success"
        assert body["query_id"] == qid
        assert len(body["columns"]) > 0
        assert body["execution_time_ms"] >= 0
        assert body["row_count"] == len(body["rows"])

    # Query 10 without confirm_write must be rejected
    q10_unconfirmed = client.post("/api/sql/execute/10", json={"confirm_write": False})
    assert q10_unconfirmed.status_code == 400

    # Record initial prices of rooms
    before_rooms = {r["room_id"]: r["price"] for r in client.get("/api/rooms").json()}

    # Execute Query 10 with confirm_write=True -> 5% price update
    q10_res = client.post("/api/sql/execute/10", json={"confirm_write": True})
    assert q10_res.status_code == 200
    q10_body = q10_res.json()
    assert q10_body["status"] == "success"
    assert q10_body["affected_rows"] == len(before_rooms)

    # Verify updated prices are actually persisted and visible via /api/rooms
    after_rooms = {r["room_id"]: r["price"] for r in client.get("/api/rooms").json()}
    for rid, old_price in before_rooms.items():
        assert after_rooms[rid] == round(old_price * 1.05, 2)


def test_sql_query_empty_result_handling(empty_client):
    # With an empty database, Query 9 (Cancelled Bookings) returns 0 rows cleanly
    res = empty_client.post("/api/sql/execute/9", json={"confirm_write": False})
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "success"
    assert body["row_count"] == 0
    assert body["rows"] == []
    assert len(body["columns"]) > 0
