import { describe, expect, it } from "vitest";
import { ApiError, parseProblem } from "@/lib/problem";

describe("parseProblem", () => {
  it("maps a problem body to fieldErrors", async () => {
    const response = new Response(
      JSON.stringify({
        type: "about:blank",
        title: "Unprocessable Content",
        status: 422,
        detail: "The request has invalid fields.",
        code: "VALIDATION_ERROR",
        errors: [
          { field: "email", message: "Enter a valid email address" },
          { field: "password", message: "Password must contain a number" },
        ],
        request_id: "req-1",
      }),
      { status: 422, headers: { "Content-Type": "application/problem+json" } },
    );

    const error = await parseProblem(response);

    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(422);
    expect(error.code).toBe("VALIDATION_ERROR");
    expect(error.detail).toBe("The request has invalid fields.");
    expect(error.fieldErrors).toEqual({
      email: "Enter a valid email address",
      password: "Password must contain a number",
    });
    expect(error.retryAfter).toBeNull();
  });

  it("reads retryAfter from the Retry-After header", async () => {
    const response = new Response(
      JSON.stringify({
        status: 429,
        code: "TOO_MANY_ATTEMPTS",
        detail: "Too many failed login attempts. Try again later.",
      }),
      {
        status: 429,
        headers: {
          "Content-Type": "application/problem+json",
          "Retry-After": "540",
        },
      },
    );

    const error = await parseProblem(response);

    expect(error.code).toBe("TOO_MANY_ATTEMPTS");
    expect(error.retryAfter).toBe(540);
    expect(error.fieldErrors).toEqual({});
  });

  it("turns a 500 without a problem body into a generic ApiError (E29)", async () => {
    const response = new Response("<html>Internal Server Error</html>", {
      status: 500,
      headers: { "Content-Type": "text/html" },
    });

    const error = await parseProblem(response);

    expect(error.status).toBe(500);
    expect(error.code).toBe("UNKNOWN_ERROR");
    expect(error.detail).toBe("Something went wrong. Please try again.");
    expect(error.fieldErrors).toEqual({});
  });
});
