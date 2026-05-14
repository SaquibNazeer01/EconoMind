from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class ProductSearchFilters(BaseModel):
    budget: Optional[float] = Field(None, description="Upper budget bound in INR")
    category: Optional[str] = None
    preferred_brands: List[str] = Field(default_factory=list)
    compare_with: List[str] = Field(default_factory=list)


class ProductSummary(BaseModel):
    title: str
    price_text: str
    price_value: Optional[float] = None
    price_currency: str = "INR"
    rating: Optional[float] = None
    reviews_count: Optional[int] = None
    thumbnail: Optional[str] = None
    link: Optional[str] = None
    seller: Optional[str] = None
    source: str = "serpapi"


class DealItem(BaseModel):
    title: str
    link: Optional[str] = None
    source: str
    description: Optional[str] = None
    expires_at: Optional[datetime] = None


class ReviewInsight(BaseModel):
    summary: str
    pros: List[str] = Field(default_factory=list)
    cons: List[str] = Field(default_factory=list)
    complaints: List[str] = Field(default_factory=list)
    value_score: str = "—"

    @field_validator("value_score", mode="before")
    @classmethod
    def coerce_value_score(cls, value):
        if value is None:
            return "—"
        if isinstance(value, (int, float)):
            return str(value)
        text = str(value).strip()
        return text or "—"


class ImageCard(BaseModel):
    prompt: str
    image_base64: str
    attribution: str


class ChatRequest(BaseModel):
    message: str
    budget: Optional[float] = None
    category: Optional[str] = None
    preferred_brands: List[str] = Field(default_factory=list)
    include_image_card: bool = True


class ChatResponse(BaseModel):
    assistant_message: str
    products: List[ProductSummary] = Field(default_factory=list)
    review_insights: Optional[ReviewInsight] = None
    deals: List[DealItem] = Field(default_factory=list)
    image_card: Optional[ImageCard] = None
    sources: List[str] = Field(default_factory=list)


class ProductSearchRequest(BaseModel):
    query: str
    filters: ProductSearchFilters = Field(default_factory=ProductSearchFilters)


class ProductSearchResponse(BaseModel):
    products: List[ProductSummary]
    sources: List[str]


class ReviewAnalysisRequest(BaseModel):
    product_name: str
    asin: Optional[str] = None


class ReviewAnalysisResponse(BaseModel):
    insights: ReviewInsight
    sources: List[str]


class DealsResponse(BaseModel):
    deals: List[DealItem]
    sources: List[str]


class ImageCardRequest(BaseModel):
    product_name: str
    price_text: Optional[str] = None
    highlights: List[str] = Field(default_factory=list)


class ImageCardResponse(BaseModel):
    card: ImageCard
