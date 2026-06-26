"""
Wildberries Price Checker — со скриншотами
==========================================
Запуск: python wb_parser_screens.py
Скриншоты сохраняются в папку: screenshots/
"""

import csv
import os
import time
import random
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout


ARTICLE_IDS = [
    834329534,
    819754615,
    628021948,
    521317034,
    873088730,
    224950055,
    612550595,
    318445199,
    882351215,
    1059781035,
    179198634,
    1032533957,
    850456767,
    816690136,
    773443305,
    1055792150,
    437039391,
    785197403,
    289173569,
    1100544170,
    923326133,
    906738037,
    929679361,
    1031341888,
    625211224,
    1090499446,
    897232023,
    1089514366,
    698940052,
    380348250,
    1006626111,
    1055130085,
    498587464,
    988817050,
    468009200,
    1107589395,
    955918934,
    585407157,
    531493911,
    983124852,
    690223965,
    924710603,
    906759032,
    676455014,
    221908275,
    1008183245,
    843573071,
    1042831317,
    874017026,
    1064250105,
    1089928785,
    171278141,
    925010933,
]

OUTPUT_FILE = f"wb_товары_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
SCREENSHOTS_DIR = "screenshots"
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
                                                "screenshot": "",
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

                # Скриншот
                try:
                    os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
                    screenshot_path = os.path.join(SCREENSHOTS_DIR, f"товар_{article_id}.png")
                    page.screenshot(path=screenshot_path, full_page=False)
                    result["screenshot"] = screenshot_path
                    print(f"    📸 Скриншот: {screenshot_path}")
                except Exception as se:
                    print(f"    ⚠️  Скриншот не удался: {se}")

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
    print(f"📸 Скриншоты: {SCREENSHOTS_DIR}/")
    print("-" * 60)

    os.makedirs(SCREENSHOTS_DIR, exist_ok=True)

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

    fieldnames = ["article_id", "name", "price_sale", "price_original", "screenshot", "url", "status", "error"]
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
    print(f"📸 Скриншоты в папке: {SCREENSHOTS_DIR}/")


if __name__ == "__main__":
    main()
