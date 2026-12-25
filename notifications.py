"""In-app alerts. The phone asks every minute for anything new since its last check.

Nothing is pushed to the phone. Notifications appear only while the app is open.
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..cyber_rules import analyze_logs
from ..db import get_db
from ..models import IntelEvent, NewsItem, SecurityLog, User
from .auth import get_current_user

router = APIRouter(prefix="/api/notifications", tags=["notifications"])

MAJOR_QUAKE_MAGNITUDE = 6.0


class NotificationItem(BaseModel):
    kind: str
    title: str
    at: datetime


class NotificationSummary(BaseModel):
    since: datetime
    high_alerts: int
    major_quakes: int
    news: int
    latest: list[NotificationItem]


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


@router.get("", response_model=NotificationSummary)
def summary(
    since: datetime | None = Query(None, description="ISO time. Default: last 24 hours."),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> NotificationSummary:
    cutoff = _aware(since) if since else datetime.now(timezone.utc) - timedelta(hours=24)
    latest: list[NotificationItem] = []

    rows = db.query(SecurityLog).order_by(SecurityLog.occurred_at).all()
    records = [{"occurred_at": _aware(r.occurred_at), "username": r.username,
                "ip_address": r.ip_address, "outcome": r.outcome} for r in rows]
    new_high = [
        a for a in analyze_logs(records)
        if a["severity"] == "high" and _aware(a["last_seen"]) > cutoff
    ]
    for a in new_high[:5]:
        latest.append(NotificationItem(kind="alert", title=a["title"], at=_aware(a["last_seen"])))

    quakes = (
        db.query(IntelEvent)
        .filter(IntelEvent.category == "environment",
                IntelEvent.magnitude >= MAJOR_QUAKE_MAGNITUDE)
        .all()
    )
    new_quakes = [q for q in quakes if _aware(q.occurred_at) > cutoff]
    for q in new_quakes[:5]:
        latest.append(NotificationItem(kind="quake", title=q.title, at=_aware(q.occurred_at)))

    new_news = (
        db.query(NewsItem)
        .filter(NewsItem.fetched_at > cutoff)
        .order_by(NewsItem.fetched_at.desc())
        .limit(5)
        .all()
    )
    news_count = db.query(NewsItem).filter(NewsItem.fetched_at > cutoff).count()
    for n in new_news:
        latest.append(NotificationItem(kind="news", title=n.title, at=_aware(n.fetched_at)))

    latest.sort(key=lambda i: i.at, reverse=True)
    return NotificationSummary(
        since=cutoff,
        high_alerts=len(new_high),
        major_quakes=len(new_quakes),
        news=news_count,
        latest=latest[:10],
    )
