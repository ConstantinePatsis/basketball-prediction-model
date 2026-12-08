import { NextResponse } from "next/server";

// Private site: HTTP basic auth (set in Vercel's environment variables).
//   SITE_PASSWORD (+ optional SITE_USER, default "konstantinos"): full access.
//   PARTNER_PASSWORD (+ optional PARTNER_USER, default "guest"): the track-record page only (/overview);
//   live picks, game pages, results by market and backtest detail stay private.
const PARTNER_OK = (path) => path === "/overview" || path.startsWith("/overview/") || path.startsWith("/_next/") || path === "/favicon.ico";

export function proxy(req) {
  const password = process.env.SITE_PASSWORD;
  if (!password) return new NextResponse("Site locked: set SITE_PASSWORD in Vercel.", { status: 503 });
  const auth = req.headers.get("authorization") || "";
  if (auth.startsWith("Basic ")) {
    const raw = atob(auth.slice(6));
    const i = raw.indexOf(":");
    const u = raw.slice(0, i), p = raw.slice(i + 1);
    if (u === (process.env.SITE_USER || "konstantinos") && p === password) return NextResponse.next();
    const pp = process.env.PARTNER_PASSWORD;
    if (pp && u === (process.env.PARTNER_USER || "guest") && p === pp) {
      const path = req.nextUrl.pathname;
      if (PARTNER_OK(path)) return NextResponse.next();
      return NextResponse.redirect(new URL("/overview", req.url));
    }
  }
  return new NextResponse("Authentication required", {
    status: 401,
    headers: { "WWW-Authenticate": 'Basic realm="Player-prop pricing model", charset="UTF-8"' },
  });
}
export const config = { matcher: "/((?!_next/static|_next/image|favicon.ico).*)" };
