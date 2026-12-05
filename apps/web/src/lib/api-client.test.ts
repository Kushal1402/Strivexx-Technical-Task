import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  authApi,
  dashboardApi,
  setSessionExpiredHandler,
  usersApi,
} from "@/lib/api-client";
import { ApiError } from "@/lib/problem";

const USER = {
  id: "7f1c0e2a-0000-4000-8000-000000000001",
  name: "Jane",
  email: "jane@example.com",
  role: "user",
  email_verified: true,
  created_at: "2026-12-01T10:00:00Z",
};
const DASHBOARD = {
  member_since: "2026-12-01T10:00:00Z",
  email_verified_at: "2026-12-01T10:05:00Z",
  active_sessions: 1,
  previous_login_at: null,
};

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function problem(status: number, code: string): Response {
  return new Response(
    JSON.stringify({
      status,
      code,
      detail: code,
      title: "",
      type: "about:blank",
    }),
    {
      status,
      headers: { "Content-Type": "application/problem+json" },
    },
  );
}

// A fake API. `routes` answers each path in turn: the first call gets the first response, and
// so on (the last one repeats). It also records which paths were called, in order.
function mockApi(routes: Record<string, Array<() => Response>>) {
  const calls: string[] = [];
  const counts: Record<string, number> = {};
  const fetchMock = vi.fn(async (url: string) => {
    const path = url.replace("/api/v1", "");
    calls.push(path);
    const responses = routes[path];
    if (!responses) throw new Error(`unexpected call to ${path}`);
    const index = Math.min(counts[path] ?? 0, responses.length - 1);
    counts[path] = (counts[path] ?? 0) + 1;
    // Let other requests run first, as a real network would.
    await new Promise((resolve) => setTimeout(resolve, 0));
    return responses[index]();
  });
  vi.stubGlobal("fetch", fetchMock);
  return {
    calls,
    count: (path: string) => calls.filter((call) => call === path).length,
  };
}

describe("apiFetch silent refresh", () => {
  const onSessionExpired = vi.fn();

  beforeEach(() => {
    setSessionExpiredHandler(onSessionExpired);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    onSessionExpired.mockReset();
  });

  it("refreshes once for two concurrent 401s and retries both requests", async () => {
    const api = mockApi({
      "/users/me": [
        () => problem(401, "NOT_AUTHENTICATED"),
        () => json(200, USER),
      ],
      "/dashboard": [
        () => problem(401, "TOKEN_EXPIRED"),
        () => json(200, DASHBOARD),
      ],
      "/auth/refresh": [
        () => json(200, { access_expires_at: "2026-12-07T12:15:00Z" }),
      ],
    });

    const [user, dashboard] = await Promise.all([
      usersApi.me(),
      dashboardApi.get(),
    ]);

    expect(user).toEqual(USER);
    expect(dashboard).toEqual(DASHBOARD);
    expect(api.count("/auth/refresh")).toBe(1);
    expect(api.count("/users/me")).toBe(2);
    expect(api.count("/dashboard")).toBe(2);
    expect(onSessionExpired).not.toHaveBeenCalled();
  });

  it("calls onSessionExpired once when the refresh fails, and throws the original 401", async () => {
    const api = mockApi({
      "/users/me": [() => problem(401, "NOT_AUTHENTICATED")],
      "/dashboard": [() => problem(401, "NOT_AUTHENTICATED")],
      "/auth/refresh": [() => problem(401, "REFRESH_TOKEN_INVALID")],
    });

    const results = await Promise.allSettled([
      usersApi.me(),
      dashboardApi.get(),
    ]);

    expect(onSessionExpired).toHaveBeenCalledTimes(1);
    expect(api.count("/auth/refresh")).toBe(1);
    // No retry after a failed refresh.
    expect(api.count("/users/me")).toBe(1);
    for (const result of results) {
      expect(result.status).toBe("rejected");
      const error = (result as PromiseRejectedResult).reason;
      expect(error).toBeInstanceOf(ApiError);
      expect(error.code).toBe("NOT_AUTHENTICATED");
    }
  });

  it("retries without a second refresh when the refresh is REFRESH_TOKEN_STALE", async () => {
    const api = mockApi({
      "/users/me": [() => problem(401, "TOKEN_EXPIRED"), () => json(200, USER)],
      "/auth/refresh": [() => problem(401, "REFRESH_TOKEN_STALE")],
    });

    await expect(usersApi.me()).resolves.toEqual(USER);

    expect(api.calls).toEqual(["/users/me", "/auth/refresh", "/users/me"]);
    expect(onSessionExpired).not.toHaveBeenCalled();
  });

  it("never refreshes after a 401 from /auth/login", async () => {
    const api = mockApi({
      "/auth/login": [() => problem(401, "INVALID_CREDENTIALS")],
    });

    await expect(
      authApi.login({ email: "jane@example.com", password: "wrong-pass1" }),
    ).rejects.toMatchObject({ status: 401, code: "INVALID_CREDENTIALS" });

    expect(api.calls).toEqual(["/auth/login"]);
    expect(onSessionExpired).not.toHaveBeenCalled();
  });

  it("turns a network failure into NETWORK_ERROR (E29)", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("Failed to fetch")),
    );

    await expect(usersApi.me()).rejects.toMatchObject({
      status: 0,
      code: "NETWORK_ERROR",
    });
  });

  it("sends relative URLs with credentials and JSON headers", async () => {
    mockApi({ "/auth/logout": [() => new Response(null, { status: 204 })] });

    await expect(authApi.logout()).resolves.toBeUndefined();

    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe("/api/v1/auth/logout");
    expect(init).toMatchObject({
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
    });
  });
});
