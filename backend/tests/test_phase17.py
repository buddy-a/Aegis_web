from datetime import datetime, timedelta, timezone

from app.backup import backup_sqlite, sqlite_file_from_url, table_counts, verify_sqlite_backup
from app.db import SessionLocal
from app.models import IntelEvent, User
from app.news import parse_rss
from app.routers import news as news_router
from app.security import hash_password

PWD = "correct-horse-battery"

SAMPLE_RSS = """<?xml version="1.0"?>
<rss version="2.0"><channel>
<item><title>Patch now</title><link>https://example.org/a</link>
  <description>&lt;p&gt;Update &lt;b&gt;today&lt;/b&gt;&lt;/p&gt;</description>
  <pubDate>Mon, 07 Dec 2026 06:00:00 GMT</pubDate></item>
<item><title>No link here</title></item>
<item><title>Second</title><link>https://example.org/b</link></item>
</channel></rss>"""


def _admin(client):
    client.post("/api/auth/register", json={"username": "ramson", "password": PWD})
    r = client.post("/api/auth/login", json={"username": "ramson", "password": PWD})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _user(client, name, role):
    with SessionLocal() as db:
        db.add(User(username=name, password_hash=hash_password(PWD), role=role))
        db.commit()
    r = client.post("/api/auth/login", json={"username": name, "password": PWD})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_parse_rss_strips_html_and_skips_bad_items():
    items = parse_rss(SAMPLE_RSS, "Test feed")
    assert [i["title"] for i in items] == ["Patch now", "Second"]
    assert items[0]["summary"] == "Update today"
    assert items[0]["source"] == "Test feed"


def test_sync_stores_new_links_once(client, monkeypatch):
    h = _admin(client)
    monkeypatch.setattr(news_router.news_feeds, "NEWS_FEEDS", {"Test": "https://x.example/rss"})
    from app.routers.news import sync_feeds
    with SessionLocal() as db:
        one = sync_feeds(db, fetch=lambda url: SAMPLE_RSS)
        two = sync_feeds(db, fetch=lambda url: SAMPLE_RSS)
    assert one.inserted == 2
    assert two.inserted == 0
    listed = client.get("/api/news", headers=h).json()
    assert listed["total"] == 2


def test_failed_feed_is_reported_not_fatal(client, monkeypatch):
    from app.news import NewsFeedError
    _admin(client)
    monkeypatch.setattr(news_router.news_feeds, "NEWS_FEEDS",
                        {"Good": "https://g.example", "Bad": "https://b.example"})

    def fake(url):
        if "b.example" in url:
            raise NewsFeedError("down")
        return SAMPLE_RSS

    with SessionLocal() as db:
        result = news_router.sync_feeds(db, fetch=fake)
    assert result.feeds_ok == ["Good"]
    assert result.feeds_failed == ["Bad"]


def test_viewer_reads_news_but_cannot_sync(client):
    _admin(client)
    viewer = _user(client, "viewer1", "viewer")
    assert client.get("/api/news", headers=viewer).status_code == 200
    assert client.post("/api/news/sync", headers=viewer).status_code == 403


def test_notifications_count_new_news_and_quakes(client):
    h = _admin(client)
    with SessionLocal() as db:
        db.add(IntelEvent(title="Big quake", summary="s", category="environment",
                          source_name="USGS", occurred_at=datetime.now(timezone.utc),
                          magnitude=6.5, is_demo=False))
        db.commit()
    since = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    body = client.get("/api/notifications", params={"since": since}, headers=h).json()
    assert body["major_quakes"] == 1
    assert body["high_alerts"] == 0
    assert any(i["kind"] == "quake" for i in body["latest"])


def test_exports_are_role_limited_and_safe(client):
    h = _admin(client)
    analyst = _user(client, "analyst1", "analyst")
    viewer = _user(client, "viewer1", "viewer")
    client.post("/api/documents", headers=analyst,
                files={"file": ("=cmd.txt", b"Mail ops@example.org on 2026-03-02", "text/plain")})

    assert client.get("/api/exports/documents.csv", headers=viewer).status_code == 403
    docs = client.get("/api/exports/documents.csv", headers=analyst)
    assert docs.status_code == 200
    assert docs.text.startswith("documents,id,title")
    assert "'=cmd" in docs.text  # formula injection neutralised

    assert client.get("/api/exports/audit.csv", headers=analyst).status_code == 403
    audit = client.get("/api/exports/audit.csv", headers=h)
    assert audit.status_code == 200
    assert audit.text.startswith("audit,id,created_at")
    assert client.get("/api/exports/alerts.csv", headers=analyst).status_code == 200


def test_backup_copies_and_verifies(client, tmp_path):
    from app.config import DATABASE_URL
    src = sqlite_file_from_url(DATABASE_URL)
    _admin(client)
    dst = str(tmp_path / "copy.db")
    backup_sqlite(src, dst)
    assert verify_sqlite_backup(src, dst)
    assert table_counts(dst)["users"] == 1


def test_backup_verification_catches_a_bad_copy(client, tmp_path):
    import sqlite3
    from contextlib import closing
    from app.config import DATABASE_URL
    src = sqlite_file_from_url(DATABASE_URL)
    _admin(client)
    dst = str(tmp_path / "bad.db")
    backup_sqlite(src, dst)
    with closing(sqlite3.connect(dst)) as conn:
        conn.execute("DELETE FROM users")
        conn.commit()
    assert not verify_sqlite_backup(src, dst)
