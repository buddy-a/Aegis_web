"""Audit logging: every auth event is written to the audit_logs table."""
from sqlalchemy.orm import Session

from .models import AuditLog


def log_event(db: Session, actor: str, action: str, detail: str = "") -> None:
    db.add(AuditLog(actor=actor[:64], action=action[:64], detail=detail[:500]))
    db.commit()
