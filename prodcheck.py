"""Checks the settings a production deployment must have.

Run:  python -m app.prodcheck
Set AEGIS_ENV=production on the server and the app refuses to start while problems remain.
"""
import os
import sys
from collections.abc import Mapping

PLACEHOLDER_SECRETS = {"change-me", "changeme", "secret", "test-only-secret-not-for-production-0123456789"}


def problems(env: Mapping[str, str]) -> list[str]:
    issues: list[str] = []
    secret = env.get("JWT_SECRET", "")
    if len(secret) < 32:
        issues.append("JWT_SECRET is missing or shorter than 32 characters")
    elif secret.lower() in PLACEHOLDER_SECRETS or secret.lower().startswith("change"):
        issues.append("JWT_SECRET looks like a placeholder. Generate a new one")
    if not env.get("VAULT_KEY"):
        issues.append("VAULT_KEY is not set, so Vault uploads will fail")
    database = env.get("DATABASE_URL", "sqlite:///./aegis.db")
    if database.startswith("sqlite"):
        issues.append("DATABASE_URL points to SQLite. Use PostgreSQL in production")
    if env.get("CORS_ORIGINS", "").strip() == "*":
        issues.append("CORS_ORIGINS is * which lets any website call the API")
    return issues


def is_production(env: Mapping[str, str]) -> bool:
    return env.get("AEGIS_ENV", "").lower() == "production"


def enforce_in_production(env: Mapping[str, str]) -> None:
    """Stop startup in production while any problem remains. Does nothing elsewhere."""
    if not is_production(env):
        return
    issues = problems(env)
    if issues:
        raise RuntimeError("Refusing to start in production: " + "; ".join(issues))


def main() -> int:
    issues = problems(os.environ)
    if not issues:
        print("OK: no production problems found.")
        return 0
    for item in issues:
        print(f"- {item}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
