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
import { authApi } from "@/lib/api-client";
import { showFormError } from "@/lib/form-errors";
import { PASSWORD_RULES, registerSchema } from "@/lib/validation";

export default function RegisterPage() {
  const router = useRouter();
  const [navigating, startNavigation] = useTransition();
  const { control, handleSubmit, setError, formState } = useForm({
    resolver: zodResolver(registerSchema),
    defaultValues: { name: "", email: "", password: "", confirmPassword: "" },
  });

  const onSubmit = handleSubmit(async ({ name, email, password }) => {
    try {
      await authApi.register({ name, email, password });
    } catch (error) {
      // 409 EMAIL_ALREADY_REGISTERED and 422 both name their fields, so they show under them.
      showFormError(error, setError, {
        name: "name",
        email: "email",
        password: "password",
      });
      return;
    }
    // Registering doesn't log in (no cookies): the user logs in next.
    toast.success("Account created. Check your email to verify.");
    startNavigation(() => router.push("/login"));
  });

  return (
    <AuthCard
      title="Create an account"
      description="We'll email you a link to verify your address."
      footer={
        <p>
          Already have an account? <TextLink href="/login">Log in</TextLink>
        </p>
      }
    >
      <form onSubmit={onSubmit} noValidate>
        <FieldGroup>
          <TextField
            control={control}
            name="name"
            label="Name"
            autoComplete="name"
          />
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
            autoComplete="new-password"
            description={PASSWORD_RULES}
          />
          <TextField
            control={control}
            name="confirmPassword"
            label="Confirm password"
            type="password"
            autoComplete="new-password"
          />
          <LoadingButton
            type="submit"
            pending={formState.isSubmitting || navigating}
          >
            Create account
          </LoadingButton>
        </FieldGroup>
      </form>
    </AuthCard>
  );
}
