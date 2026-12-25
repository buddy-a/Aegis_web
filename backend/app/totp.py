"""TOTP (RFC 6238) for MFA, written with the standard library only. No extra package needed.

Works with Google Authenticator, Microsoft Authenticator, Aegis, and similar apps.
"""
import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

STEP_SECONDS = 30
DIGITS = 6
WINDOW_STEPS = 1  # accept the previous and next 30-second step to allow for clock drift


def generate_secret() -> str:
    """A new random 160-bit secret, base32 encoded, as authenticator apps expect."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _key(secret: str) -> bytes:
    padded = secret.upper() + "=" * (-len(secret) % 8)
    return base64.b32decode(padded)


def totp_at(secret: str, unix_time: float, digits: int = DIGITS) -> str:
    counter = int(unix_time // STEP_SECONDS)
    digest = hmac.new(_key(secret), struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(value % (10 ** digits)).zfill(digits)


def verify_code(secret: str | None, code: str, now: float | None = None) -> bool:
    if not secret or len(code) != DIGITS or not code.isdigit():
        return False
    t = time.time() if now is None else now
    candidates = (
        totp_at(secret, t + step * STEP_SECONDS)
        for step in range(-WINDOW_STEPS, WINDOW_STEPS + 1)
    )
    return any(hmac.compare_digest(c, code) for c in candidates)


def otpauth_uri(username: str, secret: str) -> str:
    label = quote(f"PROJECT AEGIS:{username}")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote('PROJECT AEGIS')}"
