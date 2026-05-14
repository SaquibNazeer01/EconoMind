from __future__ import annotations

from enum import Enum


class Intent(str, Enum):
    PRODUCT_SEARCH = "product_search"
    REVIEW_ANALYSIS = "review_analysis"
    DEAL_ALERTS = "deal_alerts"
    GENERAL_ADVICE = "general_advice"
    IMAGE_CARD = "image_card"


KEYWORD_MAP = {
    Intent.REVIEW_ANALYSIS: ["review", "pros", "cons", "complaints"],
    Intent.DEAL_ALERTS: ["deal", "offer", "sale", "big billion", "prime day"],
    Intent.IMAGE_CARD: ["image", "card", "visual"],
}


def detect_intent(message: str) -> Intent:
    lowered = message.lower()
    for intent, keywords in KEYWORD_MAP.items():
        if any(keyword in lowered for keyword in keywords):
            return intent
    return Intent.PRODUCT_SEARCH if any(term in lowered for term in ["buy", "best", "under", "compare"]) else Intent.GENERAL_ADVICE
