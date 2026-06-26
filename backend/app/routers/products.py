"""Tracked-product endpoints. All require auth and are scoped to the owner."""

from __future__ import annotations

import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import ProductSnapshot, TrackedProduct, User
from app.schemas import ProductCreate, ProductOut, SnapshotOut
from app.scraper import ProductNotFound
from app.services import (
    collect_for_product,
    create_snapshot,
    latest_snapshot,
    persist_snapshot,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/products", tags=["products"])


def _get_owned_product(db: Session, user: User, product_id: int) -> TrackedProduct:
    product = db.get(TrackedProduct, product_id)
    if product is None or product.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Product not found"
        )
    return product


def _to_out(product: TrackedProduct, snapshot: ProductSnapshot | None) -> ProductOut:
    return ProductOut(
        id=product.id,
        wb_article=product.wb_article,
        name=product.name,
        created_at=product.created_at,
        last_snapshot=SnapshotOut.model_validate(snapshot) if snapshot else None,
    )


@router.get("", response_model=list[ProductOut])
def list_products(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ProductOut]:
    products = list(
        db.scalars(
            select(TrackedProduct)
            .where(TrackedProduct.user_id == user.id)
            .order_by(TrackedProduct.created_at.desc())
        )
    )
    return [_to_out(p, latest_snapshot(db, p.id)) for p in products]


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def add_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProductOut:
    existing = db.scalar(
        select(TrackedProduct).where(
            TrackedProduct.user_id == user.id,
            TrackedProduct.wb_article == payload.wb_article,
        )
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Product already tracked"
        )

    # Validate the article + fetch its name/metrics up front (single request),
    # so we never create a dangling product for a non-existent article.
    product = TrackedProduct(user_id=user.id, wb_article=payload.wb_article, name="")
    try:
        metrics = collect_for_product(product)
    except ProductNotFound:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"WB article {payload.wb_article} not found",
        )
    except Exception as exc:  # noqa: BLE001 — surface scraping failures clearly
        logger.exception("Failed to collect metrics for nm=%s", payload.wb_article)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch data from WB: {exc}",
        )

    db.add(product)
    db.commit()
    db.refresh(product)

    snapshot = persist_snapshot(db, product, metrics)
    return _to_out(product, snapshot)


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(
    product_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    product = _get_owned_product(db, user, product_id)
    db.delete(product)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{product_id}/snapshots", response_model=list[SnapshotOut])
def get_snapshots(
    product_id: int,
    from_: datetime | None = Query(default=None, alias="from"),
    to: datetime | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ProductSnapshot]:
    _get_owned_product(db, user, product_id)
    stmt = select(ProductSnapshot).where(ProductSnapshot.product_id == product_id)
    if from_ is not None:
        stmt = stmt.where(ProductSnapshot.captured_at >= from_)
    if to is not None:
        stmt = stmt.where(ProductSnapshot.captured_at <= to)
    stmt = stmt.order_by(ProductSnapshot.captured_at.asc())
    return list(db.scalars(stmt))


@router.post("/{product_id}/refresh", response_model=ProductOut)
def refresh_product(
    product_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProductOut:
    product = _get_owned_product(db, user, product_id)
    try:
        snapshot = create_snapshot(db, product)
    except ProductNotFound:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"WB article {product.wb_article} not found",
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Refresh failed for nm=%s", product.wb_article)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch data from WB: {exc}",
        )
    return _to_out(product, snapshot)
