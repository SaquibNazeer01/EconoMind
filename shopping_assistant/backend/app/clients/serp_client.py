from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

import httpx

from app.config import Settings

LOGGER = logging.getLogger(__name__)


class SerpClient:
    """Thin wrapper around the SERP API HTTP endpoints."""

    def __init__(self, settings: Settings, http_client: httpx.AsyncClient) -> None:
        self._settings = settings
        self._http = http_client

    async def _get(self, params: Dict[str, Any]) -> Dict[str, Any] | None:
        if self._settings.serp_force_mock:
            LOGGER.info("SERP mock mode enabled via env. Skipping HTTP call.")
            return None

        api_key = self._settings.serpapi_key
        if not api_key:
            LOGGER.warning("SERP API key missing. Falling back to mock data.")
            return None
        payload = params | {"api_key": api_key}
        try:
            response = await self._http.get(self._settings.serp_api_base, params=payload)
            response.raise_for_status()
            return response.json()
        except Exception as exc:  # pragma: no cover - network errors are runtime concerns
            LOGGER.error("SERP API request failed: %s", exc)
            return None

    async def search_products(self, query: str, store: Optional[str] = None) -> List[Dict[str, Any]]:
        params = {
            "engine": "google_shopping",
            "q": query,
            "gl": "in",
            "hl": "en",
            "num": 12,
        }
        if store:
            params["store"] = store
        data = await self._get(params)
        if not data:
            return MOCK_PRODUCTS
        shopping_items = data.get("shopping_results") or []
        structured = [_normalize_shopping_result(item, store) for item in shopping_items]

        if not structured:
            organic_items = data.get("organic_results") or []
            structured = [_normalize_organic_result(item, store) for item in organic_items if item]

        structured = [item for item in structured if item]
        return structured or MOCK_PRODUCTS

    async def search_reviews(self, product_name: str) -> List[str]:
        params = {
            "engine": "google",
            "q": f"{product_name} user reviews india",
            "hl": "en",
            "gl": "in",
        }
        data = await self._get(params)
        if not data:
            return MOCK_REVIEWS
        reviews: List[str] = []
        for result in data.get("organic_results", []):
            snippet = result.get("snippet") or result.get("rich_snippet") or ""
            if snippet:
                reviews.append(snippet)
        return reviews[:6] or MOCK_REVIEWS

    async def fetch_deals(self, query: str) -> List[Dict[str, Any]]:
        params = {"engine": "google", "q": query, "hl": "en", "gl": "in"}
        data = await self._get(params)
        if not data:
            return MOCK_DEALS
        deals: List[Dict[str, Any]] = []
        for result in data.get("news_results", []) + data.get("organic_results", []):
            deals.append(
                {
                    "title": result.get("title"),
                    "link": result.get("link"),
                    "source": result.get("source") or "serpapi",
                    "snippet": result.get("snippet"),
                }
            )
        return deals or MOCK_DEALS


PRICE_PATTERN = re.compile(r"₹\s?[0-9,.]+")


def _normalize_shopping_result(item: Dict[str, Any], fallback_store: Optional[str]) -> Optional[Dict[str, Any]]:
    if not item:
        return None
    price_text = item.get("price") or _format_price(item.get("extracted_price"), item.get("currency"))
    return {
        "title": item.get("title") or "Untitled product",
        "price": price_text,
        "rating": item.get("rating") or item.get("product_rating"),
        "reviews": _parse_reviews(item.get("reviews") or item.get("rating_count")),
        "thumbnail": item.get("thumbnail") or item.get("image") or item.get("thumbnail_url"),
        "link": item.get("product_link") or item.get("link"),
        "source": item.get("source") or item.get("store") or fallback_store or "serpapi",
        "seller": item.get("merchant") or item.get("seller"),
    }


def _normalize_organic_result(item: Dict[str, Any], fallback_store: Optional[str]) -> Optional[Dict[str, Any]]:
    snippet = item.get("snippet") or ""
    price_text = item.get("price") or _extract_price_from_text(snippet)
    if not price_text:
        return None
    return {
        "title": item.get("title") or "Untitled product",
        "price": price_text,
        "rating": item.get("rating"),
        "reviews": _parse_reviews(item.get("reviews")),
        "thumbnail": item.get("thumbnail"),
        "link": item.get("link"),
        "source": item.get("source") or fallback_store or "serpapi",
        "seller": item.get("merchant") or item.get("seller"),
    }


def _format_price(value: Any, currency: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        prefix = "₹" if (currency or "INR") == "INR" else f"{currency} "
        return f"{prefix}{value:,.0f}"
    return str(value)


def _parse_reviews(value: Any) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    digits = re.sub(r"[^0-9]", "", str(value))
    return int(digits) if digits else None


def _extract_price_from_text(text: str) -> Optional[str]:
    if not text:
        return None
    match = PRICE_PATTERN.search(text)
    return match.group(0) if match else None


MOCK_PRODUCTS = [
    {
        "title": "HP 15s Ryzen 5 Budget Laptop",
        "price": "₹49,990",
        "rating": 4.3,
        "reviews": 1260,
        "thumbnail": "https://images-cdn.example/hp15s.jpg",
        "link": "https://www.amazon.in/dp/samplehp15s",
        "source": "amazon.in",
        "seller": "HP India",
    },
    {
        "title": "Acer Aspire Lite 12th Gen i5",
        "price": "₹45,999",
        "rating": 4.2,
        "reviews": 980,
        "thumbnail": "https://images-cdn.example/aspirelite.jpg",
        "link": "https://www.flipkart.com/sample-acer",
        "source": "flipkart.com",
        "seller": "RetailNet",
    },
]

MOCK_REVIEWS = [
    "Battery easily lasts 6+ hours for office work.",
    "Keyboard flex is minimal and the trackpad feels premium.",
    "Display is bright enough for indoor use but glossy outdoors.",
]

MOCK_DEALS = [
    {
        "title": "Amazon India – Laptop Carnival under ₹50,000",
        "link": "https://www.amazon.in/deal/laptop-carnival",
        "source": "amazon.in",
        "snippet": "Save up to 35% on Ryzen 5 and i5 laptops.",
    },
    {
        "title": "Flipkart Big Saving Days – Budget Electronics",
        "link": "https://www.flipkart.com/big-saving-days",
        "source": "flipkart.com",
        "snippet": "Bank offers plus exchange bonus on wearables.",
    },
]
