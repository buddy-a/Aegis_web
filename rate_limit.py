"""Failed-attempt limits for sign-in and password reset.

After MAX_FAILURES wrong tries inside WINDOW, the key is locked for LOCK.
Trade-off: someone guessing a username can lock that user out for a while. That is
accepted here because a lock is short and brute force is worse.
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from .models import LoginAttempt

MAX_FAILURES = 5
WINDOW = timedelta(minutes=15)
LOCK = timedelta(minutes=15)
LOCKED_DETAIL = "too many attempts. Try again in a few minutes."


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def _row(db: Session, key: str) -> LoginAttempt | None:
    return db.query(LoginAttempt).filter(LoginAttempt.key == key).first()


def is_locked(db: Session, key: str) -> bool:
    row = _row(db, key)
    return bool(row and row.locked_until and _aware(row.locked_until) > _now())


def record_failure(db: Session, key: str) -> bool:
    """Count one failure. Returns True if this failure started a lock."""
    now = _now()
    row = _row(db, key)
    if row is None:
        row = LoginAttempt(key=key, failures=0, window_start=now)
        db.add(row)
    if _aware(row.window_start) < now - WINDOW:
        row.failures = 0
        row.window_start = now
    row.failures += 1
    locked = row.failures >= MAX_FAILURES
    if locked:
        row.locked_until = now + LOCK
        row.failures = 0
        row.window_start = now
    db.commit()
    return locked


def clear(db: Session, key: str) -> None:
    row = _row(db, key)
    if row is not None:
        db.delete(row)
        db.commit()
