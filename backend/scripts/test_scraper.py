"""
Standalone smoke test for the snapshot collector (project step 3).

Run BEFORE building the rest of the app to confirm the WB JSON source and both
sales estimates work against a real article.

    python scripts/test_scraper.py [nm_id ...]

With no args it tests a few sample articles. It also demonstrates the sales
math by feeding a synthetic "previous" snapshot taken 1 day earlier.
"""

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.scraper import collect_metrics  # noqa: E402
from app.sales import estimate_sales  # noqa: E402

DEFAULT_ARTICLES = [265191351, 179198634, 834329534]
CONVERSION_RATE = 0.05


def main() -> None:
    articles = [int(a) for a in sys.argv[1:]] or DEFAULT_ARTICLES
    now = datetime.now(timezone.utc)

    for nm in articles:
        print("=" * 72)
        print(f"Article {nm}")
        print("-" * 72)
        try:
            m = collect_metrics(nm, use_playwright_fallback=False)
        except Exception as exc:  # noqa: BLE001
            print(f"  FAILED: {exc!r}")
            continue

        print(f"  source       : {m.source}")
        print(f"  name         : {m.name}")
        print(f"  price        : {m.price} ₽   (original / strikethrough)")
        print(f"  sale_price   : {m.sale_price} ₽   (discounted)")
        print(f"  rating       : {m.rating}")
        print(f"  reviews      : {m.reviews_count}")
        print(f"  total_stock  : {m.total_stock}   (summed per-warehouse qty)")
        print(f"  raw_stock    : {json.dumps(m.raw_stock, ensure_ascii=False)[:300]}...")

        # Demonstrate the sales math with a synthetic previous snapshot
        # (1 day ago: 20 fewer reviews, 15 more units in stock).
        est = estimate_sales(
            prev_captured_at=now - timedelta(days=1),
            prev_reviews=max(0, m.reviews_count - 20),
            prev_total_stock=m.total_stock + 15,
            cur_captured_at=now,
            cur_reviews=m.reviews_count,
            cur_total_stock=m.total_stock,
            conversion_rate=CONVERSION_RATE,
        )
        print("  -- sales estimate vs. synthetic snapshot 1 day ago --")
        print(f"     +20 reviews @ cr={CONVERSION_RATE} -> sales_by_reviews = {est.sales_by_reviews}/day")
        print(f"     -15 stock              -> sales_by_stock   = {est.sales_by_stock}/day")

    print("=" * 72)


if __name__ == "__main__":
    main()
