from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(slots=True)
class Product:
    """
    Normalised product information across supermarkets.
    """

    name: str
    price: float
    currency: str
    supermarket: str
    unit: Optional[str] = None
    url: Optional[str] = None

