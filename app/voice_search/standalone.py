"""Standalone FastAPI app to expose only the voice router.

Run without touching the main application:

  python -m uvicorn app.voice_search.standalone:app --reload --port 8001

This keeps the feature completely isolated.
"""
from __future__ import annotations
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, RedirectResponse
from pathlib import Path
from .router import router as voice_router

app = FastAPI(title="Voice Search API (Isolated)")
app.include_router(voice_router)

# Serve demo UI to try voice search without touching main app (path-safe)
_BASE = Path(__file__).parent
app.mount("/voice/static", StaticFiles(directory=str(_BASE / "static")), name="voice-static")

@app.get("/voice/demo", response_class=HTMLResponse)
def voice_demo():
  try:
    html_path = _BASE / "static" / "demo.html"
    return HTMLResponse(html_path.read_text(encoding="utf-8"))
  except Exception:
    return HTMLResponse("<h1>Voice Demo</h1><p>Demo file missing.</p>")

@app.get("/")
def root_redirect():
  # Friendly landing page: redirect to demo or offer health link
  return RedirectResponse(url="/voice/demo")
