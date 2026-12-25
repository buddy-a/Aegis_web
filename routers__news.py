"""News endpoints: anyone signed in can read stored headlines. Analysts and admins sync from the feeds."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import news as news_feeds
from ..audit import log_event
from ..db import get_db
from ..models import NewsItem, User
from .auth import get_current_user, require_roles

router = APIRouter(prefix="/api/news", tags=["news"])


class NewsOut(BaseModel):
    id: int
    source: str
    title: str
    link: str
    summary: str
    published_at: datetime


class NewsPage(BaseModel):
    total: int
    items: list[NewsOut]


class SyncOut(BaseModel):
    inserted: int
    feeds_ok: list[str]
    feeds_failed: list[str]


def sync_feeds(db: Session, fetch=news_feeds.fetch_feed) -> SyncOut:
    """Fetch each feed, store new links only. A failing feed is reported, not fatal."""
    now = datetime.now(timezone.utc)
    known = {link for (link,) in db.query(NewsItem.link).all()}
    inserted, ok, failed = 0, [], []
    for name, url in news_feeds.NEWS_FEEDS.items():
        try:
            items = news_feeds.parse_rss(fetch(url), name)
        except (news_feeds.NewsFeedError, Exception):  # noqa: BLE001 - any bad feed is reported
            failed.append(name)
            continue
        ok.append(name)
        for item in items:
            if item["link"] in known:
                continue
            db.add(NewsItem(**item, fetched_at=now))
            known.add(item["link"])
            inserted += 1
    db.commit()
    return SyncOut(inserted=inserted, feeds_ok=ok, feeds_failed=failed)


@router.get("", response_model=NewsPage)
def list_news(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> NewsPage:
    rows = db.query(NewsItem).order_by(NewsItem.published_at.desc(), NewsItem.id.desc()).all()
    items = [NewsOut(id=r.id, source=r.source, title=r.title, link=r.link,
                     summary=r.summary, published_at=r.published_at) for r in rows[:limit]]
    return NewsPage(total=len(rows), items=items)


@router.post("/sync", response_model=SyncOut)
def sync(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "analyst")),
) -> SyncOut:
    result = sync_feeds(db)
    if not result.feeds_ok:
        raise HTTPException(status_code=502, detail="no news feed could be reached")
    log_event(db, user.username, "news_sync",
              f"inserted={result.inserted} failed={len(result.feeds_failed)}")
    return result
