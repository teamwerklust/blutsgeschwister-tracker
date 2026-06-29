import requests
from bs4 import BeautifulSoup
import json
import os
from datetime import date

DATA_FILE = "prices.json"
BASE_URL = "https://www.blutsgeschwister.de/eu/en"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept-Language": "en-GB,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
}


def load_prices():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_prices(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def parse_price(price_str):
    """Convert price string like '€ 49,95' to float 49.95"""
    cleaned = price_str.replace("€", "").replace("\xa0", "").strip()
    cleaned = cleaned.replace(".", "").replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def scrape_products(url=BASE_URL, max_pages=5):
    products = {}
    page = 1

    while page <= max_pages:
        page_url = url if page == 1 else f"{url}?p={page}"
        try:
            resp = requests.get(page_url, headers=HEADERS, timeout=15)
            resp.raise_for_status()
        except requests.RequestException as e:
            print(f"Error fetching page {page}: {e}")
            break

        soup = BeautifulSoup(resp.text, "html.parser")

        # Try common product card selectors
        items = soup.select(".product-item, .product-card, article.product, li.item.product")
        if not items:
            items = soup.select("[class*='product-item'], [class*='product-card']")

        if not items:
            print(f"No product items found on page {page}, stopping.")
            break

        found_new = False
        for item in items:
            # Name
            name_el = item.select_one(
                ".product-item-name, .product-name, h2.name, h3.name, "
                "[class*='product-name'], [class*='product-title']"
            )
            name = name_el.get_text(strip=True) if name_el else None

            # Link
            link_el = item.select_one("a[href]")
            link = link_el["href"] if link_el else None
            if link and not link.startswith("http"):
                link = "https://www.blutsgeschwister.de" + link

            # Price
            price_el = item.select_one(
                ".price, .product-price, [class*='price']:not([class*='old']):not([class*='original'])"
            )
            price_str = price_el.get_text(strip=True) if price_el else None
            price = parse_price(price_str) if price_str else None

            # Sale/original price
            old_el = item.select_one("[class*='old-price'], [class*='original-price'], [class*='regular-price'], s")
            old_price_str = old_el.get_text(strip=True) if old_el else None
            old_price = parse_price(old_price_str) if old_price_str else None

            if name and price is not None:
                product_id = link or name
                products[product_id] = {
                    "name": name,
                    "price": price,
                    "old_price": old_price,
                    "url": link,
                    "price_str": price_str,
                }
                found_new = True

        print(f"Page {page}: found {len(items)} items, {len(products)} total unique products so far")

        # Check if there's a next page
        next_el = soup.select_one("a[rel='next'], .pages-item-next a, [class*='next'] a")
        if not next_el or not found_new:
            break
        page += 1

    return products


def update_prices():
    today = str(date.today())
    data = load_prices()

    print(f"Scraping {BASE_URL}...")
    current = scrape_products()

    if not current:
        return {"error": "No products found. The website structure may have changed.", "today": today}

    if today not in data:
        data[today] = {}

    data[today] = current
    save_prices(data)
    print(f"Saved {len(current)} products for {today}")
    return current


def get_price_drops():
    data = load_prices()
    dates = sorted(data.keys())

    if len(dates) < 2:
        return [], dates

    today = dates[-1]
    yesterday = dates[-2]

    drops = []
    for pid, today_info in data[today].items():
        if pid in data[yesterday]:
            yesterday_price = data[yesterday][pid]["price"]
            today_price = today_info["price"]
            if today_price < yesterday_price:
                diff = yesterday_price - today_price
                pct = (diff / yesterday_price) * 100
                drops.append({
                    "name": today_info["name"],
                    "url": today_info.get("url"),
                    "yesterday_price": yesterday_price,
                    "today_price": today_price,
                    "drop": diff,
                    "drop_pct": pct,
                    "old_price": today_info.get("old_price"),
                })

    drops.sort(key=lambda x: x["drop_pct"], reverse=True)
    return drops, dates
