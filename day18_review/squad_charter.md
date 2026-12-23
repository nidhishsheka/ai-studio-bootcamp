# Squad charter: capstone (Hospital AMC assistant)

**Squad:** ______ · **Members (5):** ______, ______, ______, ______, H Nidhish Sheka

## Roles (one owner each, everyone codes)
| Role | Owner | Owns |
|---|---|---|
| Backend | ______ | FastAPI service, RAG pipeline, DB |
| Frontend | ______ | Next.js chat UI, citations, feedback |
| Evals | ______ | Golden set, RAGAS metrics, CI eval gate |
| Voice | ______ | STT → LLM → TTS loop, latency |
| Ops / Platform | ______ | Docker, CI/CD, MCP server, cost dashboard |

## Working agreement
- Stand-up at 18:00: yesterday / today / blocker, 2 minutes each.
- Every change goes through a PR with at least 1 reviewer from the squad. No direct pushes to `main`.
- A blocker that lasts 15 minutes goes in the squad chat. If it isn't solved by 19:30, the leader escalates it to the mentor.
- Each member has visible commits *and* reviews every week (the capstone score is individual).
- Decisions go in `DECISIONS.md` with a date and owner.
- Demo rehearsal the day before every Demo Friday. Features freeze at 17:00 on demo day.

## Definition of done
Code merged + tests passing in CI + README updated + one eval number recorded.
