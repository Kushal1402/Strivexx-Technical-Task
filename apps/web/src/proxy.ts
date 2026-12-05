import { NextResponse, type NextRequest } from "next/server";
import { loginPath } from "@/lib/safe-redirect";

// Server-side, optimistic route guard (D-07). It only checks whether the session_hint cookie
// exists, so a logged-out visitor is redirected before any page renders. It is a UX hint, not a
// security boundary: the API checks the real tokens on every request, and the (protected)
// layout redirects if the session turns out to be dead.
const PROTECTED_PREFIXES = ["/dashboard", "/profile", "/settings", "/admin"];
const GUEST_ONLY_PREFIXES = ["/login", "/register"];

function matches(pathname: string, prefixes: string[]): boolean {
  return prefixes.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`),
  );
}

export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const hasSessionHint = request.cookies.has("session_hint");

  if (!hasSessionHint && matches(pathname, PROTECTED_PREFIXES)) {
    return NextResponse.redirect(
      new URL(loginPath(pathname + search), request.url),
    );
  }
  if (hasSessionHint && matches(pathname, GUEST_ONLY_PREFIXES)) {
    return NextResponse.redirect(new URL("/dashboard", request.url));
  }
  return NextResponse.next();
}

export const config = {
  // Skip the API proxy, Next.js internals and static files (anything with a file extension).
  matcher: ["/((?!api|_next|.*\\..*).*)"],
};
