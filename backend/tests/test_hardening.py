from datetime import datetime, timedelta, timezone

from app.db import SessionLocal
from app.models import LoginAttempt, PasswordReset, User
from app.prodcheck import enforce_in_production, problems
from app.security import hash_password

PWD = "correct-horse-battery"
NEW = "brand-new-battery-staple"


def _admin(client):
    client.post("/api/auth/register", json={"username": "ramson", "password": PWD})


def _make_user(name, role):
    with SessionLocal() as db:
        db.add(User(username=name, password_hash=hash_password(PWD), role=role))
        db.commit()


def _expire_lock(key):
    with SessionLocal() as db:
        row = db.query(LoginAttempt).filter(LoginAttempt.key == key).one()
        row.locked_until = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()


def test_login_locks_after_five_wrong_passwords(client):
    _admin(client)
    for _ in range(5):
        r = client.post("/api/auth/login", json={"username": "ramson", "password": "wrong-password-x"})
        assert r.status_code == 401
    # Even the right password is refused while locked.
    locked = client.post("/api/auth/login", json={"username": "ramson", "password": PWD})
    assert locked.status_code == 429


def test_login_unlocks_and_success_clears_counter(client):
    _admin(client)
    for _ in range(3):
        client.post("/api/auth/login", json={"username": "ramson", "password": "wrong-password-x"})
    assert client.post("/api/auth/login", json={"username": "ramson", "password": PWD}).status_code == 200
    # Counter was cleared, so four more wrong tries do not lock.
    for _ in range(4):
        client.post("/api/auth/login", json={"username": "ramson", "password": "wrong-password-x"})
    assert client.post("/api/auth/login", json={"username": "ramson", "password": PWD}).status_code == 200


def test_lock_expires(client):
    _admin(client)
    for _ in range(5):
        client.post("/api/auth/login", json={"username": "ramson", "password": "wrong-password-x"})
    _expire_lock("login:ramson")
    assert client.post("/api/auth/login", json={"username": "ramson", "password": PWD}).status_code == 200


def test_reset_burns_code_after_five_wrong_codes(client):
    _admin(client)
    _make_user("analyst1", "analyst")
    admin = client.post("/api/auth/login", json={"username": "ramson", "password": PWD}).json()["access_token"]
    code = client.post("/api/admin/users/analyst1/reset-code",
                       headers={"Authorization": f"Bearer {admin}"}).json()["code"]

    for _ in range(5):
        r = client.post("/api/auth/password/reset", json={
            "username": "analyst1", "code": "dead-beef", "new_password": NEW})
        assert r.status_code == 400
    # Locked now, so even the right code is refused.
    assert client.post("/api/auth/password/reset", json={
        "username": "analyst1", "code": code, "new_password": NEW}).status_code == 429

    # After the lock, the code itself was burned by the lock and cannot be used.
    _expire_lock("reset:analyst1")
    assert client.post("/api/auth/password/reset", json={
        "username": "analyst1", "code": code, "new_password": NEW}).status_code == 400
    with SessionLocal() as db:
        assert db.query(PasswordReset).filter(PasswordReset.used.is_(False)).count() == 0


def test_new_code_clears_reset_lock(client):
    _admin(client)
    _make_user("analyst1", "analyst")
    admin = client.post("/api/auth/login", json={"username": "ramson", "password": PWD}).json()["access_token"]
    h = {"Authorization": f"Bearer {admin}"}
    for _ in range(5):
        client.post("/api/auth/password/reset", json={
            "username": "analyst1", "code": "dead-beef", "new_password": NEW})
    code = client.post("/api/admin/users/analyst1/reset-code", headers=h).json()["code"]
    assert client.post("/api/auth/password/reset", json={
        "username": "analyst1", "code": code, "new_password": NEW}).status_code == 200


def test_security_headers_and_no_store(client):
    r = client.get("/api/auth/me")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["Cache-Control"] == "no-store"


def test_cors_blocks_unknown_browser_origins(client):
    r = client.get("/api/auth/me", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in {k.lower() for k in r.headers}


def test_prodcheck_flags_bad_settings():
    good = {"JWT_SECRET": "x" * 40 + "A1", "VAULT_KEY": "k",
            "DATABASE_URL": "postgresql+psycopg2://u:p@h/db"}
    assert problems(good) == []
    assert any("placeholder" in p for p in problems({**good, "JWT_SECRET": "change-me-change-me-change-me-12"}))
    assert any("shorter" in p for p in problems({**good, "JWT_SECRET": "short"}))
    assert any("VAULT_KEY" in p for p in problems({**good, "VAULT_KEY": ""}))
    assert any("SQLite" in p for p in problems({**good, "DATABASE_URL": "sqlite:///./a.db"}))
    assert any("*" in p for p in problems({**good, "CORS_ORIGINS": "*"}))


def test_production_refuses_to_start_with_problems():
    import pytest
    bad = {"AEGIS_ENV": "production", "JWT_SECRET": "short"}
    with pytest.raises(RuntimeError):
        enforce_in_production(bad)
    # Outside production nothing is enforced.
    enforce_in_production({"AEGIS_ENV": "dev", "JWT_SECRET": "short"})
