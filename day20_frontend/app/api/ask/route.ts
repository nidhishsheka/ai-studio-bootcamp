// Server-side proxy: the browser calls /api/ask, and this route adds the secret API key and forwards
// the request to FastAPI, then passes the event stream straight back without buffering it.

export async function POST(req: Request) {
  const { question } = await req.json();
  let upstream: Response;
  try {
    upstream = await fetch(`${process.env.API_URL ?? "http://127.0.0.1:8000"}/ask/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": process.env.SERVICE_API_KEY ?? "" },
      body: JSON.stringify({ question }),
    });
  } catch {
    return Response.json({ error: "The answer service is not reachable. Is FastAPI running?" }, { status: 502 });
  }
  if (!upstream.ok || !upstream.body) {
    const detail = await upstream.text();
    return Response.json({ error: `Service error ${upstream.status}`, detail }, { status: upstream.status });
  }
  return new Response(upstream.body, {
    headers: { "Content-Type": "text/event-stream", "Cache-Control": "no-cache" },
  });
}
