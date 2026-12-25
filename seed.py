"""Demo data seeder. Every row is marked is_demo=True and labelled DEMO in its title.

These are fictional sample rows for testing layout and filters. They are NOT real news or real events.
Run after migrations: python -m app.seed
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from .db import SessionLocal
from .models import IntelEvent, SecurityLog

# (title, summary, category, source_name, latitude, longitude, days_ago)
DEMO_EVENTS = [
    ("DEMO: Sample coastal weather alert", "Fictional sample row for layout testing.",
     "environment", "DEMO SOURCE", -6.8, 39.3, 1),
    ("DEMO: Sample phishing wave report", "Fictional sample row. Not a real threat feed.",
     "cyber", "DEMO SOURCE", None, None, 2),
    ("DEMO: Sample regional trade summary", "Fictional sample row for the Globe module.",
     "global", "DEMO SOURCE", 51.5, -0.1, 3),
    ("DEMO: Sample document timeline entry", "Fictional sample row for the Investigate module.",
     "investigation", "DEMO SOURCE", None, None, 5),
    ("DEMO: Sample login anomaly", "Fictional sample row. Not a real account or log.",
     "cyber", "DEMO SOURCE", 40.7, -74.0, 7),
    ("DEMO: Sample flood extent observation", "Fictional sample row for the Earth Observer module.",
     "environment", "DEMO SOURCE", 23.8, 90.4, 9),
]


def seed_demo_events(db: Session) -> int:
    """Insert demo rows once. Returns the number inserted (0 if already seeded)."""
    existing = (
        db.query(func.count(IntelEvent.id)).filter(IntelEvent.is_demo.is_(True)).scalar() or 0
    )
    if existing:
        return 0

    now = datetime.now(timezone.utc)
    for title, summary, category, source, lat, lon, days_ago in DEMO_EVENTS:
        db.add(
            IntelEvent(
                title=title,
                summary=summary,
                category=category,
                source_name=source,
                source_url=None,
                latitude=lat,
                longitude=lon,
                occurred_at=now - timedelta(days=days_ago),
                is_demo=True,
            )
        )
    db.commit()
    return len(DEMO_EVENTS)


def seed_demo_cyber_logs(db: Session) -> int:
    """Insert a small fictional login sequence that triggers each rule once.

    Uses documentation IP ranges (RFC 5737) and the account name demo_user. Not real logs.
    Returns the number inserted (0 if already seeded).
    """
    existing = (
        db.query(func.count(SecurityLog.id)).filter(SecurityLog.is_demo.is_(True)).scalar() or 0
    )
    if existing:
        return 0

    now = datetime.now(timezone.utc)
    base = now.replace(hour=2, minute=0, second=0, microsecond=0)  # 02:00 UTC, off-hours
    rows = [
        # Six failed attempts from one IP, one minute apart, then a success from the same IP.
        *[(base - timedelta(minutes=6 - i), "203.0.113.7", "failure") for i in range(6)],
        (base, "203.0.113.7", "success"),
        # Two more successes from other networks within the hour.
        (base + timedelta(minutes=2), "198.51.100.20", "success"),
        (base + timedelta(minutes=4), "192.0.2.44", "success"),
    ]
    for ts, ip, outcome in rows:
        db.add(SecurityLog(
            occurred_at=ts,
            username="demo_user",
            ip_address=ip,
            outcome=outcome,
            source="DEMO SOURCE",
            is_demo=True,
            created_by="seed",
        ))
    db.commit()
    return len(rows)


if __name__ == "__main__":
    with SessionLocal() as session:
        print(f"seeded {seed_demo_events(session)} demo events")
        print(f"seeded {seed_demo_cyber_logs(session)} demo login logs")
