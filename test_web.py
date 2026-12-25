def test_web_page_is_served(client):
    r = client.get("/web/")
    assert r.status_code == 200
    assert "PROJECT AEGIS" in r.text


def test_web_script_and_style_are_served(client):
    assert client.get("/web/app.js").status_code == 200
    assert client.get("/web/style.css").status_code == 200


def test_root_redirects_to_web(client):
    r = client.get("/", follow_redirects=False)
    assert r.status_code in (307, 308)
    assert r.headers["location"] == "/web/"


def test_strict_csp_on_web_only(client):
    web = client.get("/web/")
    assert "default-src 'self'" in web.headers["Content-Security-Policy"]
    assert "script-src 'self'" in web.headers["Content-Security-Policy"]
    api = client.get("/api/auth/me")
    assert "Content-Security-Policy" not in api.headers
