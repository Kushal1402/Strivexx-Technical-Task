"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Suspense, useState, useTransition } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { AuthCard, AuthCardSkeleton } from "@/components/auth/auth-card";
import { TextField } from "@/components/auth/text-field";
import { Button } from "@/components/ui/button";
import { FieldGroup } from "@/components/ui/field";
import { LoadingButton } from "@/components/ui/loading-button";
import { authApi } from "@/lib/api-client";
import { showFormError } from "@/lib/form-errors";
import { hasCode } from "@/lib/problem";
import { INVALID_LINK_MESSAGE, useLinkToken } from "@/lib/use-link-token";
import { PASSWORD_RULES, resetPasswordSchema } from "@/lib/validation";

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<AuthCardSkeleton />}>
      <ResetPassword />
    </Suspense>
  );
}

function ResetPassword() {
  const token = useLinkToken();
  // The API said the token is unknown, used or expired.
  const [rejected, setRejected] = useState(false);

  // A link without a token gets the same answer, without asking the API.
  if (token === null || rejected) {
    return (
      <AuthCard title="This link can't be used">
        <div className="flex flex-col gap-4">
          <p>{INVALID_LINK_MESSAGE}</p>
          <Button asChild>
            <Link href="/forgot-password">Request a new reset link</Link>
          </Button>
        </div>
      </AuthCard>
    );
  }
  return (
    <ResetPasswordForm token={token} onRejected={() => setRejected(true)} />
  );
}

function ResetPasswordForm({
  token,
  onRejected,
}: {
  token: string;
  onRejected: () => void;
}) {
  const router = useRouter();
  const [navigating, startNavigation] = useTransition();
  const { control, handleSubmit, setError, formState } = useForm({
    resolver: zodResolver(resetPasswordSchema),
    defaultValues: { password: "", confirmPassword: "" },
  });

  const onSubmit = handleSubmit(async ({ password }) => {
    try {
      await authApi.reset(token, password);
    } catch (error) {
      if (hasCode(error, "TOKEN_INVALID_OR_EXPIRED")) {
        onRejected();
      } else {
        // The API calls the field new_password; this form calls it password.
        showFormError(error, setError, { new_password: "password" });
      }
      return;
    }
    // The API ended every session, including any in this browser, so the user logs in again.
    toast.success("Password changed. Log in with your new password.");
    startNavigation(() => router.replace("/login"));
  });

  return (
    <AuthCard
      title="Choose a new password"
      description="You'll be logged out on every device."
    >
      <form onSubmit={onSubmit} noValidate>
        <FieldGroup>
          <TextField
            control={control}
            name="password"
            label="New password"
            type="password"
            autoComplete="new-password"
            description={PASSWORD_RULES}
          />
          <TextField
            control={control}
            name="confirmPassword"
            label="Confirm new password"
            type="password"
            autoComplete="new-password"
          />
          <LoadingButton
            type="submit"
            pending={formState.isSubmitting || navigating}
          >
            Change password
          </LoadingButton>
        </FieldGroup>
      </form>
    </AuthCard>
  );
}
