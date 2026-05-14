from __future__ import annotations

from typing import List

from app.clients.stability_client import StabilityClient
from app.schemas import ImageCard


class ImageService:
    """Requests branded visuals for highlighted products."""

    def __init__(self, stability_client: StabilityClient) -> None:
        self._stability = stability_client

    async def generate(self, product_name: str, price_text: str | None, highlights: List[str]) -> ImageCard:
        data = await self._stability.generate_card(product_name, price_text, highlights)
        return ImageCard(**data)
