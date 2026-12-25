from datetime import datetime, timedelta, timezone

from app.db import SessionLocal
from app.models import PasswordReset, User
from app.security import hash_password

PWD = "correct-horse-battery"
NEW = "brand-new-battery-staple"


def _register_admin(client):
    client.post("/api/auth/register", json={"username": "ramson", "password": PWD})
    return _token(client, "ramson", PWD)


def _token(client, name, password):
    r = client.post("/api/auth/login", json={"username": name, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _make_user(name, role, password=PWD):
    with SessionLocal() as db:
        db.add(User(username=name, password_hash=hash_password(password), role=role))
        db.commit()


def test_revoke_my_sessions_kills_old_token_and_returns_new_one(client):
    old = _register_admin(client)
    r = client.post("/api/auth/sessions/revoke", headers=_auth(old))
    assert r.status_code == 200
    new = r.json()["access_token"]

    assert client.get("/api/auth/me", headers=_auth(old)).status_code == 401
    assert client.get("/api/auth/me", headers=_auth(new)).status_code == 200


def test_admin_can_revoke_another_users_sessions(client):
    admin = _register_admin(client)
    _make_user("analyst1", "analyst")
    user_token = _token(client, "analyst1", PWD)
    assert client.get("/api/auth/me", headers=_auth(user_token)).status_code == 200

    r = client.post("/api/admin/users/analyst1/revoke-sessions", headers=_auth(admin))
    assert r.status_code == 200
    assert client.get("/api/auth/me", headers=_auth(user_token)).status_code == 401


def test_viewer_cannot_revoke_others(client):
    _register_admin(client)
    _make_user("viewer1", "viewer")
    viewer = _token(client, "viewer1", PWD)
    r = client.post("/api/admin/users/ramson/revoke-sessions", headers=_auth(viewer))
    assert r.status_code == 403


def test_reset_code_flow(client):
    admin = _register_admin(client)
    _make_user("analyst1", "analyst")
    old_user_token = _token(client, "analyst1", PWD)

    issued = client.post("/api/admin/users/analyst1/reset-code", headers=_auth(admin))
    assert issued.status_code == 200
    code = issued.json()["code"]

    done = client.post("/api/auth/password/reset", json={
        "username": "analyst1", "code": code, "new_password": NEW})
    assert done.status_code == 200

    # Old password no longer works, new one does.
    assert client.post("/api/auth/login", json={
        "username": "analyst1", "password": PWD}).status_code == 401
    _token(client, "analyst1", NEW)

    # Existing sessions were signed out by the reset.
    assert client.get("/api/auth/me", headers=_auth(old_user_token)).status_code == 401

    # The code works only once.
    again = client.post("/api/auth/password/reset", json={
        "username": "analyst1", "code": code, "new_password": "another-long-password-1"})
    assert again.status_code == 400


def test_reset_code_expires(client):
    admin = _register_admin(client)
    _make_user("analyst1", "analyst")
    code = client.post("/api/admin/users/analyst1/reset-code",
                       headers=_auth(admin)).json()["code"]

    with SessionLocal() as db:
        row = db.query(PasswordReset).filter(PasswordReset.username == "analyst1").one()
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()

    r = client.post("/api/auth/password/reset", json={
        "username": "analyst1", "code": code, "new_password": NEW})
    assert r.status_code == 400


def test_new_reset_code_replaces_old_one(client):
    admin = _register_admin(client)
    _make_user("analyst1", "analyst")
    first = client.post("/api/admin/users/analyst1/reset-code", headers=_auth(admin)).json()["code"]
    second = client.post("/api/admin/users/analyst1/reset-code", headers=_auth(admin)).json()["code"]

    assert client.post("/api/auth/password/reset", json={
        "username": "analyst1", "code": first, "new_password": NEW}).status_code == 400
    assert client.post("/api/auth/password/reset", json={
        "username": "analyst1", "code": second, "new_password": NEW}).status_code == 200


def test_wrong_code_is_refused(client):
    _register_admin(client)
    _make_user("analyst1", "analyst")
    r = client.post("/api/auth/password/reset", json={
        "username": "analyst1", "code": "dead-beef", "new_password": NEW})
    assert r.status_code == 400
