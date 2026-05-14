from __future__ import annotations

import time
from typing import Any, Dict, Tuple


class TTLCache:
    """Very small TTL cache to avoid duplicate upstream calls within a session."""

    def __init__(self, ttl_seconds: int = 300) -> None:
        self._ttl = ttl_seconds
        self._store: Dict[str, Tuple[float, Any]] = {}

    def get(self, key: str) -> Any | None:
        payload = self._store.get(key)
        if not payload:
            return None
        ts, value = payload
        if time.time() - ts > self._ttl:
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: Any) -> None:
        self._store[key] = (time.time(), value)

    def clear(self) -> None:
        self._store.clear()
