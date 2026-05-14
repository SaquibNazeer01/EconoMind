"""Convert transcribed text into a structured intent.

Heuristic, stateless parser—kept deliberately simple and isolated. More
advanced NLP can be added without impacting existing project files.
"""
from __future__ import annotations
from dataclasses import dataclass
import re


INTENT_KEYWORDS = {
    "compare": "compare",
    "cheapest": "cheapest",
    "cheap": "cheapest",
    "deals": "deals",
    "deal": "deals",
}

STOP_WORDS = {
    "find", "search", "searching", "show", "show me", "me", "for", "the", "a", "an", "please"}


@dataclass
class VoiceIntent:
    raw: str
    intent: str  # 'search' | 'compare' | 'cheapest' | 'deals'
    query: str
    filters: dict


def _detect_intent(text: str) -> str:
    lowered = text.lower()
    for kw, intent in INTENT_KEYWORDS.items():
        if kw in lowered:
            return intent
    return "search"


def _extract_query(text: str) -> str:
    # Remove intent keywords and stop words; keep product descriptive terms
    lowered = text.lower()
    for kw in INTENT_KEYWORDS.keys():
        lowered = lowered.replace(kw, " ")
    # Simplify
    lowered = re.sub(r"[^a-z0-9\s]", " ", lowered)
    tokens = [t for t in lowered.split() if t and t not in STOP_WORDS]
    return " ".join(tokens).strip()


def parse_transcript(transcript: str) -> VoiceIntent:
    cleaned = (transcript or "").strip()
    intent = _detect_intent(cleaned)
    query = _extract_query(cleaned)
    # Basic derived filters (extendable): if 'cheapest' intent -> sort ascending
    filters = {"sort": "price_asc" if intent == "cheapest" else None}
    return VoiceIntent(raw=cleaned, intent=intent, query=query, filters=filters)

