"""Globe endpoint: only events that have a location, for the map and its list."""
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import IntelEvent, User
from .auth import get_current_user
from .intel import Category

router = APIRouter(prefix="/api/globe", tags=["globe"])


class GlobeEventOut(BaseModel):
    id: int
    title: str
    summary: str
    category: str
    source_name: str
    source_url: str | None
    latitude: float
    longitude: float
    occurred_at: datetime
    is_demo: bool


class GlobePage(BaseModel):
    total: int
    limit: int
    items: list[GlobeEventOut]


@router.get("/events", response_model=GlobePage)
def globe_events(
    category: Category | None = None,
    limit: int = Query(100, ge=1, le=200),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> GlobePage:
    # Only rows with coordinates can be pinned on the map.
    query = db.query(IntelEvent).filter(
        IntelEvent.latitude.is_not(None),
        IntelEvent.longitude.is_not(None),
    )
    if category:
        query = query.filter(IntelEvent.category == category)
    total = query.count()
    rows = query.order_by(IntelEvent.occurred_at.desc(), IntelEvent.id.desc()).limit(limit).all()
    return GlobePage(
        total=total,
        limit=limit,
        items=[GlobeEventOut.model_validate(r, from_attributes=True) for r in rows],
    )
