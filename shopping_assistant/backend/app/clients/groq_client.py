from __future__ import annotations

import json
import logging
from typing import Any, Dict

import httpx

from app.config import Settings

LOGGER = logging.getLogger(__name__)


class GroqClient:
    """Client for Groq's Llama 3.x chat completion endpoint."""

    def __init__(self, settings: Settings, http_client: httpx.AsyncClient) -> None:
        self._settings = settings
        self._http = http_client

    async def _post(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any] | None:
        if self._settings.groq_force_mock:
            LOGGER.info("Groq mock mode enabled via env. Skipping HTTP call.")
            return None

        api_key = self._settings.groq_api_key
        if not api_key:
            LOGGER.warning("Groq API key missing. Falling back to heuristic summary.")
            return None
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        url = f"{self._settings.groq_api_base}/{path}".rstrip("/")
        try:
            response = await self._http.post(url, headers=headers, json=payload)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as exc:  # pragma: no cover
            body = exc.response.text
            LOGGER.error("Groq API request failed: %s | body=%s", exc, body)
            return None
        except Exception as exc:  # pragma: no cover
            LOGGER.error("Groq API request failed: %s", exc)
            return None

    async def summarize_reviews(self, product_name: str, reviews: list[str]) -> Dict[str, Any]:
        prompt = (
            "Summarize the following Indian e-commerce product reviews. "
            "Return JSON with keys summary, pros, cons, complaints, value_score.\n"
            f"Product: {product_name}. Reviews: {json.dumps(reviews[:8], ensure_ascii=False)}"
        )
        payload = {
            "model": self._settings.groq_model,
            "temperature": 0.3,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": "You are a concise Indian shopping expert."
                    " Provide evidence-backed product advice.",
                },
                {"role": "user", "content": prompt},
            ],
        }
        data = await self._post("chat/completions", payload)
        if not data:
            return DEFAULT_REVIEW
        try:
            content = data["choices"][0]["message"]["content"]
            structured = json.loads(content)
            return {
                "summary": structured.get("summary") or DEFAULT_REVIEW["summary"],
                "pros": structured.get("pros") or DEFAULT_REVIEW["pros"],
                "cons": structured.get("cons") or DEFAULT_REVIEW["cons"],
                "complaints": structured.get("complaints") or DEFAULT_REVIEW["complaints"],
                "value_score": structured.get("value_score") or DEFAULT_REVIEW["value_score"],
            }
        except (KeyError, ValueError, json.JSONDecodeError):
            LOGGER.warning("Failed to parse Groq response; using defaults.")
            return DEFAULT_REVIEW

    async def general_advice(self, message: str) -> str:
        prompt = (
            "You are a personal Indian shopping assistant. Recommend brands, budgets,"
            " and rationale in 3-5 sentences."
        )
        payload = {
            "model": self._settings.groq_model,
            "temperature": 0.6,
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": message},
            ],
        }
        data = await self._post("chat/completions", payload)
        if not data:
            return DEFAULT_GENERAL_ADVICE
        try:
            return data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError):
            return DEFAULT_GENERAL_ADVICE


DEFAULT_REVIEW = {
    "summary": "Solid day-to-day performance with reliable battery life.",
    "pros": ["Smooth multitasking", "Bright 15.6\" display", "Fast NVMe storage"],
    "cons": ["Speakers are average", "Ships with pre-installed bloat"],
    "complaints": ["Wish the webcam was sharper"],
    "value_score": "8.4/10 – Worth buying if priced under ₹50K.",
}

DEFAULT_GENERAL_ADVICE = (
    "Look at offerings from Samsung, OnePlus, and boAt this season."
    " Pair them with bank offers from Amazon/Flipkart to stay under budget."
)
