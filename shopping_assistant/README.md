# Shopping Assistant Chatbot (Isolated Workspace)

This folder hosts a fully standalone workflow for the AI-powered Indian e-commerce shopping assistant. Nothing within this directory touches the existing FastAPI backend or React frontend at the repository root.

## High-Level Architecture

```text
shopping_assistant/
├── backend/        # FastAPI service with SERP + Groq + Stability clients
├── frontend/       # Vite + React SPA for the chatbot UI
└── README.md       # This file
```

### Backend (FastAPI)

- **`main.py`** exposes `/api/chat`, `/api/product-search`, `/api/reviews`, `/api/deals`, and `/api/image-card` endpoints.
- **Clients**: dedicated wrappers for SERP API, Groq (Llama 3.3 via Groq API), and Stability image generation.
- **Services**: product search, review analysis, deal discovery, image-card renderer, plus a chat orchestrator that decides which tools to call.
- **Storage**: in-memory cache layer to reduce repeated SERP calls during a single session (keeps the sample implementation self-contained).
- **Environment**: `.env` file stores `SERPAPI_KEY`, `GROQ_API_KEY`, and `STABILITY_API_KEY`. When keys are absent, the service falls back to deterministic mocked responses so the UI still works.

### Frontend (Vite + React + TypeScript)

- **Pages**: a single-page chatbot experience with tabs for Products, Deals, and Review Insights.
- **State**: React hooks manage chat history, async actions, and streaming-like typing indicators.
- **UI Elements**: product cards, deal chips, AI review summaries, and generated product-card images.
- **Configuration**: uses `VITE_CHATBOT_API_URL` to talk to the isolated backend.

### Data Flow

1. User submits a shopping or comparison query from the chatbot UI.
2. Frontend hits `/api/chat` with the prompt and optional hints (budget, category, etc.).
3. The orchestrator inspects the intent and calls one or more internal services (SERP search, review analysis via Groq, deal fetcher, Stability image generation).
4. Results are merged into a structured response: recommended products, review digest, deals, and optional generated card.
5. Frontend renders conversational text, clickable product cards, and AI-generated imagery.

### Why This Layout

- Completely decoupled from the existing application so ongoing work remains untouched.
- Backend and frontend can be deployed independently (e.g., separate containers) without colliding with the original stack.
- All third-party credentials remain scoped to this workflow only.

Implementation details for each subdirectory are provided in their respective READMEs once the code is generated.

## Getting Started

1. **Backend**
   - `cd shopping_assistant/backend`
   - `python -m venv .venv && .venv\Scripts\activate`
   - `pip install -r requirements.txt`
   - Copy `.env.example` to `.env` and add your `SERPAPI_KEY`, `GROQ_API_KEY`, and `STABILITY_API_KEY` when ready (the app will still run with deterministic mock data without them).
   - `uvicorn app.main:app --reload --port 9000`
2. **Frontend**
   - `cd shopping_assistant/frontend`
   - `npm install`
   - Optionally create `.env` with `VITE_CHATBOT_API_URL=http://localhost:9000`
   - `npm run dev -- --host`

Both services bind to their own ports and never import code from the primary project, so you can stop/start them independently without risking existing features.
