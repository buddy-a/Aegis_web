"""Predictive analytics endpoint. Observed facts and predictions are returned in separate sections."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import analytics
from ..db import get_db
from ..models import IntelEvent, User
from .auth import get_current_user

router = APIRouter(prefix="/api/analytics", tags=["analytics"])

CATEGORIES = {"global", "cyber", "investigation", "environment"}
METHOD = (
    "Ordinary least squares on weekly event counts (UTC weeks starting Monday). "
    "No seasonality, no external factors. Use it as a baseline for comparison only."
)
DISCLAIMER = (
    "Observed counts are facts from stored records. Everything in the forecast, "
    "scenarios and confidence sections is a model output, not a fact."
)


class ObservedWeek(BaseModel):
    week_start: str
    count: int


class TrendOut(BaseModel):
    slope_per_week: float
    r_squared: float
    direction: str


class ForecastWeek(BaseModel):
    is_prediction: bool = True
    steps_ahead: int
    expected: float
    low: float
    high: float


class ScenarioOut(BaseModel):
    name: str
    next_weeks_total: float
    description: str


class RiskOut(BaseModel):
    name: str
    value: float | None
    level: str
    explanation: str


class ReportOut(BaseModel):
    category: str
    weeks: int
    observed: list[ObservedWeek]
    observed_total: int
    demo_events_included: int
    trend: TrendOut
    forecast: list[ForecastWeek]
    confidence: str
    confidence_reason: str
    scenarios: list[ScenarioOut]
    risk_indicators: list[RiskOut]
    method: str = METHOD
    disclaimer: str = DISCLAIMER


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


@router.get("/report", response_model=ReportOut)
def report(
    category: str = Query("environment"),
    weeks: int = Query(12, ge=4, le=52),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> ReportOut:
    if category not in CATEGORIES:
        raise HTTPException(status_code=422, detail="unknown category")

    now = datetime.now(timezone.utc)
    window_start = analytics.week_start(now) - timedelta(weeks=weeks - 1)
    rows = (
        db.query(IntelEvent)
        .filter(IntelEvent.category == category)
        .order_by(IntelEvent.occurred_at.desc())
        .limit(5000)
        .all()
    )
    in_window = [r for r in rows if analytics.week_start(_aware(r.occurred_at)) >= window_start]
    series = analytics.weekly_counts([_aware(r.occurred_at) for r in in_window], weeks, now)
    counts = [c for _, c in series]

    slope, _, r2 = analytics.linear_fit([float(c) for c in counts])
    direction = "rising" if slope > 0.05 else "falling" if slope < -0.05 else "flat"
    level, reason = analytics.confidence(weeks, r2)

    return ReportOut(
        category=category,
        weeks=weeks,
        observed=[ObservedWeek(week_start=s.isoformat(), count=c) for s, c in series],
        observed_total=sum(counts),
        demo_events_included=sum(1 for r in in_window if r.is_demo),
        trend=TrendOut(slope_per_week=round(slope, 3), r_squared=round(r2, 3), direction=direction),
        forecast=[ForecastWeek(**f) for f in analytics.forecast(counts)],
        confidence=level,
        confidence_reason=reason,
        scenarios=[ScenarioOut(**s) for s in analytics.scenarios(counts)],
        risk_indicators=[RiskOut(**r) for r in analytics.risk_indicators(counts)],
    )
