from __future__ import annotations

import json
import re
from html import unescape
from typing import List
from urllib.parse import quote_plus

from playwright.async_api import BrowserContext, Page, TimeoutError
from bs4 import BeautifulSoup

from .base import BaseCrawler
from .models import Product


class AuchanCrawler(BaseCrawler):
    supermarket_name = "Auchan"

    def __init__(self, context: BrowserContext) -> None:
        self._context = context

    async def search(self, query: str, limit: int = 10) -> List[Product]:
        page: Page = await self._context.new_page()
        try:
            search_url = (
                "https://www.auchan.pt/pt/pesquisa?search-button=&q="
                f"{quote_plus(query)}&lang=null"
            )
            await page.goto(search_url, wait_until="networkidle")

            # Click "Ver mais produtos" to load more results
            max_clicks = 5
            for _ in range(max_clicks):
                try:
                    button = await page.wait_for_selector(
                        "a.auc-load-more__button, button.auc-load-more__button, "
                        "[class*='load-more'], a:has-text('Ver mais produtos')",
                        timeout=2000,
                    )
                except TimeoutError:
                    break
                if not button or not await button.is_visible():
                    break
                try:
                    await button.click()
                    await page.wait_for_timeout(800)
                except (TimeoutError, Exception):
                    break

            html = await page.content()
            soup = BeautifulSoup(html, "html.parser")

            products: List[Product] = []
            for tile in soup.select("div.auc-product-tile"):
                name = None
                price = None
                url = None

                # Prefer data-gtm for name and price (JSON)
                gtm = tile.get("data-gtm")
                if gtm:
                    try:
                        data = json.loads(unescape(gtm))
                        name = data.get("name") or data.get("item_name")
                        raw = data.get("price")
                        if raw is not None:
                            try:
                                price = float(str(raw).replace(",", "."))
                            except ValueError:
                                pass
                    except (json.JSONDecodeError, TypeError):
                        pass

                # Prefer data-urls for absolute product URL
                urls_attr = tile.get("data-urls")
                if urls_attr and not url:
                    try:
                        data = json.loads(unescape(urls_attr))
                        url = data.get("absoluteProductUrl") or data.get("productUrl")
                        if url and not url.startswith("http"):
                            url = "https://www.auchan.pt" + url
                    except (json.JSONDecodeError, TypeError):
                        pass

                # Fallback: name from link text
                if not name:
                    link = tile.select_one(".auc-product-tile__name a.link, .pdp-link a.link, .auc-product-tile__name a[href*='.html']")
                    if link:
                        name = link.get_text(strip=True)

                # Fallback: price from span.sales .value (content or text)
                if price is None:
                    price_el = tile.select_one(".auc-product-tile__prices span.sales span.value, .sales .value")
                    if price_el:
                        content = price_el.get("content")
                        if content:
                            try:
                                price = float(str(content).replace(",", "."))
                            except ValueError:
                                pass
                        if price is None:
                            raw = price_el.get_text(strip=True).replace("\u00a0", " ").replace("€", "").strip()
                            match = re.search(r"\d+[,.]?\d*", raw)
                            if match:
                                try:
                                    price = float(match.group(0).replace(",", "."))
                                except ValueError:
                                    pass

                # Fallback: URL from first product link
                if not url:
                    link = tile.select_one("a[href*='.html']")
                    if link and link.get("href"):
                        href = link["href"]
                        url = href if href.startswith("http") else "https://www.auchan.pt" + href

                if not name or price is None:
                    continue

                products.append(
                    Product(
                        name=name.strip(),
                        price=price,
                        currency="EUR",
                        supermarket=self.supermarket_name,
                        url=url,
                    )
                )

            return self.sort_by_price(products)[:limit]
        finally:
            await page.close()
