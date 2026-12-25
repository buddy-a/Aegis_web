from datetime import datetime, timedelta, timezone

from app import analytics
from app.db import SessionLocal
from app.seed import seed_demo_events

PWD = "correct-horse-battery"
NOW = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)  # a Monday


def _auth(client) -> dict:
    client.post("/api/auth/register", json={"username": "ramson", "password": PWD})
    r = client.post("/api/auth/login", json={"username": "ramson", "password": PWD})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


# --- pure maths ---

def test_weekly_counts_fill_zero_weeks_and_end_at_current_week():
    stamps = [NOW, NOW - timedelta(days=8), NOW - timedelta(days=8, hours=1)]
    series = analytics.weekly_counts(stamps, weeks=4, now=NOW)
    assert len(series) == 4
    assert series[-1][0].isoformat() == "2026-12-07"
    # Weeks start Nov 16, Nov 23, Nov 30, Dec 7. Nov 29 falls in the Nov 23 week.
    assert [c for _, c in series] == [0, 2, 0, 1]


def test_linear_fit_on_perfect_line():
    slope, intercept, r2 = analytics.linear_fit([1, 3, 5, 7, 9])
    assert round(slope, 6) == 2
    assert round(intercept, 6) == 1
    assert round(r2, 6) == 1


def test_forecast_is_marked_and_bounded():
    f = analytics.forecast([2, 3, 4, 5, 6, 7, 8, 9])
    assert len(f) == analytics.HORIZON_WEEKS
    assert all(item["low"] <= item["expected"] <= item["high"] for item in f)
    assert f[0]["expected"] > 9  # continues the upward trend


def test_forecast_never_goes_negative():
    f = analytics.forecast([9, 7, 5, 3, 1, 0, 0, 0])
    assert all(item["expected"] >= 0 and item["low"] >= 0 for item in f)


def test_confidence_low_with_few_weeks():
    level, reason = analytics.confidence(4, 0.99)
    assert level == "low"
    assert "At least 8" in reason


def test_confidence_high_needs_strong_fit_and_enough_weeks():
    level, _ = analytics.confidence(12, 0.9)
    assert level == "high"


def test_risk_indicator_elevated_on_spike():
    ind = analytics.risk_indicators([1, 1, 1, 1, 5])[0]
    assert ind["level"] == "elevated"
    assert ind["value"] == 5.0


def test_risk_indicator_insufficient_without_history():
    ind = analytics.risk_indicators([0, 0, 0, 3])[0]
    assert ind["level"] == "insufficient"


def test_scenarios_are_three_named_assumptions():
    names = [s["name"] for s in analytics.scenarios([1, 2, 3, 4, 5, 6, 7, 8])]
    assert names == ["continue_trend", "damped_trend", "flat"]


# --- API ---

def test_analytics_requires_auth(client):
    assert client.get("/api/analytics/report").status_code == 401


def test_report_with_no_data(client):
    headers = _auth(client)
    body = client.get("/api/analytics/report?weeks=12", headers=headers).json()
    assert body["observed_total"] == 0
    assert body["confidence"] == "low"
    assert all(f["is_prediction"] is True for f in body["forecast"])
    assert "not a fact" in body["disclaimer"]


def test_report_separates_observed_from_forecast(client):
    headers = _auth(client)
    with SessionLocal() as db:
        seed_demo_events(db)
    body = client.get("/api/analytics/report?category=environment&weeks=12",
                      headers=headers).json()
    assert len(body["observed"]) == 12
    assert body["observed_total"] == sum(w["count"] for w in body["observed"])
    assert body["demo_events_included"] >= 1  # demo rows are disclosed, not hidden
    assert len(body["forecast"]) == 4
    assert len(body["scenarios"]) == 3


def test_report_validates_inputs(client):
    headers = _auth(client)
    assert client.get("/api/analytics/report?category=bogus", headers=headers).status_code == 422
    assert client.get("/api/analytics/report?weeks=2", headers=headers).status_code == 422
    assert client.get("/api/analytics/report?weeks=53", headers=headers).status_code == 422
