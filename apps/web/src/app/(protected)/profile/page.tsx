"use client";

import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { formatDate } from "@/lib/format";
import { useAuthStore } from "@/stores/auth-store";

// R6. No fetch: the (protected) layout only renders pages once the store holds the user from
// GET /users/me, so loading and errors are already handled there.
export default function ProfilePage() {
  const user = useAuthStore((state) => state.user);
  if (!user) return null;

  return (
    <>
      <PageHeader title="Profile" description="Your account details." />
      <Card>
        <CardContent>
          <dl className="grid gap-x-8 gap-y-4 sm:grid-cols-[12rem_1fr]">
            <dt className="text-muted-foreground">Name</dt>
            <dd>{user.name}</dd>
            <dt className="text-muted-foreground">Email</dt>
            <dd className="break-all">{user.email}</dd>
            <dt className="text-muted-foreground">Role</dt>
            <dd>
              <Badge variant="secondary" className="capitalize">
                {user.role}
              </Badge>
            </dd>
            <dt className="text-muted-foreground">Account created</dt>
            <dd>{formatDate(user.created_at)}</dd>
            <dt className="text-muted-foreground">Email status</dt>
            <dd>
              {user.email_verified ? (
                <Badge variant="secondary">Verified</Badge>
              ) : (
                <Badge variant="outline">Not verified</Badge>
              )}
            </dd>
          </dl>
        </CardContent>
      </Card>
    </>
  );
}
