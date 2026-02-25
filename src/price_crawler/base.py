from __future__ import annotations

import abc
from typing import Iterable, List

from .models import Product


class BaseCrawler(abc.ABC):
    """
    Base interface for supermarket crawlers.
    """

    supermarket_name: str

    @abc.abstractmethod
    async def search(self, query: str, limit: int = 10) -> List[Product]:
        """
        Search for products matching the query and return a list of normalised products.
        """

    @staticmethod
    def sort_by_price(products: Iterable[Product]) -> List[Product]:
        return sorted(products, key=lambda p: p.price)

