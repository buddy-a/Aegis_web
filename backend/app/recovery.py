"""MFA recovery codes. Shown once, stored only as SHA-256 hashes, each usable one time."""
import hashlib
import secrets

CODE_COUNT = 8


def generate_codes(count: int = CODE_COUNT) -> list[str]:
    """Codes look like 'a1b2-c3d4'. Shown to the user once, never stored in plain text."""
    return [f"{secrets.token_hex(2)}-{secrets.token_hex(2)}" for _ in range(count)]


def normalise(code: str) -> str:
    return code.strip().lower().replace("-", "").replace(" ", "")


def hash_code(code: str) -> str:
    return hashlib.sha256(normalise(code).encode("utf-8")).hexdigest()
