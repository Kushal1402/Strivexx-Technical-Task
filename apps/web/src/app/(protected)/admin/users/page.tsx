"use client";

import { useEffect, useState } from "react";
import { Forbidden } from "@/components/auth/forbidden";
import { PageHeader } from "@/components/layout/page-header";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { adminApi } from "@/lib/api-client";
import { formatDate } from "@/lib/format";
import { errorMessage } from "@/lib/problem";
import type { UserPage } from "@/lib/types";
import { useAuthStore } from "@/stores/auth-store";

// B2. The role check here only decides what to show; the API answers 403 to non-admins anyway.
export default function AdminUsersPage() {
  const isAdmin = useAuthStore((state) => state.user?.role === "admin");
  return (
    <>
      <PageHeader title="Users" description="Everyone with an account." />
      {isAdmin ? <UsersTable /> : <Forbidden />}
    </>
  );
}

// Only rendered for admins, so a regular user never calls the API.
function UsersTable() {
  const [page, setPage] = useState(1);
  const [result, setResult] = useState<UserPage | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let ignore = false;
    adminApi.listUsers(page).then(
      (data) => {
        if (!ignore) setResult(data);
      },
      (failure: unknown) => {
        if (!ignore) setError(errorMessage(failure));
      },
    );
    return () => {
      ignore = true;
    };
  }, [page]);

  function goToPage(next: number) {
    setError(null);
    setPage(next);
  }

  if (error) {
    // e.g. EMAIL_NOT_VERIFIED for an admin who hasn't verified yet.
    return (
      <Alert variant="destructive">
        <AlertTitle>Couldn&apos;t load users</AlertTitle>
        <AlertDescription>{error}</AlertDescription>
      </Alert>
    );
  }
  if (result === null) {
    return <Skeleton className="h-64 w-full" aria-busy="true" />;
  }

  // The previous page stays on screen while the next one loads.
  const loading = result.page !== page;
  const totalPages = Math.max(1, Math.ceil(result.total / result.page_size));

  return (
    <Card>
      <CardContent className="gap-4">
        <Table aria-busy={loading}>
          <TableHeader>
            <TableRow>
              <TableHead>Name</TableHead>
              <TableHead>Email</TableHead>
              <TableHead>Role</TableHead>
              <TableHead>Verified</TableHead>
              <TableHead>Created</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {result.items.length === 0 ? (
              <TableRow>
                <TableCell
                  colSpan={5}
                  className="text-center text-muted-foreground"
                >
                  No users on this page.
                </TableCell>
              </TableRow>
            ) : (
              result.items.map((user) => (
                <TableRow key={user.id}>
                  <TableCell>{user.name}</TableCell>
                  <TableCell>{user.email}</TableCell>
                  <TableCell>
                    <Badge
                      variant={user.role === "admin" ? "default" : "secondary"}
                      className="capitalize"
                    >
                      {user.role}
                    </Badge>
                  </TableCell>
                  <TableCell>{user.email_verified ? "Yes" : "No"}</TableCell>
                  <TableCell className="tabular-nums">
                    {formatDate(user.created_at)}
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>

        <nav
          aria-label="Pagination"
          className="flex items-center justify-between gap-4 text-sm"
        >
          <span>
            Page {page} of {totalPages} ({result.total} users)
          </span>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={loading || page <= 1}
              onClick={() => goToPage(page - 1)}
            >
              Previous
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={loading || page >= totalPages}
              onClick={() => goToPage(page + 1)}
            >
              Next
            </Button>
          </div>
        </nav>
      </CardContent>
    </Card>
  );
}
