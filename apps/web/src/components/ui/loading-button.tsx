import { Loader2Icon } from "lucide-react";
import { Button } from "@/components/ui/button";

// A Button that is disabled and shows a spinner while its action runs, so a double click can't
// send the request twice (E28).
export function LoadingButton({
  pending,
  disabled,
  children,
  ...props
}: React.ComponentProps<typeof Button> & { pending: boolean }) {
  return (
    <Button disabled={pending || disabled} aria-busy={pending} {...props}>
      {pending && <Loader2Icon className="animate-spin" aria-hidden="true" />}
      {children}
    </Button>
  );
}
