import { ShieldAlertIcon } from "lucide-react";
import Link from "next/link";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";

// The 403 page body, for a page the user's role doesn't allow. It is only UX: the API also
// answers 403, so hiding a page is never the protection itself.
export function Forbidden() {
  return (
    <Alert variant="destructive">
      <ShieldAlertIcon aria-hidden="true" />
      <AlertTitle>403: You don&apos;t have access to this page</AlertTitle>
      <AlertDescription>
        <p>
          Only administrators can see it.{" "}
          <Link href="/dashboard">Go to the dashboard</Link>
        </p>
      </AlertDescription>
    </Alert>
  );
}
