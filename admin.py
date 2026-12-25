"""Admin-only user management. Only admins can create accounts, change roles, or deactivate users."""
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..audit import log_event
from ..db import get_db
from ..models import PasswordReset, User
from ..rate_limit import clear
from ..recovery import generate_codes, hash_code
from ..security import hash_password
from .auth import require_roles

router = APIRouter(prefix="/api/admin", tags=["admin"])


class UserRow(BaseModel):
    username: str
    role: str
    is_active: bool
    mfa_enabled: bool


class CreateUserIn(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=12, max_length=128)
    role: Literal["admin", "analyst", "viewer"] = "analyst"


class UpdateUserIn(BaseModel):
    role: Literal["admin", "analyst", "viewer"] | None = None
    is_active: bool | None = None


def _row(u: User) -> UserRow:
    return UserRow(username=u.username, role=u.role, is_active=u.is_active,
                   mfa_enabled=u.mfa_enabled)


def _active_admins(db: Session) -> int:
    return db.query(User).filter(User.role == "admin", User.is_active.is_(True)).count()


@router.get("/users", response_model=list[UserRow])
def list_users(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
) -> list[UserRow]:
    return [_row(u) for u in db.query(User).order_by(User.username).all()]


@router.post("/users", status_code=status.HTTP_201_CREATED, response_model=UserRow)
def create_user(
    body: CreateUserIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
) -> UserRow:
    if db.query(User).filter(User.username == body.username).first():
        raise HTTPException(status_code=409, detail="username already exists")
    user = User(username=body.username, password_hash=hash_password(body.password),
                role=body.role, is_active=True)
    db.add(user)
    db.commit()
    log_event(db, admin.username, "admin_user_create", f"user={body.username} role={body.role}")
    return _row(user)


@router.patch("/users/{username}", response_model=UserRow)
def update_user(
    username: str,
    body: UpdateUserIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
) -> UserRow:
    target = db.query(User).filter(User.username == username).first()
    if target is None:
        raise HTTPException(status_code=404, detail="user not found")

    losing_admin = target.role == "admin" and target.is_active and (
        (body.role is not None and body.role != "admin")
        or body.is_active is False
    )
    if losing_admin and _active_admins(db) <= 1:
        raise HTTPException(status_code=409, detail="cannot remove the last active admin")

    changes = []
    if body.role is not None and body.role != target.role:
        changes.append(f"role {target.role}->{body.role}")
        target.role = body.role
    if body.is_active is not None and body.is_active != target.is_active:
        changes.append(f"active {target.is_active}->{body.is_active}")
        target.is_active = body.is_active
    db.commit()
    if changes:
        log_event(db, admin.username, "admin_user_update", f"user={username} " + ", ".join(changes))
    return _row(target)


RESET_CODE_MINUTES = 15


class ResetCodeOut(BaseModel):
    username: str
    code: str
    expires_in_minutes: int
    note: str = "Give this code to the user privately. It works once and expires soon."


@router.post("/users/{username}/reset-code", response_model=ResetCodeOut)
def issue_reset_code(
    username: str,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
) -> ResetCodeOut:
    """Issue a one-time password reset code. Older unused codes for this user stop working."""
    target = db.query(User).filter(User.username == username).first()
    if target is None:
        raise HTTPException(status_code=404, detail="user not found")
    db.query(PasswordReset).filter(
        PasswordReset.username == username, PasswordReset.used.is_(False)
    ).update({"used": True})
    clear(db, f"reset:{username}")  # a fresh code starts with a clean slate
    code = generate_codes(1)[0]
    db.add(PasswordReset(
        username=username,
        code_hash=hash_code(code),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=RESET_CODE_MINUTES),
        used=False,
    ))
    db.commit()
    log_event(db, admin.username, "admin_reset_code_issued", f"user={username}")
    return ResetCodeOut(username=username, code=code, expires_in_minutes=RESET_CODE_MINUTES)


@router.post("/users/{username}/revoke-sessions", response_model=UserRow)
def revoke_user_sessions(
    username: str,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
) -> UserRow:
    """Sign the user out on every device. They must sign in again."""
    target = db.query(User).filter(User.username == username).first()
    if target is None:
        raise HTTPException(status_code=404, detail="user not found")
    target.token_version = (target.token_version or 0) + 1
    db.commit()
    log_event(db, admin.username, "admin_sessions_revoked", f"user={username}")
    return _row(target)
