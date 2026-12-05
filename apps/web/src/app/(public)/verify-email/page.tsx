"use client";

import { Loader2Icon } from "lucide-react";
import Link from "next/link";
import { Suspense, useEffect, useRef, useState } from "react";
import { AuthCard, AuthCardSkeleton } from "@/components/auth/auth-card";
import { ResendVerificationButton } from "@/components/auth/resend-verification-button";
import { Button } from "@/components/ui/button";
import { authApi } from "@/lib/api-client";
import { errorMessage } from "@/lib/problem";
import { INVALID_LINK_MESSAGE, useLinkToken } from "@/lib/use-link-token";
import { useAuthStore } from "@/stores/auth-store";

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={<AuthCardSkeleton />}>
      <VerifyEmail />
    </Suspense>
  );
}

type Result =
  | { state: "verifying" }
  | { state: "verified"; alreadyVerified: boolean }
  | { state: "failed"; message: string };

// Opening the link only shows this page; the email is verified by the POST below, so an email
// scanner that prefetches the link changes nothing (E31).
function VerifyEmail() {
  const token = useLinkToken();
  const [result, setResult] = useState<Result>(() =>
    token
      ? { state: "verifying" }
      : { state: "failed", message: INVALID_LINK_MESSAGE },
  );
  // Known only after in-app navigation: a fresh page load from the email doesn't ask the API who
  // is logged in, because that would send a logged-out visitor to /login.
  const loggedIn = useAuthStore((state) => state.status === "authenticated");
  const sent = useRef(false);

  useEffect(() => {
    // Strict Mode runs effects twice in development; send the token only once (E30). There is
    // no cleanup that ignores the answer, because the second run never sends its own request.
    if (!token || sent.current) return;
    sent.current = true;

    authApi
      .verify(token)
      .then(({ user, already_verified }) => {
        // Update the store only if this browser is logged in as the same user.
        const { user: current, setUser } = useAuthStore.getState();
        if (current?.id === user.id) setUser(user);
        setResult({ state: "verified", alreadyVerified: already_verified });
      })
      .catch((error: unknown) =>
        setResult({ state: "failed", message: errorMessage(error) }),
      );
  }, [token]);

  if (result.state === "verifying") {
    return (
      <AuthCard title="Verifying your email">
        <p role="status" className="flex items-center gap-2">
          <Loader2Icon className="size-4 animate-spin" aria-hidden="true" />
          Checking your link…
        </p>
      </AuthCard>
    );
  }

  if (result.state === "verified") {
    return (
      <AuthCard
        title={
          result.alreadyVerified ? "Email already verified" : "Email verified"
        }
        description={
          result.alreadyVerified
            ? "This email address was verified before. Nothing else to do."
            : "Thanks. Your account is fully unlocked."
        }
      >
        <Button asChild>
          <Link href="/dashboard">Go to the dashboard</Link>
        </Button>
      </AuthCard>
    );
  }

  return (
    <AuthCard title="We couldn't verify your email">
      <div className="flex flex-col items-start gap-4">
        <p>{result.message}</p>
        {loggedIn ? (
          <ResendVerificationButton />
        ) : (
          <Button asChild>
            <Link href="/login">Log in to get a new link</Link>
          </Button>
        )}
      </div>
    </AuthCard>
  );
}
