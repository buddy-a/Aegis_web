"""Secure Vault: encrypted file storage with owner-controlled sharing and an audit trail.

Access rules:
- The owner can do everything with a file.
- A user with a grant can list it and download it.
- Anyone else gets 404, so the file's existence is not revealed.
- Every read, grant, revoke and denied attempt is written to the file's audit history.
"""
import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..audit import log_event
from ..db import get_db
from ..models import User, VaultAudit, VaultFile, VaultGrant
from ..vault_crypto import VaultDecryptError, VaultNotConfigured, decrypt_bytes, encrypt_bytes
from .auth import get_current_user, require_roles

WRITE_ROLES = ("admin", "analyst")

router = APIRouter(prefix="/api/vault", tags=["vault"])

MAX_BYTES = 5_000_000  # 5 MB per file in Phase 7
CATEGORIES = {"evidence", "reports", "contacts", "other"}


class VaultFileOut(BaseModel):
    id: int
    filename: str
    category: str
    size_bytes: int
    owner: str
    is_owner: bool
    shared_with: list[str]
    created_at: datetime


class VaultFileList(BaseModel):
    total: int
    items: list[VaultFileOut]


class AuditOut(BaseModel):
    actor: str
    action: str
    created_at: datetime


class GrantIn(BaseModel):
    username: str = Field(min_length=3, max_length=64)


def _record(db: Session, file_id: int, actor: str, action: str) -> None:
    db.add(VaultAudit(file_id=file_id, actor=actor, action=action,
                      created_at=datetime.now(timezone.utc)))
    db.commit()


def _shared_with(db: Session, file_id: int) -> list[str]:
    grants = db.query(VaultGrant).filter(VaultGrant.file_id == file_id).all()
    return sorted(g.username for g in grants)


def _out(db: Session, f: VaultFile, viewer: User) -> VaultFileOut:
    is_owner = f.owner_username == viewer.username
    return VaultFileOut(
        id=f.id,
        filename=f.filename,
        category=f.category,
        size_bytes=f.size_bytes,
        owner=f.owner_username,
        is_owner=is_owner,
        shared_with=_shared_with(db, f.id) if is_owner else [],
        created_at=f.created_at,
    )


def _accessible(db: Session, file_id: int, user: User, owner_only: bool = False) -> VaultFile:
    """Return the file if the user may see it. Otherwise 404, and the attempt is audited."""
    f = db.get(VaultFile, file_id)
    if f is None:
        raise HTTPException(status_code=404, detail="file not found")
    is_owner = f.owner_username == user.username
    if owner_only and not is_owner:
        _record(db, f.id, user.username, "denied")
        raise HTTPException(status_code=404, detail="file not found")
    if not is_owner:
        granted = (
            db.query(VaultGrant)
            .filter(VaultGrant.file_id == f.id, VaultGrant.username == user.username)
            .first()
        )
        if granted is None:
            _record(db, f.id, user.username, "denied")
            raise HTTPException(status_code=404, detail="file not found")
    return f


def _key_error(exc: Exception) -> HTTPException:
    return HTTPException(status_code=503, detail=str(exc))


@router.post("/files", status_code=status.HTTP_201_CREATED, response_model=VaultFileOut)
async def upload_file(
    file: UploadFile = File(...),
    category: str = Form("other"),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*WRITE_ROLES)),
) -> VaultFileOut:
    if category not in CATEGORIES:
        raise HTTPException(status_code=422,
                            detail=f"category must be one of: {', '.join(sorted(CATEGORIES))}")
    filename = os.path.basename(file.filename or "").strip()
    if not filename:
        raise HTTPException(status_code=422, detail="filename is required")

    raw = await file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File is larger than 5 MB")
    if not raw:
        raise HTTPException(status_code=422, detail="File is empty")

    try:
        ciphertext = encrypt_bytes(raw)
    except VaultNotConfigured as exc:
        raise _key_error(exc)

    f = VaultFile(
        owner_username=user.username,
        filename=filename[:255],
        category=category,
        size_bytes=len(raw),
        ciphertext=ciphertext,
    )
    db.add(f)
    db.commit()
    db.refresh(f)
    _record(db, f.id, user.username, "upload")
    log_event(db, user.username, "vault_upload", f"id={f.id} category={category}")
    return _out(db, f, user)


@router.get("/files", response_model=VaultFileList)
def list_files(
    category: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> VaultFileList:
    if category is not None and category not in CATEGORIES:
        raise HTTPException(status_code=422, detail="unknown category")
    granted_ids = [
        g.file_id for g in db.query(VaultGrant).filter(VaultGrant.username == user.username)
    ]
    query = db.query(VaultFile).filter(
        or_(VaultFile.owner_username == user.username, VaultFile.id.in_(granted_ids))
    )
    if category:
        query = query.filter(VaultFile.category == category)
    rows = query.order_by(VaultFile.created_at.desc(), VaultFile.id.desc()).all()
    return VaultFileList(total=len(rows), items=[_out(db, f, user) for f in rows])


@router.get("/files/{file_id}", response_model=VaultFileOut)
def get_file(
    file_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> VaultFileOut:
    f = _accessible(db, file_id, user)
    return _out(db, f, user)


@router.get("/files/{file_id}/download")
def download_file(
    file_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    f = _accessible(db, file_id, user)
    try:
        data = decrypt_bytes(f.ciphertext)
    except (VaultNotConfigured, VaultDecryptError) as exc:
        raise _key_error(exc)
    _record(db, f.id, user.username, "read")
    safe_name = f.filename.replace('"', "")
    return Response(
        content=data,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
    )


@router.post("/files/{file_id}/grants", status_code=status.HTTP_201_CREATED,
             response_model=VaultFileOut)
def grant_access(
    file_id: int,
    body: GrantIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*WRITE_ROLES)),
) -> VaultFileOut:
    f = _accessible(db, file_id, user, owner_only=True)
    target = body.username.strip()
    if target == f.owner_username:
        raise HTTPException(status_code=422, detail="the owner already has full access")
    if db.query(User).filter(User.username == target).first() is None:
        raise HTTPException(status_code=404, detail="user not found")
    if db.query(VaultGrant).filter(VaultGrant.file_id == f.id,
                                   VaultGrant.username == target).first():
        raise HTTPException(status_code=409, detail="already shared with this user")
    db.add(VaultGrant(file_id=f.id, username=target))
    db.commit()
    _record(db, f.id, user.username, f"grant:{target}"[:20])
    return _out(db, f, user)


@router.delete("/files/{file_id}/grants/{username}", response_model=VaultFileOut)
def revoke_access(
    file_id: int,
    username: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*WRITE_ROLES)),
) -> VaultFileOut:
    f = _accessible(db, file_id, user, owner_only=True)
    grant = (
        db.query(VaultGrant)
        .filter(VaultGrant.file_id == f.id, VaultGrant.username == username)
        .first()
    )
    if grant is None:
        raise HTTPException(status_code=404, detail="grant not found")
    db.delete(grant)
    db.commit()
    _record(db, f.id, user.username, "revoke")
    return _out(db, f, user)


@router.delete("/files/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_file(
    file_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*WRITE_ROLES)),
) -> Response:
    f = _accessible(db, file_id, user, owner_only=True)
    db.query(VaultGrant).filter(VaultGrant.file_id == f.id).delete()
    db.delete(f)
    db.commit()
    # The audit history is kept on purpose, so deletions can be traced later.
    _record(db, file_id, user.username, "delete")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/files/{file_id}/audit", response_model=list[AuditOut])
def file_audit(
    file_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[AuditOut]:
    _accessible(db, file_id, user, owner_only=True)
    rows = (
        db.query(VaultAudit)
        .filter(VaultAudit.file_id == file_id)
        .order_by(VaultAudit.created_at.desc(), VaultAudit.id.desc())
        .all()
    )
    return [AuditOut(actor=r.actor, action=r.action, created_at=r.created_at) for r in rows]
