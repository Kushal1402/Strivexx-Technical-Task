"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { AuthCard, TextLink } from "@/components/auth/auth-card";
import { TextField } from "@/components/auth/text-field";
import { FieldGroup } from "@/components/ui/field";
import { LoadingButton } from "@/components/ui/loading-button";
import { authApi } from "@/lib/api-client";
import { showFormError } from "@/lib/form-errors";
import { forgotPasswordSchema } from "@/lib/validation";

export default function ForgotPasswordPage() {
  // The API's answer is the same whether or not the account exists (E33), and so is this page.
  const [sentMessage, setSentMessage] = useState<string | null>(null);
  const { control, handleSubmit, setError, formState } = useForm({
    resolver: zodResolver(forgotPasswordSchema),
    defaultValues: { email: "" },
  });

  const onSubmit = handleSubmit(async ({ email }) => {
    try {
      const { detail } = await authApi.forgot(email);
      setSentMessage(detail);
    } catch (error) {
      showFormError(error, setError, { email: "email" });
    }
  });

  const footer = (
    <p>
      Remembered it? <TextLink href="/login">Log in</TextLink>
    </p>
  );

  if (sentMessage) {
    return (
      <AuthCard title="Check your email" footer={footer}>
        <p role="status">{sentMessage}</p>
      </AuthCard>
    );
  }

  return (
    <AuthCard
      title="Forgot your password?"
      description="Enter your email and we'll send you a link to choose a new one."
      footer={footer}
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
          <LoadingButton type="submit" pending={formState.isSubmitting}>
            Send reset link
          </LoadingButton>
        </FieldGroup>
      </form>
    </AuthCard>
  );
}
