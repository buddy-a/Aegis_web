from app.db import SessionLocal
from app.seed import seed_demo_events

PWD = "correct-horse-battery"


def _auth(client) -> dict:
    client.post("/api/auth/register", json={"username": "ramson", "password": PWD})
    r = client.post("/api/auth/login", json={"username": "ramson", "password": PWD})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _seed() -> None:
    with SessionLocal() as db:
        seed_demo_events(db)


def test_globe_requires_auth(client):
    assert client.get("/api/globe/events").status_code == 401


def test_globe_only_returns_rows_with_coordinates(client):
    headers = _auth(client)
    _seed()
    body = client.get("/api/globe/events", headers=headers).json()
    # Seed has 6 rows, 4 of them with coordinates.
    assert body["total"] == 4
    assert all(item["latitude"] is not None for item in body["items"])
    assert all(item["longitude"] is not None for item in body["items"])


def test_globe_category_filter(client):
    headers = _auth(client)
    _seed()
    body = client.get("/api/globe/events?category=cyber", headers=headers).json()
    assert body["total"] == 1
    assert body["items"][0]["category"] == "cyber"


def test_globe_invalid_category_rejected(client):
    headers = _auth(client)
    assert client.get("/api/globe/events?category=bogus", headers=headers).status_code == 422


def test_globe_empty_state(client):
    headers = _auth(client)
    body = client.get("/api/globe/events", headers=headers).json()
    assert body == {"total": 0, "limit": 100, "items": []}
