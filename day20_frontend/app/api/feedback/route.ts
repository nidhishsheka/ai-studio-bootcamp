export async function POST(req: Request) {
  const body = await req.text();
  try {
    const r = await fetch(`${process.env.API_URL ?? "http://127.0.0.1:8000"}/feedback`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": process.env.SERVICE_API_KEY ?? "" },
      body,
    });
    return new Response(await r.text(), { status: r.status, headers: { "Content-Type": "application/json" } });
  } catch {
    return Response.json({ error: "service not reachable" }, { status: 502 });
  }
}
