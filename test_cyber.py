from datetime import datetime, timedelta, timezone

from app.cyber_rules import analyze_logs
from app.db import SessionLocal
from app.seed import seed_demo_cyber_logs

PWD = "correct-horse-battery"
BASE = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)  # 10:00 UTC, normal hours


def rec(minutes: float, user: str = "ramson", ip: str = "10.0.0.1", outcome: str = "failure",
        base: datetime = BASE) -> dict:
    return {
        "occurred_at": base + timedelta(minutes=minutes),
        "username": user,
        "ip_address": ip,
        "outcome": outcome,
    }


def rules(alerts: list[dict]) -> list[str]:
    return [a["rule"] for a in alerts]


def _auth(client) -> dict:
    client.post("/api/auth/register", json={"username": "ramson", "password": PWD})
    r = client.post("/api/auth/login", json={"username": "ramson", "password": PWD})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


# --- rules (pure functions) ---

def test_five_failures_in_window_trigger_burst():
    alerts = analyze_logs([rec(m) for m in (0, 0.5, 1, 1.5, 2)])
    assert "failed_login_burst_user" in rules(alerts)
    assert "failed_login_burst_ip" in rules(alerts)


def test_four_failures_do_not_trigger():
    assert analyze_logs([rec(m) for m in (0, 1, 2, 3)]) == []


def test_failures_spread_out_do_not_trigger():
    # Five failures over 12 minutes: no 10-minute window holds five of them.
    assert analyze_logs([rec(m) for m in (0, 3, 6, 9, 12)]) == []


def test_ten_failures_are_high_severity():
    alerts = analyze_logs([rec(m / 10) for m in range(10)])
    burst = next(a for a in alerts if a["rule"] == "failed_login_burst_user")
    assert burst["severity"] == "high"
    assert burst["count"] == 10


def test_success_after_failures_is_high():
    records = [rec(m) for m in (0, 1, 2, 3, 4)] + [rec(5, outcome="success")]
    alerts = analyze_logs(records)
    hit = next(a for a in alerts if a["rule"] == "success_after_failures")
    assert hit["severity"] == "high"
    assert hit["username"] == "ramson"


def test_off_hours_success_is_low():
    night = BASE.replace(hour=3)
    alerts = analyze_logs([rec(0, outcome="success", base=night)])
    hit = next(a for a in alerts if a["rule"] == "off_hours_login")
    assert hit["severity"] == "low"


def test_three_ips_in_an_hour_is_medium():
    records = [
        rec(0, ip="10.0.0.1", outcome="success"),
        rec(10, ip="10.0.0.2", outcome="success"),
        rec(25, ip="10.0.0.3", outcome="success"),
    ]
    hit = next(a for a in analyze_logs(records) if a["rule"] == "success_multi_ip")
    assert hit["severity"] == "medium"


def test_normal_login_raises_nothing():
    assert analyze_logs([rec(0, outcome="success")]) == []


def test_alerts_sorted_most_severe_first():
    records = [rec(m) for m in (0, 1, 2, 3, 4)] + [rec(5, outcome="success")]
    severities = [a["severity"] for a in analyze_logs(records)]
    assert severities == sorted(severities, key=lambda s: {"high": 0, "medium": 1, "low": 2}[s])


# --- API ---

def test_cyber_requires_auth(client):
    assert client.get("/api/cyber/alerts").status_code == 401
    assert client.post("/api/cyber/logs", json={"entries": []}).status_code == 401


def test_ingest_then_alerts(client):
    headers = _auth(client)
    entries = [
        {"timestamp": (BASE + timedelta(seconds=s)).isoformat(), "username": "ramson",
         "ip_address": "10.0.0.9", "outcome": "failure"}
        for s in range(0, 50, 10)
    ]
    r = client.post("/api/cyber/logs", headers=headers, json={"entries": entries})
    assert r.status_code == 201
    assert r.json() == {"accepted": 5}

    body = client.get("/api/cyber/alerts", headers=headers).json()
    assert body["total_logs"] == 5
    assert body["demo_logs"] == 0
    assert "failed_login_burst_user" in [a["rule"] for a in body["alerts"]]
    assert body["counts"]["medium"] >= 1
    assert "not proof of an attack" in body["disclaimer"]


def test_empty_state(client):
    headers = _auth(client)
    body = client.get("/api/cyber/alerts", headers=headers).json()
    assert body["total_logs"] == 0
    assert body["alerts"] == []
    assert body["counts"] == {"high": 0, "medium": 0, "low": 0}


def test_invalid_outcome_rejected(client):
    headers = _auth(client)
    entry = {"timestamp": BASE.isoformat(), "username": "a", "ip_address": "10.0.0.1",
             "outcome": "maybe"}
    assert client.post("/api/cyber/logs", headers=headers,
                       json={"entries": [entry]}).status_code == 422


def test_invalid_ip_rejected(client):
    headers = _auth(client)
    entry = {"timestamp": BASE.isoformat(), "username": "a", "ip_address": "not-an-ip",
             "outcome": "failure"}
    assert client.post("/api/cyber/logs", headers=headers,
                       json={"entries": [entry]}).status_code == 422


def test_batch_size_limit(client):
    headers = _auth(client)
    entry = {"timestamp": BASE.isoformat(), "username": "a", "ip_address": "10.0.0.1",
             "outcome": "failure"}
    assert client.post("/api/cyber/logs", headers=headers,
                       json={"entries": [entry] * 1001}).status_code == 422


def test_empty_batch_rejected(client):
    headers = _auth(client)
    assert client.post("/api/cyber/logs", headers=headers,
                       json={"entries": []}).status_code == 422


def test_demo_seed_produces_each_rule(client):
    headers = _auth(client)
    with SessionLocal() as db:
        assert seed_demo_cyber_logs(db) == 9
        assert seed_demo_cyber_logs(db) == 0

    body = client.get("/api/cyber/alerts", headers=headers).json()
    found = {a["rule"] for a in body["alerts"]}
    assert {"failed_login_burst_user", "failed_login_burst_ip", "success_after_failures",
            "off_hours_login", "success_multi_ip"} <= found
    assert body["demo_logs"] == 9
