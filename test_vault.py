from app.db import SessionLocal
from app.models import VaultFile

PWD = "correct-horse-battery"
SECRET = b"confidential: meeting notes, do not share\n"


def _login(client, name: str) -> dict:
    # Registration is closed after the first account, so extra test users are created directly.
    from app.models import User
    from app.security import hash_password

    with SessionLocal() as db:
        if not db.query(User).filter(User.username == name).first():
            db.add(User(username=name, password_hash=hash_password(PWD), role="analyst"))
            db.commit()
    r = client.post("/api/auth/login", json={"username": name, "password": PWD})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _upload(client, headers, name=b"notes.txt", data=SECRET, category="reports"):
    return client.post(
        "/api/vault/files",
        headers=headers,
        files={"file": ("notes.txt", data, "text/plain")},
        data={"category": category},
    )


def test_vault_requires_auth(client):
    assert client.get("/api/vault/files").status_code == 401
    assert client.post("/api/vault/files").status_code == 401


def test_upload_stores_ciphertext_not_plaintext(client):
    headers = _login(client, "ramson")
    r = _upload(client, headers)
    assert r.status_code == 201
    body = r.json()
    assert body["filename"] == "notes.txt"
    assert body["is_owner"] is True
    assert "ciphertext" not in body

    with SessionLocal() as db:
        stored = db.get(VaultFile, body["id"]).ciphertext
    assert SECRET not in stored
    assert b"meeting notes" not in stored


def test_owner_can_download_original_bytes(client):
    headers = _login(client, "ramson")
    file_id = _upload(client, headers).json()["id"]
    r = client.get(f"/api/vault/files/{file_id}/download", headers=headers)
    assert r.status_code == 200
    assert r.content == SECRET
    assert 'attachment; filename="notes.txt"' in r.headers["content-disposition"]


def test_other_user_cannot_see_or_download(client):
    owner = _login(client, "ramson")
    file_id = _upload(client, owner).json()["id"]
    stranger = _login(client, "buddy2")

    assert client.get(f"/api/vault/files/{file_id}", headers=stranger).status_code == 404
    assert client.get(f"/api/vault/files/{file_id}/download", headers=stranger).status_code == 404
    assert client.get("/api/vault/files", headers=stranger).json()["total"] == 0


def test_grant_gives_read_access_and_revoke_removes_it(client):
    owner = _login(client, "ramson")
    file_id = _upload(client, owner).json()["id"]
    reader = _login(client, "buddy2")

    r = client.post(f"/api/vault/files/{file_id}/grants", headers=owner,
                    json={"username": "buddy2"})
    assert r.status_code == 201
    assert r.json()["shared_with"] == ["buddy2"]

    assert client.get(f"/api/vault/files/{file_id}/download", headers=reader).content == SECRET
    listed = client.get("/api/vault/files", headers=reader).json()
    assert listed["total"] == 1
    assert listed["items"][0]["is_owner"] is False
    assert listed["items"][0]["shared_with"] == []

    r = client.delete(f"/api/vault/files/{file_id}/grants/buddy2", headers=owner)
    assert r.status_code == 200
    assert client.get(f"/api/vault/files/{file_id}", headers=reader).status_code == 404


def test_grant_to_unknown_user_is_404(client):
    owner = _login(client, "ramson")
    file_id = _upload(client, owner).json()["id"]
    r = client.post(f"/api/vault/files/{file_id}/grants", headers=owner,
                    json={"username": "nobody1"})
    assert r.status_code == 404


def test_duplicate_grant_is_409(client):
    owner = _login(client, "ramson")
    file_id = _upload(client, owner).json()["id"]
    _login(client, "buddy2")
    client.post(f"/api/vault/files/{file_id}/grants", headers=owner, json={"username": "buddy2"})
    r = client.post(f"/api/vault/files/{file_id}/grants", headers=owner,
                    json={"username": "buddy2"})
    assert r.status_code == 409


def test_grantee_cannot_grant_or_delete(client):
    owner = _login(client, "ramson")
    file_id = _upload(client, owner).json()["id"]
    reader = _login(client, "buddy2")
    client.post(f"/api/vault/files/{file_id}/grants", headers=owner, json={"username": "buddy2"})

    assert client.post(f"/api/vault/files/{file_id}/grants", headers=reader,
                       json={"username": "buddy2"}).status_code == 404
    assert client.delete(f"/api/vault/files/{file_id}", headers=reader).status_code == 404


def test_owner_delete_removes_file(client):
    owner = _login(client, "ramson")
    file_id = _upload(client, owner).json()["id"]
    assert client.delete(f"/api/vault/files/{file_id}", headers=owner).status_code == 204
    assert client.get(f"/api/vault/files/{file_id}", headers=owner).status_code == 404


def test_audit_history_records_actions_and_denials(client):
    owner = _login(client, "ramson")
    file_id = _upload(client, owner).json()["id"]
    client.get(f"/api/vault/files/{file_id}/download", headers=owner)
    stranger = _login(client, "buddy2")
    client.get(f"/api/vault/files/{file_id}", headers=stranger)  # denied

    trail = client.get(f"/api/vault/files/{file_id}/audit", headers=owner).json()
    actions = [t["action"] for t in trail]
    assert {"upload", "read", "denied"} <= set(actions)
    assert all(t["actor"] in {"ramson", "buddy2"} for t in trail)

    # Non-owners cannot read the audit trail.
    assert client.get(f"/api/vault/files/{file_id}/audit", headers=stranger).status_code == 404


def test_category_validation_and_filter(client):
    owner = _login(client, "ramson")
    assert _upload(client, owner, category="bogus").status_code == 422
    _upload(client, owner, category="evidence")
    _upload(client, owner, category="contacts")
    body = client.get("/api/vault/files?category=evidence", headers=owner).json()
    assert body["total"] == 1
    assert body["items"][0]["category"] == "evidence"
    assert client.get("/api/vault/files?category=bogus", headers=owner).status_code == 422


def test_empty_file_rejected(client):
    owner = _login(client, "ramson")
    assert _upload(client, owner, data=b"").status_code == 422


def test_file_over_5mb_rejected(client):
    owner = _login(client, "ramson")
    assert _upload(client, owner, data=b"a" * 5_000_001).status_code == 413


def test_missing_key_gives_503_and_never_stores_plaintext(client, monkeypatch):
    owner = _login(client, "ramson")
    monkeypatch.delenv("VAULT_KEY", raising=False)
    assert _upload(client, owner).status_code == 503
    with SessionLocal() as db:
        assert db.query(VaultFile).count() == 0
