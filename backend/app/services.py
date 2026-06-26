"""
Domain services shared by the HTTP API and Celery tasks.

The key one is :func:`create_snapshot`: collect live metrics for a tracked
product, diff against the previous snapshot to estimate sales, persist, and
backfill the product name on first capture.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import ProductSnapshot, TrackedProduct
from app.sales import estimate_sales
from app.scraper import ProductMetrics, collect_metrics

logger = logging.getLogger(__name__)


def latest_snapshot(db: Session, product_id: int) -> Optional[ProductSnapshot]:
    return db.scalar(
        select(ProductSnapshot)
        .where(ProductSnapshot.product_id == product_id)
        .order_by(ProductSnapshot.captured_at.desc())
        .limit(1)
    )


def collect_for_product(
    product: TrackedProduct, *, space_requests: bool = False
) -> ProductMetrics:
    """
    Fetch live metrics for a product.

    ``space_requests=True`` adds a random pre-request delay (used by the batch
    Celery task to be polite to WB); leave it ``False`` for user-triggered
    single fetches so the request stays snappy.
    """
    delay_range = (
        (settings.collect_delay_min, settings.collect_delay_max)
        if space_requests
        else None
    )
    return collect_metrics(
        product.wb_article,
        dest=settings.wb_dest,
        proxy=settings.wb_proxy,
        delay_range=delay_range,
    )


def persist_snapshot(
    db: Session, product: TrackedProduct, metrics: ProductMetrics
) -> ProductSnapshot:
    """Diff ``metrics`` against the previous snapshot, estimate sales, store."""
    # Backfill / refresh the human-readable name.
    if metrics.name and product.name != metrics.name:
        product.name = metrics.name

    prev = latest_snapshot(db, product.id)
    now = datetime.now(timezone.utc)

    est = estimate_sales(
        prev_captured_at=prev.captured_at if prev else None,
        prev_reviews=prev.reviews_count if prev else None,
        prev_total_stock=prev.total_stock if prev else None,
        cur_captured_at=now,
        cur_reviews=metrics.reviews_count,
        cur_total_stock=metrics.total_stock,
        conversion_rate=settings.conversion_rate,
    )

    snapshot = ProductSnapshot(
        product_id=product.id,
        captured_at=now,
        price=metrics.price,
        sale_price=metrics.sale_price,
        rating=metrics.rating,
        reviews_count=metrics.reviews_count,
        total_stock=metrics.total_stock,
        sales_by_reviews=est.sales_by_reviews,
        sales_by_stock=est.sales_by_stock,
        raw_stock_json=metrics.raw_stock,
    )
    db.add(snapshot)
    db.commit()
    db.refresh(snapshot)
    logger.info(
        "snapshot nm=%s price=%s reviews=%s stock=%s source=%s",
        product.wb_article,
        metrics.sale_price,
        metrics.reviews_count,
        metrics.total_stock,
        metrics.source,
    )
    return snapshot


def create_snapshot(
    db: Session, product: TrackedProduct, *, space_requests: bool = False
) -> ProductSnapshot:
    """Collect live metrics and persist a snapshot in one step."""
    metrics = collect_for_product(product, space_requests=space_requests)
    return persist_snapshot(db, product, metrics)
