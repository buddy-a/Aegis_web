"""Cyber Defense endpoints: import authorised login logs, then review the alerts they produce."""
import ipaddress
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from ..audit import log_event
from ..cyber_rules import analyze_logs
from ..db import get_db
from ..models import SecurityLog, User
from .auth import get_current_user, require_roles

router = APIRouter(prefix="/api/cyber", tags=["cyber"])

MAX_ENTRIES_PER_BATCH = 1000
DISCLAIMER = (
    "Defensive review of login logs you are authorised to hold. "
    "Each alert is a lead for a person to check, not proof of an attack."
)


class LogEntry(BaseModel):
    timestamp: datetime
    username: str = Field(min_length=1, max_length=64)
    ip_address: str = Field(max_length=45)
    event_type: Literal["login"] = "login"
    outcome: Literal["success", "failure"]
    source: str = Field(default="uploaded", max_length=64)

    @field_validator("ip_address")
    @classmethod
    def _valid_ip(cls, value: str) -> str:
        try:
            ipaddress.ip_address(value)
        except ValueError:
            raise ValueError("ip_address must be a valid IPv4 or IPv6 address")
        return value


class LogBatch(BaseModel):
    entries: list[LogEntry] = Field(min_length=1, max_length=MAX_ENTRIES_PER_BATCH)


class LogAccepted(BaseModel):
    accepted: int


class AlertOut(BaseModel):
    rule: str
    severity: str
    title: str
    description: str
    recommendation: str
    username: str | None
    ip_address: str | None
    count: int
    first_seen: datetime
    last_seen: datetime


class AlertsResponse(BaseModel):
    total_logs: int
    demo_logs: int
    counts: dict[str, int]
    alerts: list[AlertOut]
    disclaimer: str = DISCLAIMER


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


@router.post("/logs", status_code=status.HTTP_201_CREATED, response_model=LogAccepted)
def ingest_logs(
    batch: LogBatch,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "analyst")),
) -> LogAccepted:
    for e in batch.entries:
        db.add(SecurityLog(
            occurred_at=_aware(e.timestamp),
            username=e.username,
            ip_address=e.ip_address,
            outcome=e.outcome,
            source=e.source,
            is_demo=False,
            created_by=user.username,
        ))
    db.commit()
    log_event(db, user.username, "cyber_logs_import", f"entries={len(batch.entries)}")
    return LogAccepted(accepted=len(batch.entries))


@router.get("/alerts", response_model=AlertsResponse)
def list_alerts(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> AlertsResponse:
    rows = db.query(SecurityLog).order_by(SecurityLog.occurred_at).all()
    records = [
        {
            "occurred_at": _aware(r.occurred_at),
            "username": r.username,
            "ip_address": r.ip_address,
            "outcome": r.outcome,
        }
        for r in rows
    ]
    alerts = analyze_logs(records)
    counts = {"high": 0, "medium": 0, "low": 0}
    for a in alerts:
        counts[a["severity"]] += 1
    return AlertsResponse(
        total_logs=len(rows),
        demo_logs=sum(1 for r in rows if r.is_demo),
        counts=counts,
        alerts=[AlertOut(**a) for a in alerts],
    )
