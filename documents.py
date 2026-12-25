"""Investigate endpoints: upload plain-text documents, list them, read one with its extraction."""
import os
from datetime import datetime

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..analysis import extract_entities, extract_timeline
from ..audit import log_event
from ..db import get_db
from ..models import Document, User
from .auth import get_current_user, require_roles

router = APIRouter(prefix="/api/documents", tags=["investigate"])

MAX_BYTES = 1_000_000  # 1 MB. Plain text only in Phase 5.
ALLOWED_EXTENSIONS = {".txt", ".md", ".csv", ".log"}


class DocumentSummary(BaseModel):
    id: int
    title: str
    filename: str
    size_bytes: int
    created_at: datetime


class DocumentListPage(BaseModel):
    total: int
    items: list[DocumentSummary]


class Entities(BaseModel):
    emails: list[str]
    urls: list[str]
    ip_addresses: list[str]


class TimelineItem(BaseModel):
    date: str
    snippet: str


class DocumentDetail(DocumentSummary):
    content: str
    entities: Entities
    timeline: list[TimelineItem]
    disclaimer: str = (
        "Extracted automatically by pattern matching. "
        "Check every item against the source before relying on it."
    )


def _summary(doc: Document) -> DocumentSummary:
    return DocumentSummary(
        id=doc.id,
        title=doc.title,
        filename=doc.filename,
        size_bytes=doc.size_bytes,
        created_at=doc.created_at,
    )


def _detail(doc: Document) -> DocumentDetail:
    entities = extract_entities(doc.content)
    return DocumentDetail(
        **_summary(doc).model_dump(),
        content=doc.content,
        entities=Entities(**entities),
        timeline=[TimelineItem(**t) for t in extract_timeline(doc.content)],
    )


@router.post("", status_code=201, response_model=DocumentDetail)
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "analyst")),
) -> DocumentDetail:
    filename =os.path.basename(file.filename or "").strip()
    extension = os.path.splitext(filename)[1].lower()
    if not filename or extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail=f"Only plain text files are accepted: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    raw = await file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File is larger than 1 MB")
    if not raw.strip():
        raise HTTPException(status_code=422, detail="File is empty")
    if b"\x00" in raw:
        raise HTTPException(status_code=415, detail="File looks binary, not plain text")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=415, detail="File must be UTF-8 text")

    doc = Document(
        title=filename[: -len(extension)][:200] or filename[:200],
        filename=filename[:255],
        content=text,
        size_bytes=len(raw),
        created_by=user.username,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    log_event(db, user.username, "document_upload", f"id={doc.id} file={doc.filename}")
    return _detail(doc)


@router.get("", response_model=DocumentListPage)
def list_documents(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> DocumentListPage:
    rows = db.query(Document).order_by(Document.created_at.desc(), Document.id.desc()).all()
    return DocumentListPage(total=len(rows), items=[_summary(r) for r in rows])


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(
    document_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> DocumentDetail:
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="document not found")
    return _detail(doc)
