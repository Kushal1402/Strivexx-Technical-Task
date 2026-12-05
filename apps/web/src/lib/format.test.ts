import { describe, expect, it } from "vitest";
import { formatWaitMinutes } from "@/lib/format";

describe("formatWaitMinutes (rate-limit message)", () => {
  it.each([
    [0, "1 minute"],
    [30, "1 minute"],
    [60, "1 minute"],
    [61, "2 minutes"],
    [540, "9 minutes"],
  ])("formats %i seconds as %j", (seconds, text) => {
    expect(formatWaitMinutes(seconds)).toBe(text);
  });
});
