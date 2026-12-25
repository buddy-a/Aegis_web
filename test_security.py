import base64
from datetime import datetime, timezone

from app import totp
from app.db import SessionLocal
from app.models import AuditLog, User

PWD = "correct-horse-battery"


def _register(client, name, role_hint=None):
    return client.post("/api/auth/register", json={"username": name, "password": PWD})


def _login(client, name, code=None):
    body = {"username": name, "password": PWD}
    if code is not None:
        body["mfa_code"] = code
    return client.post("/api/auth/login", json=body)


def _headers(client, name):
    token = _login(client, name).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _admin_headers(client):
    _register(client, "ramson")  # first account, becomes admin
    return _headers(client, "ramson")


# --- TOTP maths ---

def test_totp_matches_rfc6238_vector():
    # RFC 6238 test secret "12345678901234567890", 8 digits, at t=59 seconds.
    secret = base64.b32encode(b"12345678901234567890").decode().rstrip("=")
    assert totp.totp_at(secret, 59, digits=8) == "94287082"


def test_totp_accepts_adjacent_step_and_rejects_far_step():
    secret = totp.generate_secret()
    now = 1_800_000_000.0
    current = totp.totp_at(secret, now)
    assert totp.verify_code(secret, current, now=now)
    assert totp.verify_code(secret, totp.totp_at(secret, now + 30), now=now)  # next step
    assert not totp.verify_code(secret, totp.totp_at(secret, now + 300), now=now)


def test_totp_rejects_malformed_codes():
    secret = totp.generate_secret()
    assert not totp.verify_code(secret, "12345")
    assert not totp.verify_code(secret, "abcdef")
    assert not totp.verify_code(None, "123456")


# --- registration and login ---

def test_registration_closes_after_first_account(client):
    assert _register(client, "ramson").json()["role"] == "admin"
    r = _register(client, "buddy2")
    assert r.status_code == 403
    assert "admin must create" in r.json()["detail"]


def test_first_account_registration_still_checks_duplicates(client):
    _register(client, "ramson")
    assert _register(client, "ramson").status_code == 409


# --- MFA ---

def test_mfa_full_flow(client):
    headers = _admin_headers(client)
    setup = client.post("/api/auth/mfa/setup", headers=headers).json()
    assert setup["otpauth_uri"].startswith("otpauth://totp/")

    code = totp.totp_at(setup["secret"], datetime.now(timezone.utc).timestamp())
    assert client.post("/api/auth/mfa/enable", headers=headers,
                       json={"code": code}).json()["mfa_enabled"] is True

    # Login without a code is refused with a clear marker the app can react to.
    r = _login(client, "ramson")
    assert r.status_code == 401
    assert r.json()["detail"] == "mfa_required"

    wrong = _login(client, "ramson", code="000000")
    assert wrong.status_code == 401
    assert wrong.json()["detail"] == "invalid mfa code"

    good = totp.totp_at(setup["secret"], datetime.now(timezone.utc).timestamp())
    assert _login(client, "ramson", code=good).status_code == 200


def test_mfa_enable_needs_setup_and_valid_code(client):
    headers = _admin_headers(client)
    assert client.post("/api/auth/mfa/enable", headers=headers,
                       json={"code": "123456"}).status_code == 409
    client.post("/api/auth/mfa/setup", headers=headers)
    assert client.post("/api/auth/mfa/enable", headers=headers,
                       json={"code": "000000"}).status_code == 422


def test_me_reports_mfa_state(client):
    headers = _admin_headers(client)
    assert client.get("/api/auth/me", headers=headers).json()["mfa_enabled"] is False


# --- RBAC and admin user management ---

def test_admin_creates_user_and_analyst_is_forbidden_from_admin(client):
    admin = _admin_headers(client)
    r = client.post("/api/admin/users", headers=admin,
                    json={"username": "buddy2", "password": PWD, "role": "analyst"})
    assert r.status_code == 201
    assert r.json()["role"] == "analyst"

    analyst = _headers(client, "buddy2")
    assert client.get("/api/admin/users", headers=analyst).status_code == 403
    assert client.post("/api/admin/users", headers=analyst,
                       json={"username": "x1", "password": PWD}).status_code == 403


def test_admin_endpoints_need_a_token(client):
    assert client.get("/api/admin/users").status_code == 401


def test_admin_lists_users(client):
    admin = _admin_headers(client)
    rows = client.get("/api/admin/users", headers=admin).json()
    assert [r["username"] for r in rows] == ["ramson"]


def test_cannot_demote_or_deactivate_last_admin(client):
    admin = _admin_headers(client)
    r = client.patch("/api/admin/users/ramson", headers=admin, json={"role": "viewer"})
    assert r.status_code == 409
    r = client.patch("/api/admin/users/ramson", headers=admin, json={"is_active": False})
    assert r.status_code == 409


def test_can_demote_admin_when_another_admin_exists(client):
    admin = _admin_headers(client)
    client.post("/api/admin/users", headers=admin,
                json={"username": "buddy2", "password": PWD, "role": "admin"})
    r = client.patch("/api/admin/users/ramson", headers=admin, json={"role": "viewer"})
    assert r.status_code == 200
    assert r.json()["role"] == "viewer"


def test_deactivated_user_cannot_log_in(client):
    admin = _admin_headers(client)
    client.post("/api/admin/users", headers=admin,
                json={"username": "buddy2", "password": PWD, "role": "analyst"})
    client.patch("/api/admin/users/buddy2", headers=admin, json={"is_active": False})
    assert _login(client, "buddy2").status_code == 401


def test_admin_user_create_validates_password_and_role(client):
    admin = _admin_headers(client)
    short = client.post("/api/admin/users", headers=admin,
                        json={"username": "buddy2", "password": "short"})
    assert short.status_code == 422
    bad_role = client.post("/api/admin/users", headers=admin,
                           json={"username": "buddy3", "password": PWD, "role": "root"})
    assert bad_role.status_code == 422


def test_admin_actions_are_audited(client):
    admin = _admin_headers(client)
    client.post("/api/admin/users", headers=admin,
                json={"username": "buddy2", "password": PWD, "role": "analyst"})
    with SessionLocal() as db:
        actions = [a.action for a in db.query(AuditLog).all()]
        users = db.query(User).count()
    assert "admin_user_create" in actions
    assert users == 2
