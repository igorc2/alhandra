from __future__ import annotations

from typing import List
from urllib.parse import quote_plus
import os
import re

from playwright.async_api import BrowserContext, Page
from bs4 import BeautifulSoup

from .base import BaseCrawler
from .models import Product


class AldiCrawler(BaseCrawler):
    supermarket_name = "Aldi"

    def __init__(self, context: BrowserContext) -> None:
        self._context = context

    async def search(self, query: str, limit: int = 10) -> List[Product]:
        page: Page = await self._context.new_page()
        try:
            search_url = (
                "https://www.aldi.pt/procurar.html?query="
                f"{quote_plus(query)}"
                "&searchCategory=Submitted%20Search"
            )
            await page.goto(search_url, wait_until="networkidle")

            html = await page.content()
            soup = BeautifulSoup(html, "html.parser")

            # Optional debug: dump raw HTML and parsed products when ALDI_DEBUG=1
            debug = os.getenv("ALDI_DEBUG") == "1"
            if debug:
                try:
                    with open("aldi_debug.html", "w", encoding="utf-8") as f:
                        f.write(html)
                except OSError:
                    pass

            products: List[Product] = []

            # Cards:
            # <div class="mod-article-tile mod-article-tile--default" ...>
            # We intentionally do NOT slice here so we can pick up all matches
            # across both "Oportunidades" and "Produtos" sections.
            for card in soup.select("div.mod-article-tile.mod-article-tile--default"):
                brand_el = card.select_one("span.mod-article-tile__brand")
                title_el = card.select_one("span.mod-article-tile__title")
                # Be liberal with price selector – any .price__wrapper inside the card.
                price_el = card.select_one("span.price__wrapper")
                link_el = card.select_one("a.mod-article-tile__action[href]")

                if not (title_el and price_el):
                    continue

                title = title_el.get_text(strip=True)
                brand = brand_el.get_text(strip=True) if brand_el else ""

                name = title
                if brand and brand.lower() not in title.lower():
                    name = f"{title} {brand}"

                raw_price = price_el.get_text(strip=True).replace("\u00a0", " ")
                # Extract numeric part (handles things like "0.87**" or "0,87**")
                match = re.search(r"\d+(?:[.,]\d+)?", raw_price)
                if not match:
                    continue
                price_str = match.group(0).replace(",", ".")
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
                        url = "https://www.aldi.pt" + href

                products.append(
                    Product(
                        name=name,
                        price=price,
                        currency="EUR",
                        supermarket=self.supermarket_name,
                        url=url,
                    )
                )

            if debug:
                try:
                    with open("aldi_debug.txt", "w", encoding="utf-8") as f:
                        for p in products:
                            f.write(f"{p.name} | {p.price}\n")
                except OSError:
                    pass

            return self.sort_by_price(products)
        finally:
            await page.close()

