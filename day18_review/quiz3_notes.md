# Quiz 3 revision notes: APIs, agents, Document AI, SQL safety, anomaly detection

## FastAPI (Day 13)
- Routes are functions with a decorator (`@app.post("/ask")`). Pydantic models validate the request body (a bad body returns 422 automatically) and generate `/docs`.
- **Dependencies** (`Depends(...)`) run before a route: auth, getting the RAG object. Tests swap them with `app.dependency_overrides`.
- `/health` must not call the LLM: a health check should say the *service* is up even when a provider is down.
- **Fail closed**: if the server's API key isn't configured, reject every request (503) rather than letting everyone in.
- Use `def` (not `async def`) for blocking code, so FastAPI runs it in a thread pool.

## Agents with LangGraph (Day 14)
- An agent is a loop: the model picks a tool → the tool runs → the result goes back → repeat until the model answers.
- **State graph**: nodes (agent, tools) + edges (conditional: tool call? → tools, else → END). State = messages + step counter.
- **Interrupt** pauses the graph for human approval (creating a ticket). The **checkpointer** saves state so it can resume with `Command(resume=...)`.
- **Cap the steps**: a confused model can loop forever and keep spending tokens.
- Tool errors go back to the model as `is_error` results instead of crashing the graph.

## Document AI (Day 15)
- OCR (Tesseract) turns pixels into text. A vision LLM reads the image directly and copes better with new layouts, but costs money per page.
- **Never trust extraction confidence alone.** Validate with maths (qty × rate, sum = taxable, 9%/18% GST, total) and check digits (GSTIN).
- Same-state supply → CGST 9% + SGST 9%. Inter-state → IGST 18%.
- Low confidence or any failed check → human approval queue (human-in-the-loop).

## Text-to-SQL safety (Day 16)
- Two layers stop `DROP TABLE`: (1) a **validator** that parses the SQL (sqlglot) and allows one SELECT on allow-listed tables with a LIMIT; (2) a **read-only database role** that Postgres enforces even if the validator has a bug.
- Parse SQL into a tree. Don't search the text for "DROP": that's easy to fool, and it blocks innocent column names.
- `statement_timeout` stops runaway queries (`pg_sleep`).

## Risk scoring (Day 17)
- **Rules** give reasons a human can check, but only catch known patterns. **Isolation Forest** flags anything unusual without labels, but can't explain itself, so you explain it with the most extreme feature.
- **precision@k**: of the top k flagged, how many are real fraud. It matters because every flag costs a person's time and delays a genuine vendor.
- Testing rules on the patterns you wrote them for is circular. Keep held-out fraud types.
