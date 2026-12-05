"use client";

import { MailWarningIcon } from "lucide-react";
import { ResendVerificationButton } from "@/components/auth/resend-verification-button";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { useAuthStore } from "@/stores/auth-store";

// Shown on every protected page until the email is verified (D-11: unverified users can use
// the profile and sessions pages, but the dashboard and admin pages stay locked).
export function UnverifiedBanner() {
  const user = useAuthStore((state) => state.user);
  if (!user || user.email_verified) return null;

  return (
    <Alert>
      <MailWarningIcon aria-hidden="true" />
      <AlertTitle>Verify your email address</AlertTitle>
      <AlertDescription>
        <p>
          We sent a link to {user.email}. The dashboard stays locked until you
          open it.
        </p>
        <ResendVerificationButton />
      </AlertDescription>
    </Alert>
  );
}
