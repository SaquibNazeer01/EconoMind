# Voice Search Module (Isolated)

This directory (`app/voice_search/`) contains an optional, fully isolated voice-based product search feature. It does **not** modify or depend on existing search code paths. To activate, import and include the router in your FastAPI app:

```python
from app.voice_search.router import router as voice_router
app.include_router(voice_router)
```

## Components

* `config.py`: Module-local configuration (SERP key, feature flag).
* `asr_adapter.py`: Pluggable speech-to-text providers (stub only for now).
* `command_parser.py`: Heuristic transcript → intent parsing.
* `query_executor.py`: SERP API (Google Shopping) querying & normalization.
* `response_formatter.py`: Shapes output & selects best offer.
* `events.py`: Inserts `UserEvent` rows (swallowing failures).
* `router.py`: FastAPI endpoints for audio and simulation.

## Endpoints

* `POST /voice/capture`: Upload audio (multipart/form-data) → transcribe → search.
* `GET /voice/simulate?transcript=...`: Bypass audio; quick testing.
* `POST /voice/intent`: Debug intent parsing only.

## Activation

Set environment variable `ENABLE_VOICE_SEARCH=1` and include the router. If omitted, feature remains dormant and the rest of the app is unaffected.

## Testing (Simulated)

After including the router, test locally (mounted in main app):

```bash
curl "http://localhost:8000/voice/simulate?transcript=compare%20gaming%20laptop"
```

## Isolation Guarantee

No existing files were modified. All logic resides strictly in `app/voice_search/` and can be removed without side effects.

## Run Standalone (No Main-App Changes)

You can run a separate API exposing only the voice endpoints:

```cmd
SET ENABLE_VOICE_SEARCH=1
SET SERP_API_KEY=YOUR_PRIMARY_KEY
REM Optional: override secondary key used first by alpha
REM SET SERP_API_KEY2=YOUR_SECONDARY_KEY
python -m uvicorn app.voice_search.standalone:app --reload --port 8001
```

Then test:

```cmd
curl "http://localhost:8001/voice/simulate?transcript=cheapest%20wireless%20mouse"
```

Open the in-browser demo recorder:

```cmd
start http://localhost:8001/voice/demo
```

