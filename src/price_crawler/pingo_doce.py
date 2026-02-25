from __future__ import annotations

from typing import List

from playwright.async_api import BrowserContext, Page, TimeoutError
from bs4 import BeautifulSoup

from .base import BaseCrawler
from .models import Product


class PingoDoceCrawler(BaseCrawler):
    supermarket_name = "Pingo Doce"

    def __init__(self, context: BrowserContext) -> None:
        self._context = context

    async def search(self, query: str, limit: int = 10) -> List[Product]:
        page: Page = await self._context.new_page()
        try:
            # Pingo Doce search URL (Search-Show endpoint).
            search_url = (
                "https://www.pingodoce.pt/on/demandware.store/"
                "Sites-pingo-doce-Site/default/Search-Show?q="
                f"{query}"
            )
            await page.goto(search_url, wait_until="networkidle")

            # Click "Ver mais" button to load more results when available.
            # Example button:
            # <button class="btn btn-outline-primary col-12 col-sm-4 more" ...>Ver mais</button>
            max_clicks = 5
            for _ in range(max_clicks):
                try:
                    more_button = await page.wait_for_selector(
                        "button.more", timeout=2000
                    )
                except TimeoutError:
                    break

                if not await more_button.is_visible():
                    break

                await more_button.click()
                await page.wait_for_timeout(1500)

            html = await page.content()
            soup = BeautifulSoup(html, "html.parser")

            products: List[Product] = []

            # Each product is inside a div.product with nested
            # .product-name-link, optional .product-brand-name and
            # .product-price .sales .value.
            for card in soup.select("div.product")[:limit]:
                name_el = card.select_one("div.product-name-link a")
                brand_el = card.select_one("div.product-brand-name")
                # Prefer numeric value attribute if present
                price_value_el = card.select_one("div.product-price span.sales span.value")
                price_text_el = card.select_one("div.product-price span.sales")
                link_el = card.select_one("div.product-name-link a[href]") or card.select_one(
                    "div.product-tile-image a.product-tile-image-link[href]"
                )

                if not (name_el and (price_value_el or price_text_el)):
                    continue
                name = name_el.get_text(strip=True)
                brand = brand_el.get_text(strip=True) if brand_el else ""
                if brand and brand.lower() not in name.lower():
                    name = f"{name} {brand}"

                if price_value_el and price_value_el.get("content"):
                    price_str = price_value_el["content"]
                else:
                    raw_price = price_text_el.get_text(strip=True).replace("\u00a0", " ")
                    price_str = (
                        raw_price.replace("€", "")
                        .replace("EUR", "")
                        .strip()
                        .replace(",", ".")
                    )
                try:
                    price = float(price_str)
                except ValueError:
                    continue

                url = None
                if link_el and link_el.get("href"):
                    href = link_el["href"]
                    if href.startswith("http"):
                        url = href
                    else:
                        url = "https://www.pingodoce.pt" + href

                products.append(
                    Product(
                        name=name,
                        price=price,
                        currency="EUR",
                        supermarket=self.supermarket_name,
                        url=url,
                    )
                )

            return self.sort_by_price(products)
        finally:
            await page.close()

