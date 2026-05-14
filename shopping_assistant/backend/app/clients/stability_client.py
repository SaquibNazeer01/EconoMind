from __future__ import annotations

import base64
import logging
from typing import Any, Dict, List

import httpx

from app.config import Settings

LOGGER = logging.getLogger(__name__)


class StabilityClient:
    """Generates simple product-card visuals via Stability API or fallback pixels."""

    def __init__(self, settings: Settings, http_client: httpx.AsyncClient) -> None:
        self._settings = settings
        self._http = http_client

    async def generate_card(self, product_name: str, price_text: str | None, highlights: List[str]) -> Dict[str, Any]:
        prompt = self._build_prompt(product_name, price_text, highlights)
        api_key = self._settings.stability_api_key
        if not api_key:
            LOGGER.warning("Stability key missing. Returning placeholder image.")
            return {
                "image_base64": PLACEHOLDER_BASE64,
                "prompt": prompt,
                "attribution": "Placeholder render (no Stability API key)",
            }
        url = f"{self._settings.stability_api_base}/stable-image/generate/sd3"
        headers = {"Authorization": f"Bearer {api_key}"}
        files = {
            "prompt": (None, prompt),
            "output_format": (None, "png"),
            "aspect_ratio": (None, "3:4"),
        }
        try:
            response = await self._http.post(url, headers=headers, files=files, timeout=60)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "")
            if "application/json" in content_type:
                data = response.json()
                image_b64 = data.get("artifacts", [{}])[0].get("base64", PLACEHOLDER_BASE64)
            else:
                image_b64 = base64.b64encode(response.content).decode()
            return {
                "image_base64": image_b64,
                "prompt": prompt,
                "attribution": "Image generated with Stability AI",
            }
        except httpx.HTTPError as exc:  # pragma: no cover
            LOGGER.error("Stability request failed: %s", exc)
            return {
                "image_base64": PLACEHOLDER_BASE64,
                "prompt": prompt,
                "attribution": "Fallback render after Stability error",
            }

    @staticmethod
    def _build_prompt(product_name: str, price_text: str | None, highlights: List[str]) -> str:
        hints = ", ".join(highlights[:3]) if highlights else "Clean typography"
        return (
            f"Design a modern Indian e-commerce product card for {product_name}."
            f" Show INR pricing {price_text or ''} and icons for {hints}."
            " Pastel gradient background, soft shadows, studio lighting."
        )


# Tiny transparent PNG used as placeholder when no key is supplied
PLACEHOLDER_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/5+hHgAHggJ/P3Ad8QAAAABJRU5ErkJggg=="
)
