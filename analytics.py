"""Predictive analytics: weekly counts, a linear trend, a simple forecast, scenarios and indicators.

Honesty rules baked in:
- Observed counts are facts from stored rows. Forecasts are model outputs, never facts.
- Every forecast is marked is_prediction=True and carries an interval and a confidence level.
- With little data, confidence is LOW and the reason is stated.
- The model is ordinary least squares on weekly counts. It ignores seasonality, shocks and
  anything outside the data. It is a baseline for comparison, not a forecast of reality.
"""
import math
from collections import Counter
from datetime import date, datetime, timedelta, timezone

HORIZON_WEEKS = 4
MIN_WEEKS_FOR_CONFIDENCE = 8
ELEVATED_RATIO = 1.5


def week_start(ts: datetime) -> date:
    """Monday of the UTC week containing ts."""
    d = ts.astimezone(timezone.utc).date()
    return d - timedelta(days=d.weekday())


def weekly_counts(timestamps: list[datetime], weeks: int, now: datetime) -> list[tuple[date, int]]:
    """Counts per week, oldest first, including zero weeks. The last entry is the current week."""
    current = week_start(now)
    starts = [current - timedelta(weeks=weeks - 1 - i) for i in range(weeks)]
    counts = Counter(week_start(t) for t in timestamps)
    return [(s, counts.get(s, 0)) for s in starts]


def linear_fit(ys: list[float]) -> tuple[float, float, float]:
    """Least squares on x = 0..n-1. Returns (slope, intercept, r_squared)."""
    n = len(ys)
    if n < 2:
        return 0.0, (ys[0] if ys else 0.0), 0.0
    xs = list(range(n))
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx
    intercept = my - slope * mx
    ss_tot = sum((y - my) ** 2 for y in ys)
    ss_res = sum((y - (intercept + slope * x)) ** 2 for x, y in zip(xs, ys))
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0.0
    return slope, intercept, max(0.0, min(1.0, r2))


def forecast(counts: list[int], horizon: int = HORIZON_WEEKS) -> list[dict]:
    """Expected count and a rough 95% band for the next weeks, from the linear trend."""
    n = len(counts)
    slope, intercept, _ = linear_fit(counts)
    if n > 2:
        resid = [y - (intercept + slope * x) for x, y in enumerate(counts)]
        sigma = math.sqrt(sum(r * r for r in resid) / (n - 2))
    else:
        sigma = 0.0
    out = []
    for step in range(1, horizon + 1):
        x = n - 1 + step
        expected = max(0.0, intercept + slope * x)
        out.append({
            "steps_ahead": step,
            "expected": round(expected, 2),
            "low": round(max(0.0, expected - 1.96 * sigma), 2),
            "high": round(expected + 1.96 * sigma, 2),
        })
    return out


def confidence(n_weeks: int, r2: float) -> tuple[str, str]:
    if n_weeks < MIN_WEEKS_FOR_CONFIDENCE:
        return "low", f"Only {n_weeks} week(s) of data. At least {MIN_WEEKS_FOR_CONFIDENCE} are needed."
    if r2 >= 0.6:
        return "high", f"The linear trend explains {r2:.0%} of the variation in weekly counts."
    if r2 >= 0.3:
        return "medium", f"The linear trend explains {r2:.0%} of the variation. Treat it with care."
    return "low", f"The linear trend explains only {r2:.0%} of the variation. The data is noisy."


def scenarios(counts: list[int], horizon: int = HORIZON_WEEKS) -> list[dict]:
    """Three what-if totals for the next weeks. These are assumptions, not predictions."""
    n = len(counts)
    slope, intercept, _ = linear_fit(counts)
    mean = sum(counts) / n if n else 0.0
    steps = range(1, horizon + 1)
    trend_total = sum(max(0.0, intercept + slope * (n - 1 + s)) for s in steps)
    damped_total = sum(max(0.0, intercept + 0.5 * slope * (n - 1 + s)) for s in steps)
    flat_total = mean * horizon
    return [
        {"name": "continue_trend", "next_weeks_total": round(trend_total, 1),
         "description": "Assumes the recent linear trend keeps going."},
        {"name": "damped_trend", "next_weeks_total": round(damped_total, 1),
         "description": "Assumes half of the recent trend slope."},
        {"name": "flat", "next_weeks_total": round(flat_total, 1),
         "description": "Assumes the average weekly count stays the same."},
    ]


def risk_indicators(counts: list[int]) -> list[dict]:
    """Simple indicators from observed counts. Not a risk assessment."""
    if len(counts) < 4:
        return [{"name": "recent_vs_prior_average", "value": None, "level": "insufficient",
                 "explanation": "Need at least 4 weeks to compare."}]
    prior = counts[:-1]
    prior_mean = sum(prior) / len(prior)
    latest = counts[-1]
    if prior_mean == 0:
        return [{"name": "recent_vs_prior_average", "value": None, "level": "insufficient",
                 "explanation": "No events in the earlier weeks, so no ratio can be computed."}]
    ratio = latest / prior_mean
    level = "elevated" if ratio >= ELEVATED_RATIO else "normal"
    return [{
        "name": "recent_vs_prior_average",
        "value": round(ratio, 2),
        "level": level,
        "explanation": f"The latest week has {latest} events, against an average of "
                       f"{prior_mean:.1f} in the earlier weeks.",
    }]
