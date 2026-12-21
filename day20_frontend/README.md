# Day 20 — Streaming chat UI (Next.js)

```bash
# terminal 1: the API (from the repo root)
uvicorn service.main:app --app-dir day13_api --port 8000
# terminal 2: the UI
cd day20_frontend && cp .env.local.example .env.local   # set SERVICE_API_KEY to the same value as in ../.env
npm install && npm run dev                               # http://localhost:3000
```

**How it fits together:** browser → `POST /api/ask` (a Next.js route handler) → adds `X-API-Key` → FastAPI `POST /ask/stream` → Server-Sent Events flow back through unchanged. The key lives only on the Next.js server and never reaches the browser.

**Events:** `meta` (sources and PII notice arrive first, so citation chips render before the text) → `token`… → `replace` (only if the finished answer fails the citation check) → `done` (status).

**UI states:** searching (no data yet) → writing (streaming with a cursor) → done (status badge + 👍/👎), plus an error state with Retry. Citation markers `[1]` in the text match the numbered chips (manual, page, section). Feedback goes to `/feedback` and is stored with the masked question in `day13_api/data/feedback.jsonl`.

**Streaming trade-off:** the citation check needs the full answer, but the words are already on screen. If the check fails, the server sends `replace` and the UI swaps the text for the refusal.

## Screenshots
These were taken with the API running **without** an LLM key, so answers show the "Sources only" mode. The retrieval, guardrail and feedback behaviour shown is real.

| Empty state | Sources, PII notice, feedback | Guardrails |
|---|---|---|
| ![](screenshots/1_empty.png) | ![](screenshots/2_sources_pii_feedback.png) | ![](screenshots/3_guardrails.png) |

**Bug found while building:** `useEffect(() => ref.current?.scrollIntoView())` crashed the page with "destroy is not a function". An arrow without braces *returns* its expression, and React treats any value returned from an effect as a cleanup function. The fix is `useEffect(() => { ...; }, [deps])`.
