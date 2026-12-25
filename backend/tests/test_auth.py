PWD = "correct-horse-battery"


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_first_user_becomes_admin(client):
    r = client.post("/api/auth/register", json={"username": "ramson", "password": PWD})
    assert r.status_code == 201
    assert r.json()["role"] == "admin"


def test_second_public_registration_is_closed(client):
    client.post("/api/auth/register", json={"username": "ramson", "password": PWD})
    r = client.post("/api/auth/register", json={"username": "buddy2", "password": PWD})
    assert r.status_code == 403


def test_duplicate_username_rejected(client):
    client.post("/api/auth/register", json={"username": "ramson", "password": PWD})
    r = client.post("/api/auth/register", json={"username": "ramson", "password": PWD})
    assert r.status_code == 409


def test_short_password_rejected(client):
    r = client.post("/api/auth/register", json={"username": "ramson", "password": "short"})
    assert r.status_code == 422


def test_login_and_me(client):
    client.post("/api/auth/register", json={"username": "ramson", "password": PWD})
    r = client.post("/api/auth/login", json={"username": "ramson", "password": PWD})
    assert r.status_code == 200
    token = r.json()["access_token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json() == {"username": "ramson", "role": "admin", "mfa_enabled": False}


def test_wrong_password_rejected(client):
    client.post("/api/auth/register", json={"username": "ramson", "password": PWD})
    r = client.post("/api/auth/login", json={"username": "ramson", "password": "wrong-password-here"})
    assert r.status_code == 401


def test_me_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401


def test_me_rejects_garbage_token(client):
    r = client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert r.status_code == 401
