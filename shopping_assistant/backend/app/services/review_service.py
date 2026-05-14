from __future__ import annotations

from typing import List

from app.clients.groq_client import GroqClient
from app.clients.serp_client import SerpClient
from app.schemas import ReviewInsight


class ReviewService:
    """Fetches user opinions and synthesizes them via Groq."""

    def __init__(self, serp_client: SerpClient, groq_client: GroqClient) -> None:
        self._serp = serp_client
        self._groq = groq_client

    async def analyze(self, product_name: str) -> ReviewInsight:
        raw_reviews: List[str] = await self._serp.search_reviews(product_name)
        structured = await self._groq.summarize_reviews(product_name, raw_reviews)
        return ReviewInsight(**structured)
