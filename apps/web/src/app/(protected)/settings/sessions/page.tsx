"use client";

import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/layout/page-header";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { LoadingButton } from "@/components/ui/loading-button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { sessionsApi } from "@/lib/api-client";
import { formatDateTime, shortenUserAgent } from "@/lib/format";
import { errorMessage } from "@/lib/problem";
import type { SessionInfo } from "@/lib/types";
import { useAuthStore } from "@/stores/auth-store";

// The action that is running: a session id (Revoke), "others" or "all". One at a time, so
// every button is disabled while any of them runs.
type Action = string | null;

// D-17: every signed-in device, with ways to end them.
export default function SessionsPage() {
  const logout = useAuthStore((state) => state.logout);
  const [sessions, setSessions] = useState<SessionInfo[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [running, setRunning] = useState<Action>(null);

  const load = useCallback(
    () =>
      sessionsApi.list().then(
        (list) => {
          setSessions(list);
          setLoadError(null);
        },
        (error: unknown) => setLoadError(errorMessage(error)),
      ),
    [],
  );

  useEffect(() => {
    load();
  }, [load]);

  // Revoke one device, or all the others; then show the list as it is now.
  async function endSessions(
    action: string,
    request: () => Promise<void>,
    success: string,
  ) {
    setRunning(action);
    try {
      await request();
      toast.success(success);
    } catch (error) {
      // e.g. 404 when that device had already logged out; the reload below drops it.
      toast.error(errorMessage(error));
    }
    await load();
    setRunning(null);
  }

  // "Log out all devices" = end the others, then log out here (HANDOVER §7.6). After logout()
  // the (protected) layout sends this tab to /login.
  async function logOutEverywhere() {
    if (!window.confirm("Log out of every device, including this one?")) {
      return;
    }
    setRunning("all");
    try {
      await sessionsApi.revokeOthers();
      await logout();
      toast.success("Logged out of all devices.");
    } catch (error) {
      toast.error(errorMessage(error));
      setRunning(null);
    }
  }

  const otherDevices = sessions?.filter((session) => !session.current) ?? [];

  return (
    <>
      <PageHeader
        title="Sessions"
        description="Devices where your account is signed in."
      />

      {loadError ? (
        <Alert variant="destructive">
          <AlertTitle>Couldn&apos;t load your sessions</AlertTitle>
          <AlertDescription>
            <p>{loadError}</p>
            <Button variant="outline" size="sm" onClick={load}>
              Try again
            </Button>
          </AlertDescription>
        </Alert>
      ) : (
        <Card>
          <CardContent>
            <SessionsTable
              sessions={sessions}
              running={running}
              onRevoke={(session) =>
                endSessions(
                  session.id,
                  () => sessionsApi.revoke(session.id),
                  "That device was logged out.",
                )
              }
            />
          </CardContent>
        </Card>
      )}

      <div className="flex flex-wrap gap-2">
        <LoadingButton
          variant="outline"
          pending={running === "others"}
          disabled={running !== null || otherDevices.length === 0}
          onClick={() =>
            endSessions(
              "others",
              sessionsApi.revokeOthers,
              "Logged out of all other devices.",
            )
          }
        >
          Log out other devices
        </LoadingButton>
        <LoadingButton
          variant="destructive"
          pending={running === "all"}
          disabled={running !== null || sessions === null}
          onClick={logOutEverywhere}
        >
          Log out all devices
        </LoadingButton>
      </div>
    </>
  );
}

function SessionsTable({
  sessions,
  running,
  onRevoke,
}: {
  sessions: SessionInfo[] | null;
  running: Action;
  onRevoke: (session: SessionInfo) => void;
}) {
  return (
    <Table aria-busy={sessions === null}>
      <TableHeader>
        <TableRow>
          <TableHead>Device</TableHead>
          <TableHead>IP address</TableHead>
          <TableHead>Signed in</TableHead>
          <TableHead>Last active</TableHead>
          <TableHead>
            <span className="sr-only">Actions</span>
          </TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {sessions === null ? (
          <TableRow>
            <TableCell colSpan={5}>
              <Skeleton className="h-16 w-full" />
            </TableCell>
          </TableRow>
        ) : sessions.length === 0 ? (
          <TableRow>
            <TableCell
              colSpan={5}
              className="text-center text-muted-foreground"
            >
              No active sessions.
            </TableCell>
          </TableRow>
        ) : (
          sessions.map((session) => {
            const device = shortenUserAgent(session.user_agent);
            return (
              <TableRow key={session.id}>
                <TableCell>
                  <span className="flex items-center gap-2">
                    {device}
                    {session.current && (
                      <Badge variant="secondary">This device</Badge>
                    )}
                  </span>
                </TableCell>
                <TableCell>{session.ip_address ?? "Unknown"}</TableCell>
                <TableCell className="tabular-nums">
                  {formatDateTime(session.created_at)}
                </TableCell>
                <TableCell className="tabular-nums">
                  {formatDateTime(session.last_used_at)}
                </TableCell>
                <TableCell className="text-right">
                  {/* This device logs out from the user menu instead. */}
                  {!session.current && (
                    <LoadingButton
                      variant="outline"
                      size="sm"
                      pending={running === session.id}
                      disabled={running !== null}
                      aria-label={`Revoke ${device} session`}
                      onClick={() => onRevoke(session)}
                    >
                      Revoke
                    </LoadingButton>
                  )}
                </TableCell>
              </TableRow>
            );
          })
        )}
      </TableBody>
    </Table>
  );
}
