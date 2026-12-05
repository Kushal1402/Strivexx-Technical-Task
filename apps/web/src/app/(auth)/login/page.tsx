"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { useTransition } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { AuthCard, TextLink } from "@/components/auth/auth-card";
import { TextField } from "@/components/auth/text-field";
import { FieldGroup } from "@/components/ui/field";
import { LoadingButton } from "@/components/ui/loading-button";
import { showFormError } from "@/lib/form-errors";
import { formatWaitMinutes } from "@/lib/format";
import { hasCode } from "@/lib/problem";
import { safeRedirect } from "@/lib/safe-redirect";
import { loginSchema } from "@/lib/validation";
import { useAuthStore } from "@/stores/auth-store";

export default function LoginPage() {
  const router = useRouter();
  const login = useAuthStore((state) => state.login);
  // Keeps the button busy until the next page is on screen, not just until the API answers.
  const [navigating, startNavigation] = useTransition();
  const { control, handleSubmit, setError, formState } = useForm({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  });

  const onSubmit = handleSubmit(async (values) => {
    try {
      await login(values);
    } catch (error) {
      if (hasCode(error, "TOO_MANY_ATTEMPTS")) {
        toast.error(
          error.retryAfter === null
            ? error.detail
            : `Too many attempts. Try again in ${formatWaitMinutes(error.retryAfter)}.`,
        );
      } else {
        // 401 INVALID_CREDENTIALS has no field errors, so its detail is shown as a toast.
        showFormError(error, setError, {
          email: "email",
          password: "password",
        });
      }
      return;
    }
    // Only this handler needs ?next=, so it reads the URL here instead of using
    // useSearchParams, which would stop Next from prerendering the page.
    const next = new URLSearchParams(window.location.search).get("next");
    startNavigation(() => router.replace(safeRedirect(next) ?? "/dashboard"));
  });

  return (
    <AuthCard
      title="Log in"
      description="Enter your email and password."
      footer={
        <>
          <TextLink href="/forgot-password">Forgot your password?</TextLink>
          <p>
            No account yet? <TextLink href="/register">Create one</TextLink>
          </p>
        </>
      }
    >
      <form onSubmit={onSubmit} noValidate>
        <FieldGroup>
          <TextField
            control={control}
            name="email"
            label="Email"
            type="email"
            autoComplete="email"
          />
          <TextField
            control={control}
            name="password"
            label="Password"
            type="password"
            autoComplete="current-password"
          />
          <LoadingButton
            type="submit"
            pending={formState.isSubmitting || navigating}
          >
            Log in
          </LoadingButton>
        </FieldGroup>
      </form>
    </AuthCard>
  );
}
