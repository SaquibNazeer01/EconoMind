from __future__ import annotations

import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.cache import TTLCache
from app.clients.groq_client import GroqClient
from app.clients.serp_client import SerpClient
from app.clients.stability_client import StabilityClient
from app.config import get_settings
from app.schemas import (
    ChatRequest,
    ChatResponse,
    DealsResponse,
    ImageCardRequest,
    ImageCardResponse,
    ProductSearchRequest,
    ProductSearchResponse,
    ReviewAnalysisRequest,
    ReviewAnalysisResponse,
)
from app.services.chat_orchestrator import ChatOrchestrator
from app.services.deals_service import DealsService
from app.services.image_service import ImageService
from app.services.product_service import ProductService
from app.services.review_service import ReviewService

logging.basicConfig(level=logging.INFO)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient(timeout=30) as http_client:
        serp_client = SerpClient(settings, http_client)
        groq_client = GroqClient(settings, http_client)
        stability_client = StabilityClient(settings, http_client)

        product_service = ProductService(serp_client)
        review_service = ReviewService(serp_client, groq_client)
        deals_service = DealsService(serp_client)
        image_service = ImageService(stability_client)
        cache = TTLCache(ttl_seconds=600)
        orchestrator = ChatOrchestrator(
            product_service,
            review_service,
            deals_service,
            image_service,
            groq_client,
            cache,
        )

        app.state.services = {
            "product": product_service,
            "review": review_service,
            "deals": deals_service,
            "image": image_service,
            "chat": orchestrator,
        }
        yield


def _service(request: Request, name: str):
    return request.app.state.services[name]


def get_chat(request: Request) -> ChatOrchestrator:
    return _service(request, "chat")


def get_product_service(request: Request) -> ProductService:
    return _service(request, "product")


def get_review_service(request: Request) -> ReviewService:
    return _service(request, "review")


def get_deals_service(request: Request) -> DealsService:
    return _service(request, "deals")


def get_image_service(request: Request) -> ImageService:
    return _service(request, "image")


app = FastAPI(title="Shopping Assistant Chatbot", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(payload: ChatRequest, orchestrator: ChatOrchestrator = Depends(get_chat)):
    return await orchestrator.handle(payload)


@app.post("/api/product-search", response_model=ProductSearchResponse)
async def product_search(
    payload: ProductSearchRequest,
    service: ProductService = Depends(get_product_service),
):
    products = await service.search(payload.query, payload.filters)
    return ProductSearchResponse(
        products=products,
        sources=sorted({product.source for product in products}),
    )


@app.post("/api/reviews", response_model=ReviewAnalysisResponse)
async def review_analysis(
    payload: ReviewAnalysisRequest,
    service: ReviewService = Depends(get_review_service),
):
    insights = await service.analyze(payload.product_name)
    return ReviewAnalysisResponse(insights=insights, sources=["serpapi", "groq"])


@app.get("/api/deals", response_model=DealsResponse)
async def deals(service: DealsService = Depends(get_deals_service)):
    deals_list = await service.fetch()
    return DealsResponse(deals=deals_list, sources=sorted({deal.source for deal in deals_list}))


@app.post("/api/image-card", response_model=ImageCardResponse)
async def image_card(
    payload: ImageCardRequest,
    service: ImageService = Depends(get_image_service),
):
    card = await service.generate(payload.product_name, payload.price_text, payload.highlights)
    return ImageCardResponse(card=card)


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.backend_port, reload=True)
