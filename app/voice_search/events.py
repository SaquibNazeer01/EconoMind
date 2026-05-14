"""Event logging for voice searches.

Writes UserEvent rows in isolation. Failures are swallowed to avoid impacting
the search request lifecycle.
"""
from __future__ import annotations
from typing import Dict, Any, Optional
import json
from sqlalchemy.orm import Session

try:
    from app.database import SessionLocal  # type: ignore
    from app.models import UserEvent  # type: ignore
except Exception:  # pragma: no cover - if models unavailable
    SessionLocal = None  # type: ignore
    UserEvent = None  # type: ignore


def log_voice_search(payload: Dict[str, Any], user_id: Optional[int] = None) -> None:
    if SessionLocal is None or UserEvent is None:
        return
    session: Session = SessionLocal()
    try:
        event = UserEvent(
            user_id=user_id or 0,
            event_type="voice_product_search",
            source="voice-module",
            query=payload.get("query"),
            payload=json.dumps({
                "intent": payload.get("intent"),
                "offers_count": len(payload.get("offers") or []),
                "best_offer_title": (payload.get("best_offer") or {}).get("title"),
            }),
        )
        session.add(event)
        session.commit()
    except Exception:
        session.rollback()
    finally:
        session.close()

