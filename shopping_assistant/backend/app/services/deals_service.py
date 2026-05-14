from __future__ import annotations

from datetime import datetime, timedelta
from typing import List

from app.clients.serp_client import SerpClient
from app.schemas import DealItem


DEAL_QUERIES = [
    "amazon india deals today",
    "flipkart offers today",
    "upcoming sale india",
    "prime day india dates",
]


class DealsService:
    """Aggregates deals and sale calendars from SERP queries."""

    def __init__(self, serp_client: SerpClient) -> None:
        self._serp = serp_client

    async def fetch(self) -> List[DealItem]:
        deals: List[DealItem] = []
        for query in DEAL_QUERIES:
            raw_items = await self._serp.fetch_deals(query)
            for item in raw_items:
                deals.append(
                    DealItem(
                        title=item.get("title", "Deal"),
                        link=item.get("link"),
                        source=item.get("source", "serpapi"),
                        description=item.get("snippet"),
                        expires_at=datetime.utcnow() + timedelta(days=2),
                    )
                )
            if len(deals) >= 6:
                break
        return deals[:6]
