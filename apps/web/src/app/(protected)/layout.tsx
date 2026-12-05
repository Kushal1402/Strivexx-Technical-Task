"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { toast } from "sonner";
import { UnverifiedBanner } from "@/components/auth/unverified-banner";
import { MainNav } from "@/components/layout/main-nav";
import { UserMenu } from "@/components/layout/user-menu";
import { Skeleton } from "@/components/ui/skeleton";
import { errorMessage } from "@/lib/problem";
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
    bootstrap().catch((error: unknown) => toast.error(errorMessage(error)));
  }, [bootstrap]);

  // Every way of losing the user ends here: no session on load, Logout in the user menu, "Log out
  // all devices", or the Back button after a logout (E27). The user comes back here after login.
  useEffect(() => {
    if (status === "unauthenticated") {
      router.replace(
        loginPath(window.location.pathname + window.location.search),
      );
    }
  }, [status, router]);

  if (status !== "authenticated") return <FullPageSkeleton />;
  return (
    <>
      <header className="border-b">
        <div className="mx-auto flex w-full max-w-5xl flex-wrap items-center gap-x-6 gap-y-2 px-6 py-3">
          <Link href="/dashboard" className="font-semibold">
            Auth App
          </Link>
          <MainNav />
          <div className="ml-auto">
            <UserMenu />
          </div>
        </div>
      </header>
      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-6 p-6">
        <UnverifiedBanner />
        {children}
      </main>
    </>
  );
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
