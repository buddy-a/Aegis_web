"""Authentication, MFA enrolment, and role checks.

Security changes in Phase 11:
- Public registration is closed once the first account exists. Admins create accounts.
- Optional TOTP MFA: enrol, confirm with a code, then every login needs the code.
- require_roles() gives endpoints a role check (admin, analyst, viewer).
"""
import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..audit import log_event
from ..db import get_db
from ..models import MfaRecoveryCode, User
from ..rate_limit import LOCKED_DETAIL, clear, is_locked, record_failure
from ..recovery import generate_codes, hash_code
from ..security import create_access_token, decode_token, hash_password, verify_password
from ..totp import generate_secret, otpauth_uri, verify_code

router = APIRouter(prefix="/api/auth", tags=["auth"])
bearer = HTTPBearer(auto_error=False)

ROLES = ("admin", "analyst", "viewer")


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=12, max_length=128)


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)
    # 6 digits from the authenticator app, or a recovery code such as "a1b2-c3d4".
    mfa_code: str | None = Field(default=None, min_length=6, max_length=16)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    username: str
    role: str
    mfa_enabled: bool = False


class MfaSetupOut(BaseModel):
    secret: str
    otpauth_uri: str


class MfaCodeIn(BaseModel):
    code: str = Field(min_length=6, max_length=6)


@router.post("/register", status_code=201, response_model=UserOut)
def register(body: RegisterIn, db: Session = Depends(get_db)) -> UserOut:
    if db.query(User).filter(User.username == body.username).first():
        raise HTTPException(status_code=409, detail="username already exists")
    if db.query(User).count() > 0:
        raise HTTPException(
            status_code=403,
            detail="registration is closed. An admin must create accounts.",
        )
    # Only the very first account, which becomes admin.
    user = User(username=body.username, password_hash=hash_password(body.password), role="admin")
    db.add(user)
    db.commit()
    log_event(db, user.username, "register", "role=admin (first account)")
    return UserOut(username=user.username, role=user.role, mfa_enabled=False)


def _use_recovery_code(db: Session, username: str, code: str) -> bool:
    """Consume one unused recovery code. Returns True only if it matched an unused code."""
    row = (
        db.query(MfaRecoveryCode)
        .filter(
            MfaRecoveryCode.username == username,
            MfaRecoveryCode.code_hash == hash_code(code),
            MfaRecoveryCode.used.is_(False),
        )
        .first()
    )
    if row is None:
        return False
    row.used = True
    db.commit()
    return True


def _issue_recovery_codes(db: Session, username: str) -> list[str]:
    """Replace all recovery codes for a user with a fresh set. Old codes stop working."""
    db.query(MfaRecoveryCode).filter(MfaRecoveryCode.username == username).delete()
    codes = generate_codes()
    for c in codes:
        db.add(MfaRecoveryCode(username=username, code_hash=hash_code(c), used=False))
    db.commit()
    return codes


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)) -> TokenOut:
    key = f"login:{body.username}"
    if is_locked(db, key):
        log_event(db, body.username, "login_locked")
        raise HTTPException(status_code=429, detail=LOCKED_DETAIL)

    user = db.query(User).filter(User.username == body.username).first()
    if not user or not user.is_active or not verify_password(body.password, user.password_hash):
        record_failure(db, key)
        log_event(db, body.username, "login_failed")
        raise HTTPException(status_code=401, detail="invalid credentials")

    if user.mfa_enabled:
        if not body.mfa_code:
            raise HTTPException(status_code=401, detail="mfa_required")
        if body.mfa_code.isdigit() and len(body.mfa_code) == 6:
            ok = verify_code(user.mfa_secret, body.mfa_code)
        else:
            ok = _use_recovery_code(db, user.username, body.mfa_code)
            if ok:
                log_event(db, user.username, "mfa_recovery_used")
        if not ok:
            record_failure(db, key)
            log_event(db, user.username, "mfa_failed")
            raise HTTPException(status_code=401, detail="invalid mfa code")

    clear(db, key)
    log_event(db, user.username, "login_ok")
    return TokenOut(access_token=create_access_token(user.username, user.role, user.token_version))


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=401,
        detail="invalid or missing token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if creds is None:
        raise unauthorized
    try:
        payload = decode_token(creds.credentials)
    except jwt.PyJWTError:
        raise unauthorized
    user = db.query(User).filter(User.username == payload.get("sub")).first()
    if not user or not user.is_active:
        raise unauthorized
    if payload.get("tv") != user.token_version:
        # Issued before a revoke or a password reset. Must sign in again.
        raise unauthorized
    return user


def require_roles(*allowed: str):
    """Dependency factory: the signed-in user must have one of the given roles."""

    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(status_code=403, detail="insufficient role for this action")
        return user

    return checker


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut(username=user.username, role=user.role, mfa_enabled=user.mfa_enabled)


@router.post("/mfa/setup", response_model=MfaSetupOut)
def mfa_setup(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MfaSetupOut:
    if user.mfa_enabled:
        raise HTTPException(status_code=409, detail="MFA is already enabled")
    secret = generate_secret()
    user.mfa_secret = secret  # stored, but MFA stays off until confirmed with a code
    db.commit()
    return MfaSetupOut(secret=secret, otpauth_uri=otpauth_uri(user.username, secret))


class MfaEnableOut(BaseModel):
    username: str
    role: str
    mfa_enabled: bool
    recovery_codes: list[str]
    note: str = "Save these recovery codes now. They are shown only once. Each works one time."


@router.post("/mfa/enable", response_model=MfaEnableOut)
def mfa_enable(
    body: MfaCodeIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MfaEnableOut:
    if user.mfa_enabled:
        raise HTTPException(status_code=409, detail="MFA is already enabled")
    if not user.mfa_secret:
        raise HTTPException(status_code=409, detail="run /api/auth/mfa/setup first")
    if not verify_code(user.mfa_secret, body.code):
        raise HTTPException(status_code=422, detail="invalid code, check the time on your phone")
    user.mfa_enabled = True
    db.commit()
    codes = _issue_recovery_codes(db, user.username)
    log_event(db, user.username, "mfa_enabled")
    return MfaEnableOut(username=user.username, role=user.role, mfa_enabled=True,
                        recovery_codes=codes)


class RecoveryRegenIn(BaseModel):
    code: str = Field(min_length=6, max_length=6)


@router.post("/mfa/recovery/regenerate", response_model=MfaEnableOut)
def regenerate_recovery(
    body: RecoveryRegenIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MfaEnableOut:
    """Needs a current authenticator code, so a stolen token alone cannot mint new codes."""
    if not user.mfa_enabled:
        raise HTTPException(status_code=409, detail="MFA is not enabled")
    if not verify_code(user.mfa_secret, body.code):
        raise HTTPException(status_code=422, detail="invalid code")
    codes = _issue_recovery_codes(db, user.username)
    log_event(db, user.username, "mfa_recovery_regenerated")
    return MfaEnableOut(username=user.username, role=user.role, mfa_enabled=True,
                        recovery_codes=codes)


class PasswordResetIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    code: str = Field(min_length=6, max_length=16)
    new_password: str = Field(min_length=12, max_length=128)


@router.post("/sessions/revoke", response_model=TokenOut)
def revoke_my_sessions(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TokenOut:
    """Sign out every device. Returns a fresh token for this one so the caller stays signed in."""
    user.token_version = (user.token_version or 0) + 1
    db.commit()
    log_event(db, user.username, "sessions_revoked", "self")
    return TokenOut(access_token=create_access_token(user.username, user.role, user.token_version))


@router.post("/password/reset")
def reset_password(body: PasswordResetIn, db: Session = Depends(get_db)) -> dict:
    """Use a code an admin issued. The code works once, within its time limit.

    Five wrong codes lock resets for this user and burn the active code. An admin must issue a new one.
    """
    from datetime import datetime, timezone

    from ..models import PasswordReset

    key = f"reset:{body.username}"
    if is_locked(db, key):
        log_event(db, body.username, "password_reset_locked")
        raise HTTPException(status_code=429, detail=LOCKED_DETAIL)

    now = datetime.now(timezone.utc)
    rows = (
        db.query(PasswordReset)
        .filter(
            PasswordReset.username == body.username,
            PasswordReset.code_hash == hash_code(body.code),
            PasswordReset.used.is_(False),
        )
        .all()
    )
    valid = [
        r for r in rows
        if (r.expires_at if r.expires_at.tzinfo else r.expires_at.replace(tzinfo=timezone.utc)) > now
    ]
    user = db.query(User).filter(User.username == body.username).first()
    if not valid or user is None:
        if record_failure(db, key):
            db.query(PasswordReset).filter(
                PasswordReset.username == body.username, PasswordReset.used.is_(False)
            ).update({"used": True})
            db.commit()
        log_event(db, body.username, "password_reset_failed")
        raise HTTPException(status_code=400, detail="invalid or expired reset code")

    user.password_hash = hash_password(body.new_password)
    user.token_version = (user.token_version or 0) + 1  # signs out every existing session
    for r in valid:
        r.used = True
    db.commit()
    clear(db, key)
    log_event(db, user.username, "password_reset_done")
    return {"message": "password changed. Sign in with the new password."}
