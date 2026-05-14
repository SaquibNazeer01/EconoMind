"""FastAPI router exposing isolated voice search endpoints."""
from __future__ import annotations
from fastapi import APIRouter, UploadFile, File, HTTPException, Form, Query
from .asr_adapter import get_default_asr
from .command_parser import parse_transcript
from .query_executor import execute_search, SERP_ENDPOINT
from .response_formatter import format_response
from .events import log_voice_search
from .config import voice_feature_enabled, serp_strict_only, get_serp_primary_key, get_serp_secondary_key

router = APIRouter(prefix="/voice", tags=["voice-search"])

@router.get("/health")
async def health():
    return {"status": "ok"}

@router.get("/config")
async def config_info():
    has_key = bool((get_serp_primary_key() or get_serp_secondary_key()))
    return {
        "voice_feature_enabled": voice_feature_enabled(),
        "strict_serp_only": serp_strict_only(),
        "serp_api_key_present": has_key,
    }

@router.post("/capture")
async def capture(audio: UploadFile = File(...), transcript: str | None = Form(None), language: str = Form("en"), debug: int | None = Query(None)):
    if not voice_feature_enabled():
        raise HTTPException(status_code=403, detail="Voice search disabled")
    audio_bytes = await audio.read()
    if len(audio_bytes) > 5_000_000:  # 5 MB safety limit
        raise HTTPException(status_code=413, detail="Audio file too large")
    # Allow client-provided transcript to bypass ASR when desired
    text = (transcript or "").strip()
    if not text:
        asr = get_default_asr()
        text = asr.transcribe(audio_bytes, language=language)
    intent = parse_transcript(text)
    offers = execute_search(intent.query, intent.intent, intent.filters, debug=bool(debug))
    response = format_response(text, intent.intent, intent.query, offers)
    if debug:
        response.setdefault("debug", {})
        response["debug"]["offers_count"] = len(offers)
        response["debug"]["serp_key_used"] = any(o.get("_meta", {}).get("source") == "serp" for o in offers)
        response["debug"]["fallback_used"] = any(o.get("_meta", {}).get("fallback_used") for o in offers)
        # Count sources
        src_counts = {}
        for o in offers:
            src = o.get("_meta", {}).get("source") or "unknown"
            src_counts[src] = src_counts.get(src, 0) + 1
        response["debug"]["source_counts"] = src_counts
    log_voice_search(response)
    return response

@router.get("/simulate")
async def simulate(transcript: str, debug: int | None = Query(None)):
    intent = parse_transcript(transcript)
    offers = execute_search(intent.query, intent.intent, intent.filters, debug=bool(debug))
    response = format_response(transcript, intent.intent, intent.query, offers)
    if debug:
        response.setdefault("debug", {})
        response["debug"]["offers_count"] = len(offers)
        response["debug"]["serp_key_used"] = any(o.get("_meta", {}).get("source") == "serp" for o in offers)
        response["debug"]["fallback_used"] = any(o.get("_meta", {}).get("fallback_used") for o in offers)
        src_counts = {}
        for o in offers:
            src = o.get("_meta", {}).get("source") or "unknown"
            src_counts[src] = src_counts.get(src, 0) + 1
        response["debug"]["source_counts"] = src_counts
        # If no offers in strict SERP mode but a key is present, probe SerpAPI to diagnose
        has_key = bool((get_serp_primary_key() or get_serp_secondary_key()))
        if len(offers) == 0 and serp_strict_only() and has_key:
            try:
                import requests
                key = get_serp_primary_key() or get_serp_secondary_key()
                params = {
                    'engine': 'google_shopping', 'q': intent.query, 'api_key': key,
                    'gl': 'in', 'hl': 'en', 'google_domain': 'google.co.in', 'location': 'India', 'num': 5,
                }
                resp = requests.get(SERP_ENDPOINT, params=params, timeout=8.0, headers={'User-Agent': 'Mozilla/5.0 (EconoMind Voice bot)'} )
                probe = { 'status_code': resp.status_code }
                try:
                    j = resp.json()
                    probe['error'] = j.get('error')
                    probe['shopping_results_count'] = len(j.get('shopping_results') or [])
                except Exception:
                    probe['error'] = 'non-json-response'
                response["debug"]["serp_probe"] = probe
            except Exception as e:
                response["debug"]["serp_probe_error"] = str(e)
    log_voice_search(response)
    return response

@router.post("/intent")
async def debug_intent(transcript: str):
    intent = parse_transcript(transcript)
    return {"intent": intent.intent, "query": intent.query, "filters": intent.filters}
