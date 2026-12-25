from fastapi.testclient import TestClient

from app.main import create_app

GOOD = {
    "JWT_SECRET": "a" * 40 + "Q1",
    "VAULT_KEY": "k",
    "DATABASE_URL": "postgresql+psycopg2://u:p@h/db",
    "CORS_ORIGINS": "https://app.example",
}


def test_docs_available_outside_production():
    client = TestClient(create_app({**GOOD}))
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200


def test_docs_hidden_in_production():
    client = TestClient(create_app({**GOOD, "AEGIS_ENV": "production"}))
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_unhandled_error_is_generic():
    app = create_app({**GOOD})

    @app.get("/boom")
    def boom():
        raise ValueError("internal secret detail")

    r = TestClient(app, raise_server_exceptions=False).get("/boom")
    assert r.status_code == 500
    assert r.json() == {"detail": "internal error"}
    assert "internal secret detail" not in r.text


def test_wildcard_cors_is_not_applied(client):
    r = client.get("/api/auth/me", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in {k.lower() for k in r.headers}
