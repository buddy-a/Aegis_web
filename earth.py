"""Earth Observer endpoints: sync the public USGS feed, list environment events, analyse an area.

Analysis describes REPORTED events only. It is not a risk score or a forecast.
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import earth
from ..audit import log_event
from ..db import get_db
from ..models import IntelEvent, User
from .auth import get_current_user, require_roles

router = APIRouter(prefix="/api/earth", tags=["earth"])

ANALYSIS_DISCLAIMER = (
    "Counts and distances describe reported events only. This is not a risk level or a forecast. "
    "Check official agencies for warnings and advice."
)


class SyncResult(BaseModel):
    fetched: int
    inserted: int
    source: str


class EarthEventOut(BaseModel):
    id: int
    title: str
    summary: str
    source_name: str
    source_url: str | None
    latitude: float | None
    longitude: float | None
    magnitude: float | None
    occurred_at: datetime
    is_demo: bool
    distance_km: float | None


class EarthEventPage(BaseModel):
    total: int
    items: list[EarthEventOut]


class AreaAnalysis(BaseModel):
    lat: float
    lon: float
    radius_km: float
    days: int
    event_count: int
    max_magnitude: float | None
    nearest_title: str | None
    nearest_distance_km: float | None
    disclaimer: str = ANALYSIS_DISCLAIMER


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def _environment_rows(db: Session, days: int) -> list[IntelEvent]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    rows = (
        db.query(IntelEvent)
        .filter(IntelEvent.category == "environment")
        .order_by(IntelEvent.occurred_at.desc(), IntelEvent.id.desc())
        .limit(1000)
        .all()
    )
    return [r for r in rows if _aware(r.occurred_at) >= cutoff]


@router.post("/sync", response_model=SyncResult)
def sync_public_feed(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "analyst")),
) -> SyncResult:
    try:
        payload = earth.fetch_usgs_payload()
    except earth.EarthFeedError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    parsed = earth.parse_usgs_geojson(payload)
    known = {
        url for (url,) in db.query(IntelEvent.source_url)
        .filter(IntelEvent.source_name == earth.USGS_SOURCE).all()
    }
    inserted = 0
    for item in parsed:
        if item["source_url"] and item["source_url"] in known:
            continue  # already stored on an earlier sync
        db.add(IntelEvent(**item, is_demo=False))
        inserted += 1
    db.commit()
    log_event(db, user.username, "earth_sync", f"fetched={len(parsed)} inserted={inserted}")
    return SyncResult(fetched=len(parsed), inserted=inserted, source=earth.USGS_SOURCE)


@router.get("/events", response_model=EarthEventPage)
def list_events(
    days: int = Query(30, ge=1, le=365),
    lat: float | None = Query(None, ge=-90, le=90),
    lon: float | None = Query(None, ge=-180, le=180),
    radius_km: float = Query(200, gt=0, le=20000),
    limit: int = Query(100, ge=1, le=200),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> EarthEventPage:
    if (lat is None) != (lon is None):
        raise HTTPException(status_code=422, detail="give both lat and lon, or neither")

    items: list[EarthEventOut] = []
    for r in _environment_rows(db, days):
        distance = None
        if lat is not None and lon is not None:
            if r.latitude is None or r.longitude is None:
                continue
            distance = earth.haversine_km(lat, lon, r.latitude, r.longitude)
            if distance > radius_km:
                continue
        items.append(EarthEventOut(
            id=r.id, title=r.title, summary=r.summary, source_name=r.source_name,
            source_url=r.source_url, latitude=r.latitude, longitude=r.longitude,
            magnitude=r.magnitude, occurred_at=_aware(r.occurred_at), is_demo=r.is_demo,
            distance_km=round(distance, 1) if distance is not None else None,
        ))
    items.sort(key=lambda i: i.occurred_at, reverse=True)
    return EarthEventPage(total=len(items), items=items[:limit])


@router.get("/analysis", response_model=AreaAnalysis)
def analyse_area(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    radius_km: float = Query(200, gt=0, le=20000),
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> AreaAnalysis:
    inside = []
    for r in _environment_rows(db, days):
        if r.latitude is None or r.longitude is None:
            continue
        d = earth.haversine_km(lat, lon, r.latitude, r.longitude)
        if d <= radius_km:
            inside.append((d, r))

    magnitudes = [r.magnitude for _, r in inside if r.magnitude is not None]
    nearest = min(inside, key=lambda pair: pair[0]) if inside else None
    return AreaAnalysis(
        lat=lat,
        lon=lon,
        radius_km=radius_km,
        days=days,
        event_count=len(inside),
        max_magnitude=max(magnitudes) if magnitudes else None,
        nearest_title=nearest[1].title if nearest else None,
        nearest_distance_km=round(nearest[0], 1) if nearest else None,
    )
