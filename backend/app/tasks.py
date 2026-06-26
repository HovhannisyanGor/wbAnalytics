"""Celery tasks: scheduled batch collection + single-product collection."""

from __future__ import annotations

import logging
import random

from sqlalchemy import select

from app.celery_app import celery_app
from app.config import settings
from app.database import SessionLocal
from app.models import TrackedProduct
from app.services import create_snapshot

logger = logging.getLogger(__name__)


@celery_app.task(name="app.tasks.collect_all_snapshots")
def collect_all_snapshots() -> dict[str, int]:
    """
    Beat entrypoint (daily). Fans out one ``collect_product_snapshot`` task per
    tracked product, staggered with a random countdown so requests to WB are
    spread out instead of firing in a burst.
    """
    with SessionLocal() as db:
        product_ids = list(db.scalars(select(TrackedProduct.id)))

    offset = 0.0
    for pid in product_ids:
        collect_product_snapshot.apply_async((pid,), countdown=offset)
        offset += random.uniform(settings.collect_delay_min, settings.collect_delay_max)

    logger.info("Scheduled collection for %d products", len(product_ids))
    return {"scheduled": len(product_ids)}


@celery_app.task(
    name="app.tasks.collect_product_snapshot",
    bind=True,
    max_retries=2,
    default_retry_delay=60,
)
def collect_product_snapshot(self, product_id: int) -> dict[str, object]:
    """Collect and store a single snapshot for one tracked product."""
    with SessionLocal() as db:
        product = db.get(TrackedProduct, product_id)
        if product is None:
            logger.warning("Product %s no longer exists; skipping", product_id)
            return {"product_id": product_id, "status": "missing"}
        try:
            snapshot = create_snapshot(db, product, space_requests=True)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Collection failed for nm=%s", product.wb_article)
            raise self.retry(exc=exc)

    return {
        "product_id": product_id,
        "snapshot_id": snapshot.id,
        "sale_price": snapshot.sale_price,
        "total_stock": snapshot.total_stock,
    }
