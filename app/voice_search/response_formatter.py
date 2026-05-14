"""Format voice search response.

Best offer selection: lowest price with non-null price else first.
"""
from __future__ import annotations
from typing import List, Dict, Any
from .config import get_serp_primary_key, get_serp_secondary_key


def select_best_offer(offers: List[Dict[str, Any]]) -> Dict[str, Any] | None:
    if not offers:
        return None
    priced = [o for o in offers if o.get("price") is not None]
    if priced:
        return min(priced, key=lambda o: o["price"])
    return offers[0]


def format_response(transcript: str, intent: str, query: str, offers: List[Dict[str, Any]]):
    serp_key_present = bool(get_serp_primary_key() or get_serp_secondary_key())
    return {
        "transcript": transcript,
        "intent": intent,
        "query": query,
        "offers": offers,
        "best_offer": select_best_offer(offers),
        "meta": {
            "offers_count": len(offers),
            "serp_api_key_present": serp_key_present,
        },
    }

