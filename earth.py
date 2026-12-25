"""Earth Observer helpers: public earthquake feed (USGS) parsing, fetching and distance maths.

Source: USGS Earthquake Hazards Program GeoJSON feed. Public, no API key.
https://earthquake.usgs.gov/earthquakes/feed/
Nothing is invented here. If the feed cannot be reached, the caller gets an error, not sample data.
"""
import math
from datetime import datetime, timezone

import httpx

USGS_FEED_URL = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson"
USGS_SOURCE = "USGS"
EARTH_RADIUS_KM = 6371.0


class EarthFeedError(RuntimeError):
    pass


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two points, in kilometres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def parse_usgs_geojson(payload: dict) -> list[dict]:
    """Turn a USGS GeoJSON payload into event dicts ready for storage."""
    events: list[dict] = []
    for feature in payload.get("features", []):
        props = feature.get("properties") or {}
        geometry = feature.get("geometry") or {}
        coords = geometry.get("coordinates") or []
        if len(coords) < 3 or props.get("time") is None or props.get("mag") is None:
            continue  # skip anything incomplete rather than guessing
        lon, lat, depth_km = coords[0], coords[1], coords[2]
        mag = float(props["mag"])
        place = props.get("place") or "unknown location"
        events.append({
            "title": f"M{mag:.1f} earthquake, {place}"[:200],
            "summary": f"Magnitude {mag:.1f}, depth {depth_km} km. Source: USGS public feed.",
            "category": "environment",
            "source_name": USGS_SOURCE,
            "source_url": (props.get("url") or "")[:500] or None,
            "latitude": float(lat),
            "longitude": float(lon),
            "magnitude": mag,
            "occurred_at": datetime.fromtimestamp(props["time"] / 1000, tz=timezone.utc),
        })
    return events


def fetch_usgs_payload(timeout: float = 10.0) -> dict:
    """Download the public feed. Raises EarthFeedError on any network or format problem."""
    try:
        res = httpx.get(USGS_FEED_URL, timeout=timeout)
        res.raise_for_status()
        return res.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise EarthFeedError(f"public feed unavailable: {exc.__class__.__name__}")
