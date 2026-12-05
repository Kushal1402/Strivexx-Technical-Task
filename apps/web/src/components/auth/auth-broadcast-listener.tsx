"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { setSessionExpiredHandler } from "@/lib/api-client";
import { loginPath } from "@/lib/safe-redirect";
import {
  broadcastLogout,
  getAuthChannel,
  useAuthStore,
} from "@/stores/auth-store";

// Mounted once in the root layout. Renders nothing; it connects the API client and other tabs
// to the store and the router.
export function AuthBroadcastListener() {
  const router = useRouter();

  useEffect(() => {
    // The API rejected the refresh: the session is over. Tell the other tabs, then send this
    // one to the login page, coming back here afterwards.
    setSessionExpiredHandler(() => {
      useAuthStore.getState().clear();
      broadcastLogout();
      router.replace(
        loginPath(window.location.pathname + window.location.search),
      );
    });

    // Another tab logged out or its session expired.
    function onMessage(event: MessageEvent) {
      if (event.data !== "logout") return;
      useAuthStore.getState().clear();
      router.replace("/login");
    }
    const channel = getAuthChannel();
    channel?.addEventListener("message", onMessage);

    return () => {
      channel?.removeEventListener("message", onMessage);
      setSessionExpiredHandler(() => {});
    };
  }, [router]);

  return null;
}
