import { NextResponse, type NextRequest } from "next/server";

// Lightweight route guard: redirects visitors without a session cookie.
// The backend remains the source of truth and re-checks every request.
const COOKIE = process.env.SESSION_COOKIE_NAME ?? "fp_session";

export function middleware(req: NextRequest) {
  if (!req.cookies.get(COOKIE)) {
    const url = req.nextUrl.clone();
    url.pathname = "/login";
    url.search = `?next=${encodeURIComponent(req.nextUrl.pathname + req.nextUrl.search)}`;
    return NextResponse.redirect(url);
  }
  return NextResponse.next();
}

export const config = { matcher: ["/dashboard/:path*", "/admin/:path*"] };
