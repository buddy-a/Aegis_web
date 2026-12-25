from datetime import datetime, timedelta, timezone

import pytest

from app import earth
from app.earth import EarthFeedError, haversine_km, parse_usgs_geojson

PWD = "correct-horse-battery"

# Timestamps are relative to now, so the days filter does not drop them.
_NOW_MS = int((datetime.now(timezone.utc) - timedelta(hours=2)).timestamp() * 1000)

# Shaped like the public USGS GeoJSON feed. Two quakes: one near Dar es Salaam, one far away.
SAMPLE = {
    "features": [
        {
            "geometry": {"coordinates": [39.3, -6.8, 10.0]},
            "properties": {"mag": 4.2, "place": "near Dar es Salaam",
                           "time": _NOW_MS, "url": "https://example.test/eq/1"},
        },
        {
            "geometry": {"coordinates": [-122.4, 37.8, 8.0]},
            "properties": {"mag": 2.1, "place": "near San Francisco",
                           "time": _NOW_MS + 60_000, "url": "https://example.test/eq/2"},
        },
        {  # incomplete: no magnitude, must be skipped, not guessed
            "geometry": {"coordinates": [0, 0, 0]},
            "properties": {"time": _NOW_MS},
        },
    ]
}


def _auth(client) -> dict:
    client.post("/api/auth/register", json={"username": "ramson", "password": PWD})
    r = client.post("/api/auth/login", json={"username": "ramson", "password": PWD})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


# --- pure helpers ---

def test_haversine_known_distance():
    # Dar es Salaam to Nairobi is roughly 600 km.
    d = haversine_km(-6.8, 39.3, -1.29, 36.82)
    assert 500 < d < 700


def test_haversine_zero_for_same_point():
    assert haversine_km(10, 20, 10, 20) == pytest.approx(0, abs=1e-6)


def test_parse_skips_incomplete_and_maps_fields():
    events = parse_usgs_geojson(SAMPLE)
    assert len(events) == 2
    first = events[0]
    assert first["source_name"] == "USGS"
    assert first["category"] == "environment"
    assert first["magnitude"] == 4.2
    assert first["latitude"] == -6.8 and first["longitude"] == 39.3
    assert first["title"].startswith("M4.2 earthquake")
    assert first["source_url"] == "https://example.test/eq/1"


# --- API ---

def test_earth_requires_auth(client):
    assert client.get("/api/earth/events").status_code == 401
    assert client.post("/api/earth/sync").status_code == 401


def test_sync_stores_feed_and_dedupes(client, monkeypatch):
    headers = _auth(client)
    monkeypatch.setattr(earth, "fetch_usgs_payload", lambda timeout=10.0: SAMPLE)

    first = client.post("/api/earth/sync", headers=headers).json()
    assert first == {"fetched": 2, "inserted": 2, "source": "USGS"}

    second = client.post("/api/earth/sync", headers=headers).json()
    assert second["inserted"] == 0  # same URLs, nothing new stored


def test_sync_reports_unreachable_feed_as_502(client, monkeypatch):
    headers = _auth(client)

    def offline(timeout=10.0):
        raise EarthFeedError("public feed unavailable: ConnectError")

    monkeypatch.setattr(earth, "fetch_usgs_payload", offline)
    r = client.post("/api/earth/sync", headers=headers)
    assert r.status_code == 502
    assert "unavailable" in r.json()["detail"]


def test_events_filter_by_radius(client, monkeypatch):
    headers = _auth(client)
    monkeypatch.setattr(earth, "fetch_usgs_payload", lambda timeout=10.0: SAMPLE)
    client.post("/api/earth/sync", headers=headers)

    body = client.get("/api/earth/events?lat=-6.8&lon=39.3&radius_km=100",
                      headers=headers).json()
    assert body["total"] == 1
    assert body["items"][0]["distance_km"] < 1
    assert body["items"][0]["is_demo"] is False


def test_events_need_both_lat_and_lon(client):
    headers = _auth(client)
    assert client.get("/api/earth/events?lat=1", headers=headers).status_code == 422


def test_analysis_counts_and_nearest(client, monkeypatch):
    headers = _auth(client)
    monkeypatch.setattr(earth, "fetch_usgs_payload", lambda timeout=10.0: SAMPLE)
    client.post("/api/earth/sync", headers=headers)

    body = client.get("/api/earth/analysis?lat=-6.8&lon=39.3&radius_km=500",
                      headers=headers).json()
    assert body["event_count"] == 1
    assert body["max_magnitude"] == 4.2
    assert body["nearest_distance_km"] < 1
    assert "not a risk level" in body["disclaimer"]


def test_empty_area_analysis(client):
    headers = _auth(client)
    body = client.get("/api/earth/analysis?lat=0&lon=0&radius_km=10",
                      headers=headers).json()
    assert body["event_count"] == 0
    assert body["max_magnitude"] is None
    assert body["nearest_title"] is None
