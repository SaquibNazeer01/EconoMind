from __future__ import annotations

import asyncio
from typing import List

from app.cache import TTLCache
from app.clients.groq_client import GroqClient
from app.schemas import (
    ChatRequest,
    ChatResponse,
    ImageCard,
    ProductSearchFilters,
    ProductSummary,
    ReviewInsight,
)
from app.services.deals_service import DealsService
from app.services.image_service import ImageService
from app.services.product_service import ProductService
from app.services.review_service import ReviewService
from app.utils.intent_classifier import Intent, detect_intent


class ChatOrchestrator:
    """Central brain that inspects user intent and fires specialist services."""

    def __init__(
        self,
        product_service: ProductService,
        review_service: ReviewService,
        deals_service: DealsService,
        image_service: ImageService,
        groq_client: GroqClient,
        cache: TTLCache,
    ) -> None:
        self._product_service = product_service
        self._review_service = review_service
        self._deals_service = deals_service
        self._image_service = image_service
        self._groq = groq_client
        self._cache = cache

    async def handle(self, payload: ChatRequest) -> ChatResponse:
        intent = detect_intent(payload.message)
        filters = ProductSearchFilters(
            budget=payload.budget,
            category=payload.category,
            preferred_brands=payload.preferred_brands,
        )

        # For general advice, only use Groq AI and skip product/deal/review search
        if intent == Intent.GENERAL_ADVICE:
            advice = await self._groq.general_advice(payload.message)
            return ChatResponse(
                assistant_message=advice,
                products=[],
                review_insights=None,
                deals=[],
                image_card=None,
                sources=[],
            )

        products_task = None
        review_task = None
        deals_task = None
        image_task = None

        if intent == Intent.PRODUCT_SEARCH:
            products_task = asyncio.create_task(self._run_cached_products(payload.message, filters))
        if intent == Intent.REVIEW_ANALYSIS or intent == Intent.PRODUCT_SEARCH:
            target_product = payload.category or payload.message
            review_task = asyncio.create_task(self._review_service.analyze(target_product))
        if intent == Intent.DEAL_ALERTS or intent == Intent.PRODUCT_SEARCH:
            deals_task = asyncio.create_task(self._run_cached_deals())

        products: List[ProductSummary] = await products_task if products_task else []
        review: ReviewInsight | None = await review_task if review_task else None
        deals = await deals_task if deals_task else []

        if payload.include_image_card and products:
            top_product = products[0]
            highlights = [
                f"Rating {top_product.rating or 'N/A'}",
                f"Reviews {top_product.reviews_count or 'N/A'}",
                payload.category or "Popular pick",
            ]
            image_task = asyncio.create_task(
                self._image_service.generate(top_product.title, top_product.price_text, highlights)
            )
        image_card: ImageCard | None = await image_task if image_task else None

        assistant_message = self._compose_answer(products, review, deals)
        if not assistant_message:
            assistant_message = await self._groq.general_advice(payload.message)

        sources = sorted({product.source for product in products})
        if deals:
            sources.extend(sorted({deal.source for deal in deals}))

        return ChatResponse(
            assistant_message=assistant_message,
            products=products,
            review_insights=review,
            deals=deals,
            image_card=image_card,
            sources=sources,
        )

    async def _run_cached_products(self, query: str, filters: ProductSearchFilters) -> List[ProductSummary]:
        key = f"products:{query}:{filters.budget}:{filters.category}:{','.join(filters.preferred_brands)}"
        cached = self._cache.get(key)
        if cached:
            return cached
        results = await self._product_service.search(query, filters)
        self._cache.set(key, results)
        return results

    async def _run_cached_deals(self):
        key = "deals"
        cached = self._cache.get(key)
        if cached:
            return cached
        deals = await self._deals_service.fetch()
        self._cache.set(key, deals)
        return deals

    @staticmethod
    def _compose_answer(
        products: List[ProductSummary], review: ReviewInsight | None, deals: list
    ) -> str:
        snippets: List[str] = []
        if products:
            lines = []
            for idx, product in enumerate(products[:3], start=1):
                rating = f"{product.rating:.1f}★" if product.rating else "No rating"
                reviews = f"{product.reviews_count:,} reviews" if product.reviews_count else "few reviews"
                lines.append(f"{idx}. {product.title} – {product.price_text} ({rating}, {reviews}).")
            snippets.append("Recommended picks:\n" + "\n".join(lines))
        if review:
            snippets.append(f"Review pulse: {review.summary} (Value score: {review.value_score}).")
            if review.pros:
                snippets.append("Pros: " + ", ".join(review.pros[:3]) + ".")
            if review.cons:
                snippets.append("Cons: " + ", ".join(review.cons[:2]) + ".")
        if deals:
            top_deal = deals[0]
            snippets.append(f"Deal to watch: {top_deal.title} – {top_deal.description or ''}")
        return " \n".join(snippets)
