"""
Indirect sales estimation.

WB does not expose real sales, so we derive two estimates from the delta
between consecutive snapshots and store both. Both are normalized to
**sales per day** so graphs stay comparable regardless of collection cadence.

1. By reviews (auxiliary):
       sales = (reviews_now - reviews_prev) / conversion_rate
   ``conversion_rate`` is the share of buyers who leave a review (~0.03–0.07,
   configurable, default 0.05).

2. By stock (primary, usually more accurate):
       sales = max(0, total_stock_prev - total_stock_now)
   A stock increase means a restock, not negative sales -> clamp to 0.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional


@dataclass
class SalesEstimates:
    sales_by_reviews: Optional[float]
    sales_by_stock: Optional[float]


def _as_aware_utc(dt: datetime) -> datetime:
    """Treat naive datetimes (e.g. from SQLite) as UTC so subtraction works."""
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def estimate_sales(
    *,
    prev_captured_at: Optional[datetime],
    prev_reviews: Optional[int],
    prev_total_stock: Optional[int],
    cur_captured_at: datetime,
    cur_reviews: int,
    cur_total_stock: int,
    conversion_rate: float,
) -> SalesEstimates:
    """
    Compute per-day sales estimates for the interval ending at the current
    snapshot. With no previous snapshot the deltas are undefined -> ``None``.
    """
    if prev_captured_at is None:
        return SalesEstimates(sales_by_reviews=None, sales_by_stock=None)

    interval_seconds = (
        _as_aware_utc(cur_captured_at) - _as_aware_utc(prev_captured_at)
    ).total_seconds()
    interval_days = interval_seconds / 86400.0
    if interval_days <= 0:
        # Snapshots at (or before) the same instant — cannot normalize.
        return SalesEstimates(sales_by_reviews=None, sales_by_stock=None)

    # By reviews
    sales_by_reviews: Optional[float] = None
    if prev_reviews is not None and conversion_rate > 0:
        review_delta = max(0, cur_reviews - prev_reviews)
        sales_by_reviews = round((review_delta / conversion_rate) / interval_days, 3)

    # By stock
    sales_by_stock: Optional[float] = None
    if prev_total_stock is not None:
        stock_drop = max(0, prev_total_stock - cur_total_stock)
        sales_by_stock = round(stock_drop / interval_days, 3)

    return SalesEstimates(
        sales_by_reviews=sales_by_reviews,
        sales_by_stock=sales_by_stock,
    )
