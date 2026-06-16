import { describe, expect, it } from "vitest";
import { safeCompare } from "../../packages/platform/src/index.js";

describe("safeCompare", () => {
  it("returns true for identical strings", () => {
    expect(safeCompare("hello world", "hello world")).toBe(true);
    expect(safeCompare("", "")).toBe(true);
    expect(safeCompare("a".repeat(1000), "a".repeat(1000))).toBe(true);
  });

  it("returns false for different strings of same length", () => {
    expect(safeCompare("hello world", "hello worle")).toBe(false);
    expect(safeCompare("abc", "abd")).toBe(false);
  });

  it("returns false for different strings of different lengths", () => {
    expect(safeCompare("hello", "hello world")).toBe(false);
    expect(safeCompare("hello world", "hello")).toBe(false);
    expect(safeCompare("", "non-empty")).toBe(false);
  });

  it("handles special characters and encodings", () => {
    expect(safeCompare("🔥", "🔥")).toBe(true);
    expect(safeCompare("🔥", "💧")).toBe(false);
    expect(safeCompare("\0", "\0")).toBe(true);
  });
});

import { assertInternalRequest } from "../../packages/platform/src/index.js";

describe("assertInternalRequest", () => {
  const token = "test-token";

  it("does not throw for valid token header", () => {
    expect(() =>
      assertInternalRequest({ "x-jeanbot-internal-token": token }, token)
    ).not.toThrow();
  });

  it("does not throw for valid token in array header", () => {
    expect(() =>
      assertInternalRequest({ "x-jeanbot-internal-token": [token] }, token)
    ).not.toThrow();
  });

  it("throws for missing header", () => {
    expect(() =>
      assertInternalRequest({}, token)
    ).toThrow("Unauthorized internal service request.");
  });

  it("throws for invalid token", () => {
    expect(() =>
      assertInternalRequest({ "x-jeanbot-internal-token": "wrong" }, token)
    ).toThrow("Unauthorized internal service request.");
  });
});
