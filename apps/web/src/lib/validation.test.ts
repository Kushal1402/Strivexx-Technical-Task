import { describe, expect, it } from "vitest";
import {
  emailSchema,
  forgotPasswordSchema,
  loginSchema,
  passwordSchema,
  PASSWORDS_DO_NOT_MATCH,
  registerSchema,
  resetPasswordSchema,
} from "@/lib/validation";

function firstMessage(result: {
  success: boolean;
  error?: { issues: { message: string }[] };
}) {
  return result.error?.issues[0]?.message;
}

describe("passwordSchema (D-09)", () => {
  it.each([
    ["short1", "Password must be at least 8 characters"],
    [`a1${"x".repeat(71)}`, "Password must be at most 72 characters"],
    ["12345678", "Password must contain a letter"],
    ["abcdefgh", "Password must contain a number"],
  ])("rejects %j with %j", (password, message) => {
    expect(firstMessage(passwordSchema.safeParse(password))).toBe(message);
  });

  it("accepts 8 and 72 characters with a letter and a number, without trimming", () => {
    expect(passwordSchema.safeParse("abcdefg1").success).toBe(true);
    expect(passwordSchema.safeParse(`a1${"x".repeat(70)}`).success).toBe(true);
    expect(passwordSchema.parse(" pass word 1 ")).toBe(" pass word 1 ");
  });
});

describe("emailSchema", () => {
  it("trims and lower-cases like the API", () => {
    expect(emailSchema.parse("  Jane@Example.COM ")).toBe("jane@example.com");
  });
});

describe("confirm password", () => {
  it("reports a mismatch under confirmPassword", () => {
    const result = resetPasswordSchema.safeParse({
      password: "abcdefg1",
      confirmPassword: "abcdefg2",
    });

    expect(result.success).toBe(false);
    expect(result.error?.issues).toEqual([
      expect.objectContaining({
        path: ["confirmPassword"],
        message: PASSWORDS_DO_NOT_MATCH,
      }),
    ]);
  });

  it("accepts matching passwords in the register form", () => {
    const result = registerSchema.safeParse({
      name: "  Jane  ",
      email: "jane@example.com",
      password: "abcdefg1",
      confirmPassword: "abcdefg1",
    });

    expect(result.success).toBe(true);
    expect(result.data?.name).toBe("Jane");
  });
});

describe("loginSchema", () => {
  it("accepts any non-empty password, so older passwords still work", () => {
    const result = loginSchema.safeParse({
      email: " Jane@Example.com ",
      password: "short",
    });

    expect(result.success).toBe(true);
    expect(result.data?.email).toBe("jane@example.com");
  });

  it("requires a password", () => {
    const result = loginSchema.safeParse({
      email: "jane@example.com",
      password: "",
    });

    expect(firstMessage(result)).toBe("Password is required");
  });
});

describe("forgotPasswordSchema", () => {
  it("rejects a malformed email", () => {
    expect(
      firstMessage(forgotPasswordSchema.safeParse({ email: "jane@" })),
    ).toBe("Enter a valid email address");
  });
});
