from app.db import SessionLocal
from app.graph import build_graph
from app.seed import seed_demo_events

PWD = "correct-horse-battery"


def _doc(doc_id, content, title="doc"):
    return {"id": doc_id, "title": title, "content": content}


def _event(event_id, source="Reuters", lat=None, lon=None, is_demo=True):
    return {
        "id": event_id, "title": f"event {event_id}", "source_name": source,
        "category": "global", "latitude": lat, "longitude": lon, "is_demo": is_demo,
    }


def _edges(graph, relation):
    return [e for e in graph["edges"] if e["relation"] == relation]


def test_document_mentions_entity_with_evidence():
    g = build_graph([_doc(1, "Contact analyst@example.org today")], [])
    edge = _edges(g, "mentions")[0]
    assert edge["source"] == "document:1"
    assert edge["target"] == "entity:email:analyst@example.org"
    assert edge["evidence"] == [
        {"kind": "document", "ref": "document:1", "excerpt": "analyst@example.org"}
    ]


def test_two_documents_sharing_an_entity_are_linked_with_both_sources():
    g = build_graph([
        _doc(1, "Sent from 10.0.0.5"),
        _doc(2, "Seen at 10.0.0.5 again"),
    ], [])
    edge = _edges(g, "shares_entity")[0]
    refs = {ev["ref"] for ev in edge["evidence"]}
    assert refs == {"document:1", "document:2"}


def test_unrelated_documents_are_not_linked():
    g = build_graph([_doc(1, "a@x.org"), _doc(2, "b@y.org")], [])
    assert _edges(g, "shares_entity") == []


def test_event_reported_by_organisation_with_evidence():
    g = build_graph([], [_event(5, source="BBC")])
    edge = _edges(g, "reported_by")[0]
    assert edge["source"] == "event:5"
    assert edge["target"] == "organisation:BBC"
    assert edge["evidence"][0]["ref"] == "event:5"


def test_event_located_only_when_coordinates_exist():
    g = build_graph([], [_event(1, lat=-6.8, lon=39.3), _event(2)])
    located = _edges(g, "located_at")
    assert len(located) == 1
    assert located[0]["target"] == "location:-6.8,39.3"


def test_every_edge_has_evidence():
    g = build_graph(
        [_doc(1, "a@x.org 10.0.0.1"), _doc(2, "a@x.org https://e.org/x")],
        [_event(1, lat=1.0, lon=2.0), _event(2, source="BBC")],
    )
    assert g["edges"]
    assert all(e["evidence"] for e in g["edges"])


def test_node_types_present():
    g = build_graph([_doc(1, "a@x.org")], [_event(1, lat=1, lon=1)])
    types = {n["type"] for n in g["nodes"]}
    assert types == {"document", "entity", "event", "organisation", "location"}


def test_api_requires_auth(client):
    assert client.get("/api/graph").status_code == 401


def test_api_empty_graph(client):
    client.post("/api/auth/register", json={"username": "ramson", "password": PWD})
    token = client.post("/api/auth/login", json={"username": "ramson", "password": PWD}).json()
    headers = {"Authorization": f"Bearer {token['access_token']}"}
    body = client.get("/api/graph", headers=headers).json()
    assert body["nodes"] == [] and body["edges"] == []
    assert body["counts"] == {}


def test_api_graph_from_seed_and_upload(client):
    client.post("/api/auth/register", json={"username": "ramson", "password": PWD})
    token = client.post("/api/auth/login", json={"username": "ramson", "password": PWD}).json()
    headers = {"Authorization": f"Bearer {token['access_token']}"}
    with SessionLocal() as db:
        seed_demo_events(db)
    client.post(
        "/api/documents", headers=headers,
        files={"file": ("a.txt", b"Contact ops@example.org", "text/plain")},
    )
    client.post(
        "/api/documents", headers=headers,
        files={"file": ("b.txt", b"Also ops@example.org", "text/plain")},
    )

    body = client.get("/api/graph", headers=headers).json()
    assert body["counts"]["document"] == 2
    assert body["counts"]["organisation"] == 1  # DEMO SOURCE
    assert any(e["relation"] == "shares_entity" for e in body["edges"])
    assert all(e["evidence"] for e in body["edges"])
    assert "Check the source" in body["disclaimer"]
