import { describe, expect, it } from "vitest";
import { getSafeRedirectPath } from "@/lib/supabase";

describe("Phase 2–4 Security & Navigation Helpers", () => {
  it("allows safe relative redirect paths and blocks open redirects", () => {
    expect(getSafeRedirectPath("/app/subjects")).toBe("/app/subjects");
    expect(getSafeRedirectPath("/app/documents?status=ready")).toBe(
      "/app/documents?status=ready"
    );
    expect(getSafeRedirectPath("https://evil.example/phish")).toBe("/app");
    expect(getSafeRedirectPath("//evil.example/phish")).toBe("/app");
    expect(getSafeRedirectPath("/\\other.example")).toBe("/app");
    expect(getSafeRedirectPath("/a/..//other.example")).toBe("/app");
    expect(getSafeRedirectPath(null)).toBe("/app");
  });
});
