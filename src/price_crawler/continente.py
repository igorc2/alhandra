from __future__ import annotations

from typing import List

from playwright.async_api import BrowserContext, Page, TimeoutError
from bs4 import BeautifulSoup

from .base import BaseCrawler
from .models import Product


class ContinenteCrawler(BaseCrawler):
    supermarket_name = "Continente"

    def __init__(self, context: BrowserContext) -> None:
        self._context = context

    async def search(self, query: str, limit: int = 10) -> List[Product]:
        page: Page = await self._context.new_page()
        try:
            # Continente search URL pattern – you can refine this as needed.
            search_url = f"https://www.continente.pt/pesquisa/?q={query}"
            await page.goto(search_url, wait_until="networkidle")

            # Handle cookie consent dialog if present by removing it from the DOM.
            # This avoids pointer-events interception when clicking "Ver mais produtos".
            await page.evaluate(
                """
() => {
  const dlg = document.getElementById('CybotCookiebotDialog');
  if (dlg) dlg.remove();
  const underlay = document.getElementById('CybotCookiebotDialogBodyUnderlay');
  if (underlay) underlay.remove();
}
"""
            )

            # Try to expand the list by clicking "Ver mais produtos" until no more
            # products are loaded or we reach a reasonable cap.
            # This relies on the button:
            # <button class="... search-view-more-products-button js-show-more-products">Ver mais produtos</button>
            max_clicks = 5
            for _ in range(max_clicks):
                try:
                    button = await page.wait_for_selector(
                        "button.search-view-more-products-button.js-show-more-products",
                        timeout=2000,
                    )
                except TimeoutError:
                    break

                if not await button.is_visible():
                    break

                try:
                    await button.click()
                except TimeoutError:
                    # If clicking fails (e.g. intercepted), stop trying to load more.
                    break
                # Give time for new products to load
                await page.wait_for_timeout(1500)

            html = await page.content()
            soup = BeautifulSoup(html, "html.parser")

            products: List[Product] = []

            # Each product is inside a div.product with a nested
            # .product-tile / .ct-pdp-link / .pwc-tile--price-primary.
            for card in soup.select("div.product")[:limit]:
                name_el = card.select_one("h2.pwc-tile--description")
                price_el = card.select_one("span.pwc-tile--price-primary")
                # Prefer the PDP link inside the name block; fall back to image link
                link_el = card.select_one("div.ct-pdp-link a[href]") or card.select_one(
                    "a.image-link[href]"
                )

                if not (name_el and price_el):
                    continue

                name = name_el.get_text(strip=True)
                raw_price = price_el.get_text(strip=True).replace("\u00a0", " ")

                # Very simple price parsing, expects formats like "1,23 €"
                # You can make this more robust later.
                price_str = (
                    raw_price.replace("€", "").replace("EUR", "").strip().replace(",", ".")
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
                        url = "https://www.continente.pt" + href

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

