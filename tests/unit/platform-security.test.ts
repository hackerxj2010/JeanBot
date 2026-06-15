import { describe, expect, it } from "vitest";
import { safeCompare } from "../../packages/platform/src/index.ts";

describe("safeCompare", () => {
  it("should return true for identical strings", () => {
    expect(safeCompare("same", "same")).toBe(true);
    expect(safeCompare("", "")).toBe(true);
    expect(safeCompare("very-long-string-that-is-exactly-the-same", "very-long-string-that-is-exactly-the-same")).toBe(true);
  });

  it("should return false for different strings", () => {
    expect(safeCompare("a", "b")).toBe(false);
    expect(safeCompare("same", "different")).toBe(false);
    expect(safeCompare("same", "sam")).toBe(false);
  });

  it("should return false for undefined inputs", () => {
    expect(safeCompare(undefined, "some")).toBe(false);
    expect(safeCompare("some", undefined)).toBe(false);
    expect(safeCompare(undefined, undefined)).toBe(false);
  });

  it("should handle different lengths", () => {
    expect(safeCompare("abc", "abcd")).toBe(false);
    expect(safeCompare("abcd", "abc")).toBe(false);
  });
});
