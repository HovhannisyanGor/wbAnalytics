"""
WB snapshot collector.

Primary source: the public WB card JSON endpoint
    https://card.wb.ru/cards/v4/detail
(verified live — the older ``v2`` path now returns 404).

The JSON already exposes everything we track (price, sale price, rating,
reviews, per-warehouse stock), so the Playwright path from ``wb_parser.py`` is
used *only* as a fallback when the JSON request fails or returns no product —
exactly the antibot logic (custom UA, random delays, partial CSS-class
matching) from the existing scraper.

Notes about the live JSON (discovered by probing real articles):
  * ``products[].sizes[].price`` holds ``{basic, product}`` in **kopecks**
    (``basic`` = pre-discount price, ``product`` = discounted price).
  * ``products[].totalQuantity`` is a capped sentinel (it is ``50`` for every
    in-stock item regardless of the real count) and is therefore NOT used.
    The real stock is ``sum(sizes[].stocks[].qty)``.
  * Rating lives in ``reviewRating`` (1-decimal, the value shown on the card);
    review count lives in ``feedbacks``.
"""

from __future__ import annotations

import logging
import random
import time
from dataclasses import dataclass, field
from typing import Any, Optional

import httpx

logger = logging.getLogger(__name__)

CARD_URL = "https://card.wb.ru/cards/v4/detail"

# Moscow destination — returns warehouse stock for a fixed region so the stock
# figure is comparable across snapshots. Keep it constant for delta math.
DEFAULT_DEST = -1257786

# Reused verbatim from wb_parser.py.
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

BASE_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "*/*",
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
    "Origin": "https://www.wildberries.ru",
    "Referer": "https://www.wildberries.ru/",
}


class ProductNotFound(Exception):
    """Raised when WB returns no product for the given article."""


@dataclass
class StockEntry:
    wh: Optional[int]
    qty: int


@dataclass
class ProductMetrics:
    """A single point-in-time reading for a WB article."""

    wb_article: int
    name: str
    price: Optional[float]          # original price (basic), rubles
    sale_price: Optional[float]     # discounted price (product), rubles
    rating: Optional[float]
    reviews_count: int
    total_stock: int
    # Raw per-size / per-warehouse breakdown so estimates can be recomputed
    # from history later. Stored as-is in product_snapshots.raw_stock_json.
    raw_stock: list[dict[str, Any]] = field(default_factory=list)
    source: str = "json"            # "json" | "playwright"


# --------------------------------------------------------------------------- #
# JSON source (primary)
# --------------------------------------------------------------------------- #
def fetch_card_json(
    article: int,
    *,
    dest: int = DEFAULT_DEST,
    spp: int = 30,
    proxy: Optional[str] = None,
    timeout: float = 20.0,
) -> dict[str, Any]:
    """Fetch the raw card JSON for one article."""
    params = {
        "appType": 1,
        "curr": "rub",
        "dest": dest,
        "spp": spp,
        "nm": article,
    }
    with httpx.Client(headers=BASE_HEADERS, timeout=timeout, proxy=proxy) as client:
        resp = client.get(CARD_URL, params=params)
        resp.raise_for_status()
        return resp.json()


def _kopecks_to_rub(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        return round(int(value) / 100, 2)
    except (TypeError, ValueError):
        return None


def parse_card_json(data: dict[str, Any], article: int) -> ProductMetrics:
    """Turn a raw card-JSON payload into :class:`ProductMetrics`."""
    products = data.get("products") or []
    product: Optional[dict[str, Any]] = None
    for candidate in products:
        if candidate.get("id") == article:
            product = candidate
            break
    if product is None and products:
        product = products[0]
    if product is None:
        raise ProductNotFound(f"WB returned no product for article {article}")

    sizes = product.get("sizes") or []

    # Price: take the first size that exposes a price block. Across WB cards the
    # price is uniform per size for the vast majority of items.
    price = sale_price = None
    for size in sizes:
        price_block = size.get("price") or {}
        if price_block.get("basic") is not None:
            price = _kopecks_to_rub(price_block.get("basic"))
            sale_price = _kopecks_to_rub(
                price_block.get("product", price_block.get("basic"))
            )
            break

    # Real stock = sum of per-warehouse quantities (NOT totalQuantity).
    total_stock = sum(
        int(stock.get("qty", 0) or 0)
        for size in sizes
        for stock in (size.get("stocks") or [])
    )

    raw_stock = [
        {
            "optionId": size.get("optionId"),
            "origName": size.get("origName"),
            "price": size.get("price"),
            "stocks": [
                {"wh": s.get("wh"), "qty": s.get("qty")}
                for s in (size.get("stocks") or [])
            ],
        }
        for size in sizes
    ]

    rating = (
        product.get("reviewRating")
        or product.get("nmReviewRating")
        or product.get("rating")
        or None
    )
    reviews = int(
        product.get("feedbacks") or product.get("nmFeedbacks") or 0
    )

    return ProductMetrics(
        wb_article=article,
        name=product.get("name", "") or "",
        price=price,
        sale_price=sale_price,
        rating=float(rating) if rating else None,
        reviews_count=reviews,
        total_stock=total_stock,
        raw_stock=raw_stock,
        source="json",
    )


# --------------------------------------------------------------------------- #
# Playwright source (fallback only)
# --------------------------------------------------------------------------- #
def _clean_price(text: str) -> str:
    return text.replace("\xa0", "").replace("₽", "").replace(" ", "").strip()


def fetch_via_playwright(article: int, *, proxy: Optional[str] = None) -> ProductMetrics:
    """
    Fallback that reuses the antibot approach from ``wb_parser.py`` (custom UA,
    ``navigator.webdriver`` spoof, partial CSS-class matching). Only name + sale
    price are reliably scrapeable from HTML; everything else stays empty.
    Playwright is imported lazily so the app does not depend on it at runtime.
    """
    from playwright.sync_api import sync_playwright  # lazy import

    launch_args = ["--no-sandbox", "--disable-blink-features=AutomationControlled"]
    name = ""
    sale_price: Optional[float] = None

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=launch_args)
        context = browser.new_context(
            user_agent=USER_AGENT,
            locale="ru-RU",
            viewport={"width": 1280, "height": 800},
            proxy={"server": proxy} if proxy else None,
        )
        context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', { get: () => undefined });"
        )
        page = context.new_page()
        try:
            page.goto(
                f"https://www.wildberries.ru/catalog/{article}/detail.aspx",
                wait_until="domcontentloaded",
                timeout=30000,
            )
            page.wait_for_timeout(4000)
            try:
                name = page.locator("[class*=productTitle]").first.inner_text(
                    timeout=3000
                ).strip()
            except Exception:
                try:
                    name = page.locator("h1").first.inner_text(timeout=3000).strip()
                except Exception:
                    pass
            try:
                els = page.locator(
                    "[class*=mo-typography_color_accent],"
                    "[class*=mo-typography_color_danger]"
                ).all()
                for el in els[:5]:
                    txt = _clean_price(el.inner_text(timeout=1000))
                    if any(c.isdigit() for c in txt):
                        sale_price = float(txt)
                        break
            except Exception:
                pass
        finally:
            browser.close()

    return ProductMetrics(
        wb_article=article,
        name=name,
        price=None,
        sale_price=sale_price,
        rating=None,
        reviews_count=0,
        total_stock=0,
        raw_stock=[],
        source="playwright",
    )


# --------------------------------------------------------------------------- #
# Public entry point
# --------------------------------------------------------------------------- #
def collect_metrics(
    article: int,
    *,
    dest: int = DEFAULT_DEST,
    proxy: Optional[str] = None,
    delay_range: Optional[tuple[float, float]] = None,
    use_playwright_fallback: bool = True,
) -> ProductMetrics:
    """
    Collect a snapshot for one article.

    JSON is the primary source; Playwright is tried only if the JSON request
    fails. ``delay_range`` (e.g. ``(2, 8)``) sleeps a random interval *before*
    the request — used by the Celery batch task to space requests out. For a
    single user-triggered fetch leave it ``None``.
    """
    if delay_range:
        time.sleep(random.uniform(*delay_range))

    try:
        data = fetch_card_json(article, dest=dest, proxy=proxy)
        return parse_card_json(data, article)
    except ProductNotFound:
        raise
    except Exception as exc:  # network / antibot / parse error
        logger.warning("JSON source failed for nm=%s: %s", article, exc)
        if not use_playwright_fallback:
            raise
        logger.info("Falling back to Playwright for nm=%s", article)
        return fetch_via_playwright(article, proxy=proxy)
