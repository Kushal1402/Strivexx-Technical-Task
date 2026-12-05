"use client";

import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

// The API's wording for a bad email link, also used when the link has no token at all.
export const INVALID_LINK_MESSAGE =
  "This link is invalid or has expired. Request a new one.";

// Email links carry a one-time token in ?token=. This reads it once, then removes it from the
// address bar and the history entry, so it can't leak through the Referer header, a shared
// screenshot or the browser history (E32).
// useSearchParams stops Next from prerendering the component, so callers wrap it in <Suspense>.
export function useLinkToken(): string | null {
  const searchParams = useSearchParams();
  // useState keeps the first value: once replaceState runs, useSearchParams no longer has it.
  const [token] = useState(() => searchParams.get("token"));

  useEffect(() => {
    window.history.replaceState(null, "", window.location.pathname);
  }, []);

  return token;
}
