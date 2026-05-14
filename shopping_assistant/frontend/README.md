# Shopping Assistant Frontend

Vite + React SPA that talks exclusively to the isolated backend under `shopping_assistant/backend`.

## Quick Start

```bash
cd shopping_assistant/frontend
npm install
npm run dev -- --host
```

Set `VITE_CHATBOT_API_URL` when you want to point to a remote backend (defaults to `http://localhost:9000`).

## UI Highlights

- Conversational chat with typing indicator
- Product grid with cards sourced from Amazon/Flipkart/Myntra/Ajio SERP data
- Review insight callouts (pros, cons, value score)
- Deal ticker that blends curated SERP queries with chat-triggered deals
- Optional AI-generated product cards rendered inline

This project does not share dependencies with the existing React frontend at the repo root, keeping both workflows independent.
