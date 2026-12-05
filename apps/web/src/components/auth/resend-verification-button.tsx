"use client";

import { useState } from "react";
import { toast } from "sonner";
import { LoadingButton } from "@/components/ui/loading-button";
import { authApi, usersApi } from "@/lib/api-client";
import { formatWaitMinutes } from "@/lib/format";
import { errorMessage, hasCode } from "@/lib/problem";
import { useAuthStore } from "@/stores/auth-store";

// "Resend verification email", used by the unverified banner, the dashboard's locked panel and
// the verify-email page. The API requires a login, so only render it for a logged-in user.
export function ResendVerificationButton() {
  const [pending, setPending] = useState(false);
  const setUser = useAuthStore((state) => state.setUser);

  async function resend() {
    setPending(true);
    try {
      const { detail } = await authApi.resend();
      toast.success(detail);
    } catch (error) {
      if (hasCode(error, "EMAIL_ALREADY_VERIFIED")) {
        // Verified in another tab or browser: load the user again so the banner disappears.
        toast.success(error.detail);
        const user = await usersApi.me().catch(() => null);
        if (user) setUser(user);
      } else if (
        hasCode(error, "RESEND_COOLDOWN") &&
        error.retryAfter !== null
      ) {
        toast.error(
          `A verification email was sent recently. Try again in ${formatWaitMinutes(error.retryAfter)}.`,
        );
      } else {
        toast.error(errorMessage(error));
      }
    } finally {
      setPending(false);
    }
  }

  return (
    <LoadingButton
      type="button"
      variant="outline"
      size="sm"
      pending={pending}
      onClick={resend}
    >
      Resend verification email
    </LoadingButton>
  );
}
