import { describe, expect, it } from "vitest";
import { safeCompare } from "../../packages/platform/src/index.js";

describe("safeCompare", () => {
  it("returns true for identical strings", () => {
    expect(safeCompare("same", "same")).toBe(true);
    expect(safeCompare("", "")).toBe(true);
    expect(safeCompare("long-string-with-special-characters-!@#$%", "long-string-with-special-characters-!@#$%" )).toBe(true);
  });

  it("returns false for different strings of same length", () => {
    expect(safeCompare("abc", "abd")).toBe(false);
    expect(safeCompare("123", "456")).toBe(false);
  });

  it("returns false for different strings of different length", () => {
    expect(safeCompare("abc", "abcd")).toBe(false);
    expect(safeCompare("short", "much-longer-string")).toBe(false);
    expect(safeCompare("", "something")).toBe(false);
  });

  it("is case sensitive", () => {
    expect(safeCompare("CaseSensitive", "casesensitive")).toBe(false);
  });

  it("handles non-string inputs", () => {
    expect(safeCompare(undefined, "")).toBe(true);
    expect(safeCompare(null, "")).toBe(true);
    expect(safeCompare(123, "123")).toBe(true);
    expect(safeCompare({}, "[object Object]")).toBe(true);
  });
});
