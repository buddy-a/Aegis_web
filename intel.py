"""Intel events and Command Center summary. Demo rows are flagged with is_demo."""
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import IntelEvent, User
from .auth import get_current_user

router = APIRouter(prefix="/api", tags=["intel"])

Category = Literal["global", "cyber", "investigation", "environment"]


class EventOut(BaseModel):
    id: int
    title: str
    summary: str
    category: str
    source_name: str
    source_url: str | None
    latitude: float | None
    longitude: float | None
    occurred_at: datetime
    is_demo: bool


class EventPage(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[EventOut]


class CategoryCount(BaseModel):
    category: str
    count: int


class CommandSummary(BaseModel):
    total_events: int
    demo_events: int
    by_category: list[CategoryCount]
    latest: list[EventOut]


def _newest_first(query):
    return query.order_by(IntelEvent.occurred_at.desc(), IntelEvent.id.desc())


@router.get("/intel/events", response_model=EventPage)
def list_events(
    category: Category | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> EventPage:
    query = db.query(IntelEvent)
    if category:
        query = query.filter(IntelEvent.category == category)
    total = query.count()
    rows = _newest_first(query).offset(offset).limit(limit).all()
    return EventPage(
        total=total,
        limit=limit,
        offset=offset,
        items=[EventOut.model_validate(r, from_attributes=True) for r in rows],
    )


@router.get("/command/summary", response_model=CommandSummary)
def command_summary(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> CommandSummary:
    total = db.query(func.count(IntelEvent.id)).scalar() or 0
    demo = db.query(func.count(IntelEvent.id)).filter(IntelEvent.is_demo.is_(True)).scalar() or 0
    counts = (
        db.query(IntelEvent.category, func.count(IntelEvent.id))
        .group_by(IntelEvent.category)
        .order_by(IntelEvent.category)
        .all()
    )
    latest = _newest_first(db.query(IntelEvent)).limit(5).all()
    return CommandSummary(
        total_events=total,
        demo_events=demo,
        by_category=[CategoryCount(category=c, count=n) for c, n in counts],
        latest=[EventOut.model_validate(r, from_attributes=True) for r in latest],
    )
