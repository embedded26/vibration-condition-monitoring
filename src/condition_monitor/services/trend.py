"""Trend analysis and remaining-time estimate to a vibration limit."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class TrendResult:
    slope_per_day: float
    intercept: float
    days_to_limit: float | None
    points: int


def linear_trend(points: list[tuple[datetime, float]], limit: float) -> TrendResult | None:
    """Least-squares fit of value vs. time; projects when `limit` will be crossed."""
    if len(points) < 3:
        return None
    t0 = points[0][0]
    xs = [(t - t0).total_seconds() / 86_400 for t, _ in points]
    ys = [v for _, v in points]
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return None
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True)) / sxx
    intercept = my - slope * mx
    days = None
    current = ys[-1]  # latest observed value; already past the limit means 0 days
    if slope > 1e-9:
        days = max(0.0, (limit - current) / slope)
    return TrendResult(slope, intercept, days, n)
