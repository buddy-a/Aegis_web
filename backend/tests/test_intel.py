from app.db import SessionLocal
from app.seed import DEMO_EVENTS, seed_demo_events

PWD = "correct-horse-battery"


def _auth(client) -> dict:
    client.post("/api/auth/register", json={"username": "ramson", "password": PWD})
    r = client.post("/api/auth/login", json={"username": "ramson", "password": PWD})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _seed() -> int:
    with SessionLocal() as db:
        return seed_demo_events(db)


def test_events_require_auth(client):
    assert client.get("/api/intel/events").status_code == 401
    assert client.get("/api/command/summary").status_code == 401


def test_seed_is_idempotent(client):
    assert _seed() == len(DEMO_EVENTS)
    assert _seed() == 0


def test_list_returns_only_demo_rows_labelled(client):
    headers = _auth(client)
    _seed()
    r = client.get("/api/intel/events", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == len(DEMO_EVENTS)
    assert all(item["is_demo"] for item in body["items"])
    assert all(item["title"].startswith("DEMO:") for item in body["items"])


def test_filter_by_category(client):
    headers = _auth(client)
    _seed()
    r = client.get("/api/intel/events?category=cyber", headers=headers)
    items = r.json()["items"]
    assert r.json()["total"] == 2
    assert all(item["category"] == "cyber" for item in items)


def test_pagination(client):
    headers = _auth(client)
    _seed()
    page1 = client.get("/api/intel/events?limit=2&offset=0", headers=headers).json()
    page2 = client.get("/api/intel/events?limit=2&offset=2", headers=headers).json()
    assert len(page1["items"]) == 2
    assert page1["items"][0]["id"] != page2["items"][0]["id"]


def test_invalid_category_rejected(client):
    headers = _auth(client)
    assert client.get("/api/intel/events?category=bogus", headers=headers).status_code == 422


def test_limit_bounds_enforced(client):
    headers = _auth(client)
    assert client.get("/api/intel/events?limit=0", headers=headers).status_code == 422
    assert client.get("/api/intel/events?limit=101", headers=headers).status_code == 422


def test_command_summary(client):
    headers = _auth(client)
    _seed()
    r = client.get("/api/command/summary", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["total_events"] == len(DEMO_EVENTS)
    assert body["demo_events"] == len(DEMO_EVENTS)
    counts = {c["category"]: c["count"] for c in body["by_category"]}
    assert counts["cyber"] == 2
    assert len(body["latest"]) == 5


def test_empty_state_summary(client):
    headers = _auth(client)
    body = client.get("/api/command/summary", headers=headers).json()
    assert body["total_events"] == 0
    assert body["latest"] == []
