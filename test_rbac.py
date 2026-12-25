from app.db import SessionLocal
from app.models import User
from app.security import hash_password
from app.recovery import generate_codes, hash_code, normalise
from app import totp
from datetime import datetime, timezone

PWD = "correct-horse-battery"
SAMPLE = b"Contact ops@example.org on 2026-03-02"


def _admin(client):
    client.post("/api/auth/register", json={"username": "ramson", "password": PWD})
    return _login(client, "ramson")


def _login(client, name, code=None):
    body = {"username": name, "password": PWD}
    if code:
        body["mfa_code"] = code
    token = client.post("/api/auth/login", json=body).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _make_user(name, role):
    with SessionLocal() as db:
        db.add(User(username=name, password_hash=hash_password(PWD), role=role))
        db.commit()


def _upload_doc(client, headers):
    return client.post("/api/documents", headers=headers,
                       files={"file": ("a.txt", SAMPLE, "text/plain")})


# --- viewer is read-only ---

def test_viewer_cannot_upload_documents(client):
    _admin(client)
    _make_user("viewer1", "viewer")
    viewer = _login(client, "viewer1")
    assert _upload_doc(client, viewer).status_code == 403


def test_viewer_can_still_read(client):
    admin = _admin(client)
    _upload_doc(client, admin)
    _make_user("viewer1", "viewer")
    viewer = _login(client, "viewer1")
    assert client.get("/api/documents", headers=viewer).status_code == 200
    assert client.get("/api/graph", headers=viewer).status_code == 200


def test_viewer_cannot_import_cyber_logs(client):
    _admin(client)
    _make_user("viewer1", "viewer")
    viewer = _login(client, "viewer1")
    body = {"entries": [{"timestamp": "2026-12-01T10:00:00Z", "username": "a",
                         "ip_address": "10.0.0.1", "outcome": "failure"}]}
    assert client.post("/api/cyber/logs", headers=viewer, json=body).status_code == 403


def test_viewer_cannot_store_or_share_vault_files(client):
    _admin(client)
    _make_user("viewer1", "viewer")
    viewer = _login(client, "viewer1")
    r = client.post("/api/vault/files", headers=viewer,
                    files={"file": ("n.txt", SAMPLE, "text/plain")})
    assert r.status_code == 403

    # Analysts still can.
    _make_user("analyst1", "analyst")
    analyst = _login(client, "analyst1")
    r = client.post("/api/vault/files", headers=analyst,
                    files={"file": ("n.txt", SAMPLE, "text/plain")})
    assert r.status_code == 201


def test_viewer_cannot_sync_earth_feed(client):
    _admin(client)
    _make_user("viewer1", "viewer")
    viewer = _login(client, "viewer1")
    assert client.post("/api/earth/sync", headers=viewer).status_code == 403


def test_analyst_can_upload_documents(client):
    _admin(client)
    _make_user("analyst1", "analyst")
    analyst = _login(client, "analyst1")
    assert _upload_doc(client, analyst).status_code == 201


# --- recovery codes ---

def test_recovery_code_helpers():
    codes = generate_codes()
    assert len(codes) == 8
    assert len(set(codes)) == 8
    assert all(len(c) == 9 and c[4] == "-" for c in codes)
    assert hash_code(codes[0]) == hash_code(codes[0].upper().replace("-", ""))
    assert normalise(" A1B2-C3D4 ") == "a1b2c3d4"


def test_recovery_code_works_once(client):
    headers = _admin(client)
    setup = client.post("/api/auth/mfa/setup", headers=headers).json()
    now = datetime.now(timezone.utc).timestamp()
    enable = client.post("/api/auth/mfa/enable", headers=headers,
                         json={"code": totp.totp_at(setup["secret"], now)})
    assert enable.status_code == 200
    codes = enable.json()["recovery_codes"]
    assert len(codes) == 8

    # Logging in with a recovery code instead of a 6-digit code.
    first = client.post("/api/auth/login", json={
        "username": "ramson", "password": PWD, "mfa_code": codes[0]})
    assert first.status_code == 200

    # The same code cannot be used again.
    second = client.post("/api/auth/login", json={
        "username": "ramson", "password": PWD, "mfa_code": codes[0]})
    assert second.status_code == 401
    assert second.json()["detail"] == "invalid mfa code"


def test_regenerate_invalidates_old_recovery_codes(client):
    headers = _admin(client)
    setup = client.post("/api/auth/mfa/setup", headers=headers).json()
    now = datetime.now(timezone.utc).timestamp()
    old = client.post("/api/auth/mfa/enable", headers=headers,
                      json={"code": totp.totp_at(setup["secret"], now)}).json()["recovery_codes"]

    regen = client.post("/api/auth/mfa/recovery/regenerate", headers=headers,
                        json={"code": totp.totp_at(setup["secret"], now)})
    assert regen.status_code == 200
    new = regen.json()["recovery_codes"]
    assert set(new).isdisjoint(old)

    stale = client.post("/api/auth/login", json={
        "username": "ramson", "password": PWD, "mfa_code": old[0]})
    assert stale.status_code == 401
