"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ResendVerificationButton } from "@/components/auth/resend-verification-button";
import { PageHeader } from "@/components/layout/page-header";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { dashboardApi } from "@/lib/api-client";
import { formatDate, formatDateTime } from "@/lib/format";
import { errorMessage, hasCode } from "@/lib/problem";
import type { Dashboard } from "@/lib/types";
import { useAuthStore } from "@/stores/auth-store";

type DashboardState =
  | { status: "loading" }
  | { status: "ready"; data: Dashboard }
  | { status: "unverified" }
  | { status: "failed"; message: string };

export default function DashboardPage() {
  const user = useAuthStore((state) => state.user);
  const emailVerified = user?.email_verified;
  const [state, setState] = useState<DashboardState>({ status: "loading" });

  // Fetched again when the store learns the email was verified (Resend's 409), which unlocks
  // the page without a reload.
  useEffect(() => {
    let ignore = false;
    dashboardApi
      .get()
      .then((data) => {
        if (!ignore) setState({ status: "ready", data });
      })
      .catch((error: unknown) => {
        if (ignore) return;
        // D-11: the API keeps the dashboard for verified users only.
        setState(
          hasCode(error, "EMAIL_NOT_VERIFIED")
            ? { status: "unverified" }
            : { status: "failed", message: errorMessage(error) },
        );
      });
    return () => {
      ignore = true;
    };
  }, [emailVerified]);

  return (
    <>
      <PageHeader
        title="Dashboard"
        description={user ? `Welcome back, ${user.name}.` : undefined}
      />
      <DashboardBody state={state} />
    </>
  );
}

function DashboardBody({ state }: { state: DashboardState }) {
  switch (state.status) {
    case "loading":
      return (
        <div className="grid gap-4 sm:grid-cols-2" aria-busy="true">
          <Skeleton className="h-28" />
          <Skeleton className="h-28" />
          <Skeleton className="h-28" />
          <Skeleton className="h-28" />
        </div>
      );
    case "unverified":
      return (
        <Card>
          <CardHeader>
            <CardTitle>Verify your email to unlock the dashboard</CardTitle>
            <CardDescription>
              Open the link we emailed you. If it expired or never arrived, send
              a new one.
            </CardDescription>
          </CardHeader>
          <CardContent className="items-start">
            <ResendVerificationButton />
          </CardContent>
        </Card>
      );
    case "failed":
      return (
        <Alert variant="destructive">
          <AlertTitle>Couldn&apos;t load the dashboard</AlertTitle>
          <AlertDescription>{state.message}</AlertDescription>
        </Alert>
      );
    case "ready": {
      const { data } = state;
      return (
        <div className="grid gap-4 sm:grid-cols-2">
          <StatCard
            label="Member since"
            value={formatDate(data.member_since)}
          />
          <StatCard
            label="Email"
            value="Verified"
            note={
              data.email_verified_at
                ? `On ${formatDate(data.email_verified_at)}`
                : undefined
            }
          />
          <StatCard
            label="Active sessions"
            value={String(data.active_sessions)}
            note={<Link href="/settings/sessions">Manage sessions</Link>}
          />
          <StatCard
            label="Previous login"
            value={
              data.previous_login_at
                ? formatDateTime(data.previous_login_at)
                : "This is your first login"
            }
          />
        </div>
      );
    }
  }
}

function StatCard({
  label,
  value,
  note,
}: {
  label: string;
  value: string;
  note?: React.ReactNode;
}) {
  return (
    <Card>
      <CardHeader>
        <CardDescription>{label}</CardDescription>
        <CardTitle className="text-xl">{value}</CardTitle>
      </CardHeader>
      {note && (
        <CardContent className="text-muted-foreground [&_a]:underline [&_a]:underline-offset-4">
          {note}
        </CardContent>
      )}
    </Card>
  );
}
