import { networkError, parseProblem } from "@/lib/problem";
import type {
  Dashboard,
  LoginRequest,
  LoginResponse,
  MessageResponse,
  RegisterRequest,
  SessionInfo,
  User,
  UserPage,
  VerifyEmailResponse,
} from "@/lib/types";

// Every browser call to the API goes through this file. Paths are relative, so requests go to
// the Next.js origin and its same-origin proxy (src/app/api/v1/[...path]/route.ts) forwards them.
// Tokens never pass through here: the browser sends and stores the httpOnly cookies itself.
const API_PREFIX = "/api/v1";

// A 401 from these means "wrong credentials" or "no session to refresh", not "access token
// expired", so they never trigger a refresh. A 401 from any other path does: after 15 minutes
// the browser drops the access cookie and the API answers NOT_AUTHENTICATED, not TOKEN_EXPIRED.
const NO_REFRESH_PATHS = [
  "/auth/login",
  "/auth/refresh",
  "/auth/logout",
  "/auth/register",
];

// What to do when the session is over (refresh rejected). AuthBroadcastListener registers the
// real handler, because it needs the Next.js router; tests register a mock.
let onSessionExpired: () => void = () => {};

export function setSessionExpiredHandler(handler: () => void): void {
  onSessionExpired = handler;
}

async function send(path: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(API_PREFIX + path, {
      ...init,
      credentials: "include",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
    });
  } catch {
    // fetch only rejects when no response arrived at all (offline, server unreachable).
    throw networkError();
  }
}

type RefreshResult = "refreshed" | "stale" | "expired";

// One refresh at a time per tab: concurrent 401s all wait for the same promise.
let refreshInFlight: Promise<RefreshResult> | null = null;

function refreshOnce(): Promise<RefreshResult> {
  if (!refreshInFlight) {
    refreshInFlight = withCrossTabLock(callRefresh).finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
}

// Across tabs, the Web Locks API lets one tab refresh at a time, so the next tab sends the
// already-rotated cookie instead of racing with the old one. Older browsers skip the lock;
// the API's grace window (REFRESH_TOKEN_STALE) covers that race.
async function withCrossTabLock<T>(work: () => Promise<T>): Promise<T> {
  if (typeof navigator !== "undefined" && navigator.locks) {
    // request() resolves with whatever `work` resolves with, once the lock is released.
    return await navigator.locks.request("auth-refresh", work);
  }
  return work();
}

async function callRefresh(): Promise<RefreshResult> {
  const response = await send("/auth/refresh", { method: "POST" });
  if (response.ok) return "refreshed";

  const error = await parseProblem(response);
  // Another tab rotated the token a moment ago; the browser already holds its new cookies.
  if (error.code === "REFRESH_TOKEN_STALE") return "stale";
  // Any other 401: the session is over (the API has cleared the cookies).
  if (error.status === 401) {
    onSessionExpired();
    return "expired";
  }
  // A 500 or similar says nothing about the session, so report it without logging out.
  throw error;
}

export async function apiFetch<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  let response = await send(path, init);

  if (response.status === 401 && !NO_REFRESH_PATHS.includes(path)) {
    const result = await refreshOnce();
    // Retry once, with the new cookies (or the ones the other tab just received).
    if (result !== "expired") response = await send(path, init);
  }

  if (!response.ok) throw await parseProblem(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

function postJson(body: unknown): RequestInit {
  return { method: "POST", body: JSON.stringify(body) };
}

export const authApi = {
  register: (body: RegisterRequest) =>
    apiFetch<User>("/auth/register", postJson(body)),
  login: (body: LoginRequest) =>
    apiFetch<LoginResponse>("/auth/login", postJson(body)),
  logout: () => apiFetch<void>("/auth/logout", { method: "POST" }),
  verify: (token: string) =>
    apiFetch<VerifyEmailResponse>("/auth/verify-email", postJson({ token })),
  resend: () =>
    apiFetch<MessageResponse>("/auth/verify-email/resend", { method: "POST" }),
  forgot: (email: string) =>
    apiFetch<MessageResponse>("/auth/password/forgot", postJson({ email })),
  reset: (token: string, newPassword: string) =>
    apiFetch<void>(
      "/auth/password/reset",
      postJson({ token, new_password: newPassword }),
    ),
};

export const usersApi = {
  me: () => apiFetch<User>("/users/me"),
};

export const dashboardApi = {
  get: () => apiFetch<Dashboard>("/dashboard"),
};

export const sessionsApi = {
  list: () => apiFetch<SessionInfo[]>("/sessions"),
  revoke: (id: string) =>
    apiFetch<void>(`/sessions/${encodeURIComponent(id)}`, { method: "DELETE" }),
  revokeOthers: () => apiFetch<void>("/sessions", { method: "DELETE" }),
};

export const adminApi = {
  listUsers: (page: number, pageSize = 20) =>
    apiFetch<UserPage>(`/admin/users?page=${page}&page_size=${pageSize}`),
};
