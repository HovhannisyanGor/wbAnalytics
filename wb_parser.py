"""
Wildberries Price Checker — без скриншотов
==========================================
Запуск: python wb_parser.py
"""

import csv
import os
import time
import random
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

# ─────────────────────────────────────────────
# НАСТРОЙКИ
# ─────────────────────────────────────────────

ARTICLE_IDS = [
    # Вставь сюда свои артикулы
    265191351,
    1030739897,
    612636486,
]

OUTPUT_FILE = f"wb_товары_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
WORKERS = 3
DELAY_MIN = 2
DELAY_MAX = 4

# ─────────────────────────────────────────────


def clean_price(text: str) -> str:
    return text.replace("\xa0", "").replace("₽", "").replace(" ", "").strip()


def process_chunk(worker_id: int, article_ids: list, total: int, counter: dict) -> list:
    results = []

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
        )
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="ru-RU",
            viewport={"width": 1280, "height": 800},
        )
        context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
        """)

        page = context.new_page()

        try:
            page.goto("https://www.wildberries.ru", wait_until="domcontentloaded", timeout=20000)
            page.wait_for_timeout(2000)
        except Exception:
            pass

        for article_id in article_ids:
            result = {
                "article_id": article_id,
                "name": "",
                                "price_sale": "",
                "price_original": "",
                                                "url": f"https://www.wildberries.ru/catalog/{article_id}/detail.aspx",
                "status": "ok",
                "error": "",
            }

            try:
                page.goto(
                    f"https://www.wildberries.ru/catalog/{article_id}/detail.aspx",
                    wait_until="domcontentloaded",
                    timeout=30000,
                )
                page.wait_for_timeout(4000)

                # Название
                try:
                    el = page.locator("[class*=productTitle]").first
                    result["name"] = el.inner_text(timeout=3000).strip()
                except Exception:
                    pass
                if not result["name"]:
                    try:
                        result["name"] = page.locator("h1").first.inner_text(timeout=3000).strip()
                    except Exception:
                        pass

                # Цена со скидкой
                try:
                    els = page.locator("[class*=mo-typography_color_accent],[class*=mo-typography_color_danger]").all()
                    for el in els[:5]:
                        txt = clean_price(el.inner_text(timeout=1000))
                        if any(c.isdigit() for c in txt):
                            result["price_sale"] = txt
                            break
                except Exception:
                    pass
                if not result["price_sale"]:
                    try:
                        el = page.locator("[class*=FinalPrice],[class*=finalPrice],[class*=WalletPrice]").first
                        result["price_sale"] = clean_price(el.inner_text(timeout=3000))
                    except Exception:
                        pass

                # Цена без скидки
                try:
                    el = page.locator("[class*=OldPrice],[class*=oldPrice],[class*=strikethrough]").first
                    result["price_original"] = clean_price(el.inner_text(timeout=2000))
                except Exception:
                    pass

                if not result["price_sale"] and not result["price_original"]:
                    result["status"] = "no_price"
                    result["error"] = "цена не найдена"

            except PlaywrightTimeout:
                result["status"] = "timeout"
                result["error"] = "таймаут"
            except Exception as e:
                result["status"] = "error"
                result["error"] = str(e)

            results.append(result)

            counter["done"] += 1
            done = counter["done"]
            icon = "✅" if result["price_sale"] else "❌"
            price_info = f"{result['price_sale']} руб." if result["price_sale"] else result["error"]
            print(f"[{done:>2}/{total}] #{worker_id} {icon} {article_id} | {result['name'][:30] or '—'} | {price_info}")

            time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))

        browser.close()

    return results


def main():
    total = len(ARTICLE_IDS)
    print(f"📦 Товаров: {total} | 🔀 Браузеров: {WORKERS}")
    print(f"💾 Результат: {OUTPUT_FILE}")
    print("-" * 60)

    chunks = [ARTICLE_IDS[i::WORKERS] for i in range(WORKERS)]
    counter = {"done": 0}
    all_results = []

    with ThreadPoolExecutor(max_workers=WORKERS) as executor:
        futures = {
            executor.submit(process_chunk, i + 1, chunk, total, counter): i
            for i, chunk in enumerate(chunks) if chunk
        }
        for future in as_completed(futures):
            all_results.extend(future.result())

    order = {a: i for i, a in enumerate(ARTICLE_IDS)}
    all_results.sort(key=lambda r: order.get(r["article_id"], 9999))

    fieldnames = ["article_id", "name", "price_sale", "price_original", "url", "status", "error"]
    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_results)

    total_sum = sum(float(r["price_sale"]) for r in all_results if r["price_sale"] and r["price_sale"].replace(".", "").isdigit())
    ok = sum(1 for r in all_results if r["price_sale"])

    print("-" * 60)
    print(f"✅ С ценой: {ok} / {total}")
    print(f"💰 Общая сумма: {total_sum:,.0f} руб.")
    print(f"➗ Сумма / 3:   {total_sum / 3:,.0f} руб.")
    print(f"💾 Файл: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
