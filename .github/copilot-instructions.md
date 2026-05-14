# Copilot Instructions for EconoMind

## Big Picture
- Two frontends: root `frontend/` (Create React App dashboard at `/app`, landing at `/`) and separate `shopping_assistant/frontend/` (Vite chat/serp UI). They do not share deps; keep workflows isolated.
- Backend: FastAPI in `app/` with SQLAlchemy models and routers (`auth`, `transactions`, `products`, `dashboard`, `integration`, `enhanced`, `iot`, `google_auth`, `suggestions`, optional `voice_search`). BackgroundScheduler runs Chrome history scans on startup.
- Database: `DATABASE_URL` env or local SQLite `economind.db` (see `app/database.py`). Alembic migrations live under `alembic/` and raw SQL under `migrations/`.

## Frontend (root `frontend/`)
- Entry: `src/App.js` routes `/` and `/landing` to `AIShoppingEnhanced`, `/app` to `Dashboard`. Keep landing untouched when requested.
- Primary UI: `src/components/Dashboard.jsx` (≈5.7k lines) holds all tabs (overview, transactions, products, warranty, ecommerce, search, deals, AI, integrations) plus global styling tokens (glass cards, chips, neon, nav/header). Avoid logic changes unless required; most data kept in component state + `localStorage` keys prefixed `economind_*`.
- Warranty/returns/invoices: in `Dashboard.jsx` via `productCareSummary` and `warrantyForm`; helpers `daysUntil`, `formatDisplayDate`, `formatCurrencyInr`, `createDefaultWarrantyForm`. Notifications aggregate warranty due items with server-provided alerts and track seen IDs in `localStorage` (`economind_seen_notifications`).
- Notifications UI: `notifications` state + `notificationsOpen` flag; badge count derived from `combinedNotifications`/`unreadNotificationCount`. Reuse this when adding alert sources.
- Styles: global themes defined in `App.css`, `futuristic.css`, and inline `<style>` in `Dashboard.jsx` (glass/elevated cards, nav pills, chips). Prefer adding classes (`glass-card`, `stat-card`, `elevated-card`, `soft-chip`, `glass-nav`) over new ad-hoc CSS.
- Floating chat widget: `FloatingChatbotWidget.{jsx,css}` consumes `REACT_APP_CHATBOT_API_URL` (defaults `http://localhost:9000`). AI shopping panel in `AIShoppingEnhanced.{jsx,css}` is the landing experience.
- Deals helper: `src/utils/dealsFetcher.js` caches/loads interest deals; respect its API when fetching.

## Backend (root `app/`)
- FastAPI app initialized in `app/main.py`; routers auto-included; CORS allows `http://localhost:3000`. Health endpoints: `/`, `/health`, `/api/info`.
- Scheduled job: Background APScheduler job `run_chrome_scans_job` scans Chrome history for opted-in users and updates interest profiles; uses `models.UserSettings` and `services.history_miner`/`services.interest_detector`.
- Voice search: optional module under `app/voice_search/` gated by `ENABLE_VOICE_SEARCH`; can run standalone via `python -m uvicorn app.voice_search.standalone:app --port 8001`.

## Development Workflows
- Frontend (CRA): `cd frontend && npm install && npm start` (serves on :3000). Tests: `npm test`. Build: `npm run build`.
- Shopping assistant frontend (Vite): `cd shopping_assistant/frontend && npm install && npm run dev -- --host`; set `VITE_CHATBOT_API_URL` to point to backend.
- Backend: `pip install -r requirements.txt` then `uvicorn app.main:app --reload --port 8000`. Ensure env `DATABASE_URL` if not using SQLite. Voice module: set `ENABLE_VOICE_SEARCH=1` and `SERP_API_KEY` before including router.
- Python tests: run `pytest` from repo root (see `test_*.py` for search, email parser, product search alpha, voice stubs).

## Conventions & Patterns
- Prefer adding features in `Dashboard.jsx` using existing state patterns and helper utilities; persist user data to `localStorage` with `economind_*` keys.
- Keep API base URL constant (`API_BASE = 'http://localhost:8000'` inside `Dashboard.jsx`). Avoid hard-coding per-feature overrides without flags.
- Tabs and nav: `navTabs` array defines icon/label/hint; badge counts derived from unread notifications. To add a tab, extend `navTabs` and add a conditional render block matching class conventions.
- Notifications: merge new alerts into `notifications` state; dedupe by `id`; unseen tracked in `seenNotificationIds`. Use `formatRelativeTime` and `formatDisplayDate` helpers for timestamps.
- Warranty/returns: when adding warranty-like flows, reuse `daysUntil`, `addMonthsToDate`, and `careSeverity` patterns. Upcoming care items sorted via `sortedWarrantyRecords` memo.
- Styling: obey light/dark tokens already defined; favor className combinations instead of inline styles; keep glass/elevated aesthetic consistent and avoid touching landing page styles when not required.

## Integration Points
- Shopping assistant backend expected at `http://localhost:9000` (SERP/Groq/Stability keys injected there). Core backend at `http://localhost:8000`.
- Product Search Alpha endpoint: `GET /enhanced/product-search-alpha` expects SerpAPI key configured server-side; UI already wired in Dashboard.

## Safety
- Do not alter database schema or migrations from frontend tasks. Avoid changing backend logic unless explicitly requested. Keep landing page (`AIShoppingEnhanced`) unchanged when instructed.
