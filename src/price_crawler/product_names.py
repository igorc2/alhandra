"""
Normalize product names from different stores so the same product is grouped
(e.g. "LEITE AGROS UHT MEIO GORDO 1L" and "Leite UHT Meio Gordo Agros").
"""
from __future__ import annotations

import re
from typing import Iterable, Set

# Known brands (lowercase) – move from beginning to end for consistent grouping.
# Extend this set as needed for your product categories. You can also pass
# extra brands per product in products.json via the "brands" key.
BRANDS: Set[str] = frozenset({
    "agros", "aldi", "auchan", "cacaolat", "gresso", "lactogal", "matinal",
    "mimosa", "milhafre", "nova açores", "parmalat", "prado verde", "president",
    "regilait", "terra nostra", "vigor", "polegar", "origens bio", "nature",
    "g.", "milsani",
})

# Remove capacity/quantity tokens: 1L, 200ml, 6x1L, 4x200ml, etc.
_QUANTITY_RE = re.compile(
    r"\b\d+x?\d*\s*(?:ml|lt|l|kg|g|cl|un)\b",
    re.IGNORECASE,
)
# Collapse multiple spaces
_SPACES_RE = re.compile(r"\s+")


def normalize_product_name(
    name: str,
    extra_brands: Iterable[str] | None = None,
) -> str:
    """
    Return a canonical form of the product name for grouping across stores.
    - Lowercase, replace hyphens with spaces
    - Remove quantity/capacity (e.g. 1L, 6x1L, 200ml)
    - Move known brand from beginning to end (e.g. "leite agros meio gordo" -> "leite meio gordo agros")

    extra_brands: optional list of brands (e.g. from products.json "brands" key) to also treat as brand.
    """
    if not name or not name.strip():
        return ""
    s = name.strip().lower().replace("-", " ")
    s = _QUANTITY_RE.sub(" ", s)
    s = _SPACES_RE.sub(" ", s).strip()
    words = s.split()
    if not words:
        return ""

    brands = BRANDS
    if extra_brands:
        brands = BRANDS | {b.strip().lower() for b in extra_brands if b and str(b).strip()}

    # If a known brand appears near the start (e.g. "leite agros uht ..."), move it to the end
    brand_at_start: str | None = None
    # Check two-word brands first (e.g. "nova açores", "prado verde")
    for i in range(len(words) - 1):
        two = f"{words[i]} {words[i + 1]}"
        if two in brands:
            brand_at_start = two
            words = words[:i] + words[i + 2 :]
            break
    if brand_at_start is None:
        for i, w in enumerate(words):
            if w in brands:
                brand_at_start = w
                words = words[:i] + words[i + 1 :]
                break
    if brand_at_start:
        words.append(brand_at_start)

    return _SPACES_RE.sub(" ", " ".join(words)).strip()


def display_name(normalized: str) -> str:
    """Format normalized name for display (e.g. title case, keep UHT as-is)."""
    if not normalized:
        return ""
    # Title case but keep known acronyms uppercase
    parts = normalized.split()
    result = []
    for p in parts:
        if p.upper() in ("uht", "bio", "sl", "pt"):
            result.append(p.upper())
        else:
            result.append(p.capitalize())
    return " ".join(result)
