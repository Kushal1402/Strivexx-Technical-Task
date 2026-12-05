import type { FieldValues, Path, UseFormSetError } from "react-hook-form";
import { toast } from "sonner";
import { ApiError, errorMessage } from "@/lib/problem";

// How every form reports a failed submit (§8.6): the API's field errors go under the matching
// inputs, anything else becomes a toast. `fields` maps the API's field names to the form's,
// because they can differ (the reset form's `password` is the API's `new_password`).
export function showFormError<T extends FieldValues>(
  error: unknown,
  setError: UseFormSetError<T>,
  fields: Partial<Record<string, Path<T>>>,
): void {
  const apiFieldErrors =
    error instanceof ApiError ? Object.entries(error.fieldErrors) : [];

  let shown = 0;
  for (const [apiField, message] of apiFieldErrors) {
    const field = fields[apiField];
    if (!field) continue;
    setError(field, { message }, { shouldFocus: shown === 0 });
    shown += 1;
  }
  if (shown === 0) toast.error(errorMessage(error));
}
