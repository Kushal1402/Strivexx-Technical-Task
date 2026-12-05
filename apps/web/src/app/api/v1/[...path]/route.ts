import type { NextRequest } from "next/server";

// Same-origin proxy (D-03): the browser only calls /api/v1/* on :3000, and this handler forwards
// each request to FastAPI. It replaces a next.config rewrite because the Phase 4 spike showed a
// rewrite never sends X-Forwarded-For, so the API saw the Docker gateway instead of the browser.
// Read at request time, so Docker can set it as a normal runtime environment variable.
const API_INTERNAL_URL =
  process.env.API_INTERNAL_URL ?? "http://localhost:8000";

// Only what the API uses. Next sets x-forwarded-for to the browser's address (or keeps the one
// an upstream proxy sent); uvicorn --proxy-headers turns it into request.client.host.
// Origin must be forwarded, or the API's CSRF Origin check would never see it.
const FORWARDED_REQUEST_HEADERS = [
  "accept",
  "content-type",
  "cookie",
  "origin",
  "user-agent",
  "x-forwarded-for",
  "x-request-id",
];

// Describe the original connection; the outgoing response gets its own.
const DROPPED_RESPONSE_HEADERS = [
  "connection",
  "content-encoding",
  "content-length",
  "transfer-encoding",
];

async function forward(request: NextRequest): Promise<Response> {
  const target = new URL(
    request.nextUrl.pathname + request.nextUrl.search,
    API_INTERNAL_URL,
  );

  const headers = new Headers();
  for (const name of FORWARDED_REQUEST_HEADERS) {
    const value = request.headers.get(name);
    if (value !== null) headers.set(name, value);
  }

  const hasBody = request.method !== "GET" && request.method !== "HEAD";
  const apiResponse = await fetch(target, {
    method: request.method,
    headers,
    body: hasBody ? await request.arrayBuffer() : undefined,
    redirect: "manual",
    cache: "no-store",
  });

  // Copying the Headers object keeps every Set-Cookie as its own header line.
  const responseHeaders = new Headers(apiResponse.headers);
  for (const name of DROPPED_RESPONSE_HEADERS) responseHeaders.delete(name);

  return new Response(apiResponse.body, {
    status: apiResponse.status,
    headers: responseHeaders,
  });
}

export {
  forward as GET,
  forward as POST,
  forward as PUT,
  forward as PATCH,
  forward as DELETE,
};
