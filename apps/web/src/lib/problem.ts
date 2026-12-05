import type { ProblemDetail } from "@/lib/types";

const GENERIC_DETAIL = "Something went wrong. Please try again.";
const NETWORK_DETAIL =
  "Can't reach the server. Check your connection and try again.";

// Every failed API call becomes one of these, so pages branch on `code`, never on message text.
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly detail: string;
  // Field name → message, from the problem body's `errors` (validation and field errors).
  readonly fieldErrors: Record<string, string>;
  // Seconds from the Retry-After header (429 responses), otherwise null.
  readonly retryAfter: number | null;

  constructor(
    status: number,
    code: string,
    detail: string,
    fieldErrors: Record<string, string> = {},
    retryAfter: number | null = null,
  ) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.detail = detail;
    this.fieldErrors = fieldErrors;
    this.retryAfter = retryAfter;
  }
}

// True when `error` is an ApiError with this code.
export function hasCode(error: unknown, code: string): error is ApiError {
  return error instanceof ApiError && error.code === code;
}

// The text to show the user for any failure: the API's detail, or the generic message for
// anything that isn't an ApiError (E29).
export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.detail : GENERIC_DETAIL;
}

export function networkError(): ApiError {
  return new ApiError(0, "NETWORK_ERROR", NETWORK_DETAIL);
}

// Builds an ApiError from a non-2xx response. A body that isn't a problem document (for example
// an HTML error page when the API is down) still gives a generic, friendly ApiError.
export async function parseProblem(response: Response): Promise<ApiError> {
  const problem = await readProblem(response);
  const fieldErrors = Object.fromEntries(
    (problem?.errors ?? []).map((error) => [error.field, error.message]),
  );
  return new ApiError(
    response.status,
    problem?.code ?? "UNKNOWN_ERROR",
    problem?.detail ?? GENERIC_DETAIL,
    fieldErrors,
    parseRetryAfter(response.headers.get("Retry-After")),
  );
}

async function readProblem(response: Response): Promise<ProblemDetail | null> {
  const contentType = response.headers.get("Content-Type") ?? "";
  if (!contentType.includes("json")) return null;
  try {
    return (await response.json()) as ProblemDetail;
  } catch {
    return null;
  }
}

// The API sends Retry-After as whole seconds.
function parseRetryAfter(value: string | null): number | null {
  if (value === null) return null;
  const seconds = Number(value);
  return Number.isInteger(seconds) && seconds >= 0 ? seconds : null;
}
