import { NextResponse } from "next/server";
const base = () =>
  (process.env.TWIGGY_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
async function proxy(req, { params }) {
  const path = (await params).path;
  if (!path.every((p) => /^[a-zA-Z0-9_-]+$/.test(p)))
    return new Response(null, { status: 400 });
  const route = path.join("/"),
    method = req.method;
  if (method !== "GET" && req.headers.get("x-twiggy") !== "web")
    return new Response(null, { status: 403 });
  const token = req.cookies.get("twiggy")?.value;
  const headers = {
    "Content-Type": req.headers.get("content-type") || "application/json",
  };
  if (token) headers.Authorization = "Bearer " + token;
  const opts = {
    httpOnly: true,
    sameSite: "lax",
    secure: req.headers.get("x-forwarded-proto") === "https",
    path: "/",
  };
  try {
    const res = await fetch(base() + "/api/" + route + req.nextUrl.search, {
      method,
      headers,
      cache: "no-store",
      redirect: "error",
      body: method === "GET" ? undefined : await req.arrayBuffer(),
    });
    if (
      res.ok &&
      ["auth/login", "auth/signup", "auth/refresh", "eval/token"].includes(
        route,
      )
    ) {
      const data = await res.json(),
        value = data.access_token || data.session?.access_token || data.token;
      const out = NextResponse.json({ signedIn: !!value });
      if (value) out.cookies.set("twiggy", value, opts);
      return out;
    }
    const out = new NextResponse(res.body, {
      status: res.status,
      headers: {
        "Content-Type": res.headers.get("content-type") || "application/json",
        "Cache-Control": "no-store",
      },
    });
    if (route === "auth/logout" || res.status === 401)
      out.cookies.delete("twiggy");
    return out;
  } catch {
    return NextResponse.json(
      { detail: "Cannot reach Twiggy. Start the FastAPI server on port 8000." },
      { status: 503 },
    );
  }
}
export { proxy as GET, proxy as POST, proxy as PATCH, proxy as DELETE };
