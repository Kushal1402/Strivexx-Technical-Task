import { describe, expect, it } from "vitest";
import { loginPath, safeRedirect } from "@/lib/safe-redirect";

describe("safeRedirect (E25)", () => {
  it.each([
    "//evil.com",
    "https://evil.com",
    "/\\evil",
    "/\t/evil.com",
    "javascript:alert(1)",
    "dashboard",
    "",
    null,
    undefined,
  ])("rejects %j", (next) => {
    expect(safeRedirect(next)).toBeNull();
  });

  it.each(["/profile?x=1", "/dashboard", "/settings/sessions"])(
    "accepts %j",
    (next) => {
      expect(safeRedirect(next)).toBe(next);
    },
  );
});

describe("loginPath", () => {
  it("encodes the return path", () => {
    expect(loginPath("/profile?x=1")).toBe("/login?next=%2Fprofile%3Fx%3D1");
  });
});
