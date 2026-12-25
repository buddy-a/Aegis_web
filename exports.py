"""CSV exports. Vault files are never exported: they stay encrypted and are read one at a time."""
import csv
import io

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..audit import log_event
from ..cyber_rules import analyze_logs
from ..db import get_db
from ..models import AuditLog, Document, SecurityLog, User
from .auth import require_roles

router = APIRouter(prefix="/api/exports", tags=["exports"])

_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def _safe(value) -> str:
    """Stop spreadsheet formula injection: a cell starting with = or + is shown as text."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(_FORMULA_START) else text


def _csv_response(headers: list[str], rows: list[list]) -> Response:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([_safe(c) for c in row])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{headers[0]}-export.csv"'},
    )


@router.get("/documents.csv")
def export_documents(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "analyst")),
) -> Response:
    rows = db.query(Document).order_by(Document.id).all()
    data = [[d.id, d.title, d.filename, d.size_bytes, d.created_at.isoformat()] for d in rows]
    log_event(db, user.username, "export_documents", f"rows={len(data)}")
    return _csv_response(["documents", "id", "title", "filename", "size_bytes", "created_at"], data)


@router.get("/alerts.csv")
def export_alerts(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "analyst")),
) -> Response:
    from ..routers.cyber import _aware  # same rule as the alerts endpoint

    rows = db.query(SecurityLog).order_by(SecurityLog.occurred_at).all()
    records = [{"occurred_at": _aware(r.occurred_at), "username": r.username,
                "ip_address": r.ip_address, "outcome": r.outcome} for r in rows]
    alerts = analyze_logs(records)
    data = [[a["severity"], a["rule"], a["title"], a["username"] or "", a["ip_address"] or "",
             a["count"], a["first_seen"].isoformat(), a["last_seen"].isoformat()]
            for a in alerts]
    log_event(db, user.username, "export_alerts", f"rows={len(data)}")
    return _csv_response(
        ["alerts", "severity", "rule", "title", "username", "ip_address", "count",
         "first_seen", "last_seen"],
        data,
    )


@router.get("/audit.csv")
def export_audit(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin")),
) -> Response:
    rows = db.query(AuditLog).order_by(AuditLog.id).all()
    data = [[r.id, r.created_at.isoformat(), r.actor, r.action, r.detail] for r in rows]
    log_event(db, user.username, "export_audit", f"rows={len(data)}")
    return _csv_response(["audit", "id", "created_at", "actor", "action", "detail"], data)
