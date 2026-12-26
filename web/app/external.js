// External MCP clients use bearer credentials only. Never forward UI cookies.
export async function external(req, endpoint) {
  const origin = (
    process.env.TWIGGY_API_URL || "http://127.0.0.1:8000"
  ).replace(/\/$/, "");
  const headers = new Headers();
  for (const name of [
    "accept",
    "content-type",
    "authorization",
    "mcp-protocol-version",
    "mcp-session-id",
    "last-event-id",
    "origin",
  ]) {
    if (req.headers.has(name)) headers.set(name, req.headers.get(name));
  }
  if (headers.get("origin") === req.nextUrl.origin) headers.delete("origin");
  try {
    const res = await fetch(origin + endpoint, {
      method: req.method,
      headers,
      redirect: "error",
      cache: "no-store",
      body: req.method === "POST" ? await req.arrayBuffer() : undefined,
      signal: req.signal,
    });
    const out = new Headers({ "cache-control": "no-store" });
    for (const name of [
      "content-type",
      "www-authenticate",
      "mcp-session-id",
      "mcp-protocol-version",
      "allow",
      "retry-after",
    ]) {
      if (res.headers.has(name)) out.set(name, res.headers.get(name));
    }
    return new Response(res.body, { status: res.status, headers: out });
  } catch {
    return Response.json(
      { detail: "Twiggy API unavailable." },
      { status: 503 },
    );
  }
}
