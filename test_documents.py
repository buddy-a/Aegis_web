from app.analysis import extract_entities, extract_timeline

PWD = "correct-horse-battery"

SAMPLE = (
    "2026-03-02 Contact: analyst@example.org forwarded the report.\n"
    "Source: https://example.org/report\n"
    "Server seen at 10.0.0.5 on 2026-01-15.\n"
    "Invalid date 2026-02-30 should be ignored.\n"
).encode("utf-8")


def _auth(client) -> dict:
    client.post("/api/auth/register", json={"username": "ramson", "password": PWD})
    r = client.post("/api/auth/login", json={"username": "ramson", "password": PWD})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _upload(client, headers, name: str, data: bytes):
    return client.post(
        "/api/documents",
        headers=headers,
        files={"file": (name, data, "text/plain")},
    )


# --- extraction logic (pure functions) ---

def test_extracts_emails_urls_and_ips():
    ents = extract_entities(SAMPLE.decode())
    assert ents["emails"] == ["analyst@example.org"]
    assert ents["urls"] == ["https://example.org/report"]
    assert ents["ip_addresses"] == ["10.0.0.5"]


def test_timeline_sorted_and_skips_invalid_dates():
    timeline = extract_timeline(SAMPLE.decode())
    assert [t["date"] for t in timeline] == ["2026-01-15", "2026-03-02"]
    assert "analyst@example.org" in timeline[1]["snippet"]


def test_ipv4_rejects_out_of_range_octets():
    assert extract_entities("host 999.1.1.1 and 10.0.0.1")["ip_addresses"] == ["10.0.0.1"]


# --- API ---

def test_documents_require_auth(client):
    assert client.get("/api/documents").status_code == 401
    assert client.post("/api/documents").status_code == 401


def test_upload_returns_detail_with_entities_and_timeline(client):
    headers = _auth(client)
    r = _upload(client, headers, "notes.txt", SAMPLE)
    assert r.status_code == 201
    body = r.json()
    assert body["title"] == "notes"
    assert body["filename"] == "notes.txt"
    assert body["entities"]["emails"] == ["analyst@example.org"]
    assert [t["date"] for t in body["timeline"]] == ["2026-01-15", "2026-03-02"]
    assert "pattern matching" in body["disclaimer"]


def test_list_and_get_document(client):
    headers = _auth(client)
    doc_id = _upload(client, headers, "notes.txt", SAMPLE).json()["id"]

    listing = client.get("/api/documents", headers=headers).json()
    assert listing["total"] == 1
    assert listing["items"][0]["id"] == doc_id
    assert "content" not in listing["items"][0]

    detail = client.get(f"/api/documents/{doc_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["content"] == SAMPLE.decode()


def test_get_missing_document_is_404(client):
    headers = _auth(client)
    assert client.get("/api/documents/9999", headers=headers).status_code == 404


def test_empty_list_state(client):
    headers = _auth(client)
    assert client.get("/api/documents", headers=headers).json() == {"total": 0, "items": []}


def test_rejects_non_text_extension(client):
    headers = _auth(client)
    assert _upload(client, headers, "payload.exe", SAMPLE).status_code == 415


def test_rejects_binary_content(client):
    headers = _auth(client)
    assert _upload(client, headers, "data.txt", b"abc\x00def").status_code == 415


def test_rejects_non_utf8(client):
    headers = _auth(client)
    assert _upload(client, headers, "data.txt", b"\xff\xfe\xfd").status_code == 415


def test_rejects_empty_file(client):
    headers = _auth(client)
    assert _upload(client, headers, "data.txt", b"   \n").status_code == 422


def test_rejects_file_over_1mb(client):
    headers = _auth(client)
    big = b"a" * (1_000_001)
    assert _upload(client, headers, "big.txt", big).status_code == 413


def test_strips_path_from_filename(client):
    headers = _auth(client)
    r = _upload(client, headers, "../../etc/notes.txt", SAMPLE)
    assert r.status_code == 201
    assert r.json()["filename"] == "notes.txt"
