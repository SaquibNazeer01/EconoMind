"""Lightweight ai_services package exports.

Avoid importing heavy ML dependencies (sklearn/lime/shap) at package import
time to keep FastAPI startup fast and resilient when optional packages are
missing. Import those modules lazily where they are actually needed.
"""

from .nlp_processor import nlp_processor  # lightweight util used across app

__all__ = ["nlp_processor"]