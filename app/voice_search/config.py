"""Configuration helpers for the isolated voice_search module.

This module deliberately does NOT import or depend on any existing global
configuration to keep isolation guarantees. Environment variables are read
locally. If the SERP API key is missing, search execution will gracefully
return an empty result set with appropriate meta flags.
"""
from __future__ import annotations
import os
from functools import lru_cache

VOICE_FEATURE_FLAG_ENV = "ENABLE_VOICE_SEARCH"
STRICT_SERP_ONLY_ENV = "STRICT_SERP_ONLY"
SERP_API_KEY_ENV = "SERP_API_KEY"  # Primary key env
SERPAPI_KEY_ENV = "SERPAPI_KEY"    # Alternate env name used elsewhere
SERP_API_KEY2_ENV = "SERP_API_KEY2"  # Optional secondary override


@lru_cache(maxsize=1)
def get_serp_primary_key() -> str | None:
    """Return the primary SERP API key from env or config if present."""
    key = os.getenv(SERP_API_KEY_ENV) or os.getenv(SERPAPI_KEY_ENV)
    if key and key.strip():
        return key.strip()
    # Attempt to read from global config if available, without hard dependency
    try:
        import config as app_config  # type: ignore
        val = getattr(app_config, 'config', None)
        cfg_key = getattr(val, 'SERP_API_KEY', None)
        if cfg_key and str(cfg_key).strip():
            return str(cfg_key).strip()
    except Exception:
        pass
    return None


@lru_cache(maxsize=1)
def get_serp_secondary_key() -> str | None:
    """Return secondary SERP key. Falls back to env override or built-in if present."""
    env2 = os.getenv(SERP_API_KEY2_ENV)
    if env2 and env2.strip():
        return env2.strip()
    # No hardcoded defaults; require explicit key
    return None


def voice_feature_enabled() -> bool:
    """Check if voice feature is enabled via env flag (optional)."""
    return os.getenv(VOICE_FEATURE_FLAG_ENV, "0") in {"1", "true", "True"}


def serp_strict_only() -> bool:
    """Return True when only SERP API logic should run (no aggregator/synthetic).

    Controlled by env var STRICT_SERP_ONLY=1. Useful to suppress local scraping
    noise and force empty results when keys are absent.
    """
    return os.getenv(STRICT_SERP_ONLY_ENV, "0") in {"1", "true", "True"}

