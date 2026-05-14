"""Tests for isolated voice_search module (simulation only).

Avoid real SERP API calls by monkeypatching execute_search.
"""
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.voice_search.router import router as voice_router
from app.voice_search import query_executor


def _fake_execute_search(query: str, intent: str, filters: dict):
    return [
        {"title": f"Fake offer for {query}", "price": 10.0, "link": "https://x", "platform": "fake", "rating": 4.5, "reviews": 123},
        {"title": f"Second fake {query}", "price": 12.0, "link": "https://y", "platform": "fake", "rating": 4.0, "reviews": 50},
    ]


app = FastAPI()
app.include_router(voice_router)
client = TestClient(app)


def test_simulate_basic(monkeypatch):
    monkeypatch.setattr(query_executor, "execute_search", _fake_execute_search)
    r = client.get("/voice/simulate", params={"transcript": "search wireless mouse"})
    assert r.status_code == 200
    data = r.json()
    assert data["intent"] == "search"
    assert data["offers"]
    assert data["best_offer"]["price"] == 10.0


def test_intent_compare(monkeypatch):
    monkeypatch.setattr(query_executor, "execute_search", _fake_execute_search)
    r = client.get("/voice/simulate", params={"transcript": "compare gaming laptop"})
    assert r.status_code == 200
    data = r.json()
    assert data["intent"] == "compare"
    assert data["query"] == "gaming laptop"
