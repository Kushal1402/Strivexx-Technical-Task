import { create } from "zustand";
import { authApi, usersApi } from "@/lib/api-client";
import { ApiError } from "@/lib/problem";
import type { LoginRequest, User } from "@/lib/types";

// Who is logged in, for the UI. It never holds a token (those stay in httpOnly cookies) and is
// not persisted: on a reload, bootstrap() asks the API again.
type AuthStatus = "idle" | "loading" | "authenticated" | "unauthenticated";

interface AuthState {
  user: User | null;
  status: AuthStatus;
  bootstrap: () => Promise<void>;
  login: (credentials: LoginRequest) => Promise<User>;
  logout: () => Promise<void>;
  setUser: (user: User) => void;
  clear: () => void;
}

// Several components may call bootstrap() at once; they share one GET /users/me.
let bootstrapInFlight: Promise<void> | null = null;

export const useAuthStore = create<AuthState>()((set, get) => ({
  user: null,
  status: "idle",

  bootstrap: () => {
    if (get().status === "authenticated") return Promise.resolve();
    if (!bootstrapInFlight) {
      set({ status: "loading" });
      bootstrapInFlight = usersApi
        .me() // a 401 here goes through the silent refresh first
        .then((user) => set({ user, status: "authenticated" }))
        .catch((error: unknown) => {
          if (error instanceof ApiError && error.status === 401) {
            set({ user: null, status: "unauthenticated" });
            return;
          }
          // Server down or a 500 doesn't mean "logged out". Treating it as logged out would
          // bounce between /dashboard and /login, because the session_hint cookie is still set.
          set({ status: "idle" });
          throw error;
        })
        .finally(() => {
          bootstrapInFlight = null;
        });
    }
    return bootstrapInFlight;
  },

  login: async (credentials) => {
    const { user } = await authApi.login(credentials);
    set({ user, status: "authenticated" });
    return user;
  },

  logout: async () => {
    try {
      await authApi.logout();
    } finally {
      get().clear();
      broadcastLogout();
    }
  },

  setUser: (user) => set({ user }),

  clear: () => set({ user: null, status: "unauthenticated" }),
}));

// One BroadcastChannel object per tab, used both to post and to listen. A channel object never
// receives its own messages, so a tab that logs out isn't also redirected by its own broadcast;
// only the other tabs react (E26).
let authChannel: BroadcastChannel | null = null;

export function getAuthChannel(): BroadcastChannel | null {
  if (typeof BroadcastChannel === "undefined") return null;
  authChannel ??= new BroadcastChannel("auth");
  return authChannel;
}

export function broadcastLogout(): void {
  getAuthChannel()?.postMessage("logout");
}
