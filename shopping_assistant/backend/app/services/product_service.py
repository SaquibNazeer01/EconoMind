from __future__ import annotations

import re
from typing import List

from app.clients.serp_client import SerpClient
from app.schemas import ProductSearchFilters, ProductSummary


class ProductService:
    """Handles product aggregation from multiple Indian marketplaces."""

    def __init__(self, serp_client: SerpClient) -> None:
        self._serp = serp_client
        self._stores = ["amazon.in", "flipkart.com", "myntra.com", "ajio.com"]

    async def search(self, query: str, filters: ProductSearchFilters) -> List[ProductSummary]:
        enriched_query = query
        if filters.budget:
            enriched_query += f" under {int(filters.budget)}"
        if filters.category:
            enriched_query = f"{filters.category} {enriched_query}"
        if filters.preferred_brands:
            brands = " or ".join(filters.preferred_brands[:3])
            enriched_query += f" {brands}"

        collected: List[ProductSummary] = []
        for store in self._stores:
            raw_items = await self._serp.search_products(enriched_query, store=store)
            for item in raw_items:
                collected.append(
                    ProductSummary(
                        title=item.get("title", "Unknown product"),
                        price_text=item.get("price") or "Price unavailable",
                        price_value=_extract_price(item.get("price")),
                        rating=_safe_float(item.get("rating")),
                        reviews_count=_safe_int(item.get("reviews")),
                        thumbnail=item.get("thumbnail"),
                        link=item.get("link"),
                        seller=item.get("seller"),
                        source=item.get("source", store),
                    )
                )
            if len(collected) >= 8:
                break
        return collected[:8]


_PRICE_PATTERN = re.compile(r"([0-9,.]+)")


def _extract_price(price_text: str | None) -> float | None:
    if not price_text:
        return None
    match = _PRICE_PATTERN.search(price_text.replace(",", ""))
    if not match:
        return None
    try:
        return float(match.group(1))
    except ValueError:
        return None


def _safe_float(value: object) -> float | None:
    try:
        if value is None:
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _safe_int(value: object) -> int | None:
    try:
        if value is None:
            return None
        return int(value)
    except (TypeError, ValueError):
        return None
