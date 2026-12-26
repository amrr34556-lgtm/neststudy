import { NextResponse, type NextRequest } from "next/server";

export function middleware(request: NextRequest) {
  const nonce = btoa(crypto.randomUUID());
  const dev = process.env.NODE_ENV === "development";
  const origins = new Set(["'self'"]);
  const api = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
  const auth = process.env.NEXT_PUBLIC_SUPABASE_URL;
  for (const url of [api, auth]) {
    if (!url) continue;
    const parsed = new URL(url, request.nextUrl.origin);
    if (["http:", "https:"].includes(parsed.protocol)) {
      origins.add(parsed.origin);
      if (url === auth) origins.add(parsed.origin.replace(/^http/, "ws"));
    }
  }
  const policy = [
    "default-src 'self'",
    "script-src 'self' 'nonce-" + nonce + "'" + (dev ? " 'unsafe-eval'" : ""),
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob: https:",
    "font-src 'self' data:",
    "connect-src " + [...origins].join(" ") + (dev ? " ws: wss:" : ""),
    "frame-ancestors 'none'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
  ].join("; ");
  const headers = new Headers(request.headers);
  headers.set("x-nonce", nonce);
  headers.set("Content-Security-Policy", policy);
  const response = NextResponse.next({ request: { headers } });
  response.headers.set("Content-Security-Policy", policy);
  return response;
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|images/).*)"],
};
