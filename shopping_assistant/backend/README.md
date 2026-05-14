# Shopping Assistant Backend

FastAPI microservice that powers the AI personal shopping assistant without touching the main project.

## Features

- Aggregated product search across Amazon, Flipkart, Myntra, and Ajio (via SERP API)
- Review summarization and pros/cons extraction via Groq (Llama 3.1/3.3)
- Deal discovery for ongoing and upcoming Indian sale events
- Product-card image generation using Stability AI or a deterministic placeholder when keys are absent
- Graceful mock data fallback so the React UI can be developed without external credentials

## Setup

1. `cd shopping_assistant/backend`
2. Create a virtual environment and install dependencies:

   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and add the required keys:

   ```env
   SERPAPI_KEY=...
   GROQ_API_KEY=...
   STABILITY_API_KEY=...
   BACKEND_PORT=9000
   ```

4. Run the API:

   ```bash
   uvicorn app.main:app --reload --port 9000
   ```

## Endpoints

- `POST /api/chat`: primary chatbot interface
- `POST /api/product-search`: direct filtered search
- `POST /api/reviews`: review analysis for a product
- `GET /api/deals`: fetch curated deals
- `POST /api/image-card`: generate/update a product card visual
- `GET /health`: simple health probe

All endpoints return deterministic demo payloads when API keys are not configured, ensuring the workflow never blocks front-end development.
