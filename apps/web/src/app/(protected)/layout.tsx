"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { toast } from "sonner";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/lib/problem";
import { loginPath } from "@/lib/safe-redirect";
import { useAuthStore } from "@/stores/auth-store";

// Client-side guard (D-07): proxy.ts only saw a hint cookie, so ask the API who is logged in
// before showing anything. A dead session ends up "unauthenticated" and goes to /login.
export default function ProtectedLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const status = useAuthStore((state) => state.status);
  const bootstrap = useAuthStore((state) => state.bootstrap);

  useEffect(() => {
    // Only a server or network failure lands here (a 401 just sets "unauthenticated").
    bootstrap().catch((error: unknown) => {
      toast.error(
        error instanceof ApiError ? error.detail : "Something went wrong.",
      );
    });
  }, [bootstrap]);

  useEffect(() => {
    if (status === "unauthenticated") {
      router.replace(
        loginPath(window.location.pathname + window.location.search),
      );
    }
  }, [status, router]);

  if (status !== "authenticated") return <FullPageSkeleton />;
  return children;
}

function FullPageSkeleton() {
  return (
    <div
      className="mx-auto flex w-full max-w-5xl flex-col gap-6 p-6"
      aria-busy="true"
    >
      <Skeleton className="h-10 w-full" />
      <Skeleton className="h-8 w-48" />
      <div className="grid gap-4 sm:grid-cols-2">
        <Skeleton className="h-28" />
        <Skeleton className="h-28" />
        <Skeleton className="h-28" />
        <Skeleton className="h-28" />
      </div>
    </div>
  );
}
