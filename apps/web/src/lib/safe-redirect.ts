// `?next=` comes from the URL, so anyone can craft it. Only a path on this site is allowed;
// anything else returns null and the caller uses its default (E25, open redirect).
export function safeRedirect(next: string | null | undefined): string | null {
  // Must be a path: "/x" yes, "//evil.com" (protocol-relative) no. A scheme such as "https:"
  // can't appear at the start, because the value has to start with a single "/".
  if (!next || !next.startsWith("/") || next.startsWith("//")) return null;
  // Browsers treat "\" like "/" and drop tabs and newlines, so "/\evil.com" or "/\t/evil.com"
  // would become "//evil.com". A real path never contains raw whitespace (it is %-encoded).
  if (/[\\\s]/.test(next)) return null;
  return next;
}

// "/login?next=%2Fprofile%3Fx%3D1": sends the user back to where they were after logging in.
export function loginPath(next: string): string {
  return `/login?next=${encodeURIComponent(next)}`;
}
