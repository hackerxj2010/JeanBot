import path from "node:path";
import { existsSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { LocalJsonStore } from "../../packages/documents/src/index.js";

describe("LocalJsonStore Security", () => {
  const baseDir = path.resolve("tmp-test-store");

  beforeEach(() => {
    if (existsSync(baseDir)) rmSync(baseDir, { recursive: true, force: true });
    mkdirSync(baseDir, { recursive: true });
  });

  afterEach(() => {
    if (existsSync(baseDir)) rmSync(baseDir, { recursive: true, force: true });
  });

  it("should prevent path traversal when reading", () => {
    const store = new LocalJsonStore(baseDir);
    const secretDir = path.resolve("tmp-test-secret");
    if (existsSync(secretDir)) rmSync(secretDir, { recursive: true, force: true });
    mkdirSync(secretDir, { recursive: true });
    writeFileSync(path.join(secretDir, "sensitive.json"), JSON.stringify({ secret: "password123" }));

    try {
      expect(() => {
        store.read("../tmp-test-secret/sensitive");
      }).toThrow(/Access denied/);
    } finally {
      rmSync(secretDir, { recursive: true, force: true });
    }
  });

  it("should prevent path traversal when writing", () => {
    const store = new LocalJsonStore(baseDir);
    const secretDir = path.resolve("tmp-test-secret-write");
    if (existsSync(secretDir)) rmSync(secretDir, { recursive: true, force: true });
    mkdirSync(secretDir, { recursive: true });

    try {
      expect(() => {
        store.write("../tmp-test-secret-write/traversed", { data: "malicious" });
      }).toThrow(/Access denied/);

      const leakedFile = path.join(secretDir, "traversed.json");
      expect(existsSync(leakedFile)).toBe(false);
    } finally {
      rmSync(secretDir, { recursive: true, force: true });
    }
  });

  it("should allow deep keys within the base directory", () => {
    const store = new LocalJsonStore<{ foo: string }>(baseDir);
    store.write("deep/nesting/test", { foo: "bar" });

    const result = store.read("deep/nesting/test");
    expect(result).toEqual({ foo: "bar" });

    const filePath = path.join(baseDir, "deep", "nesting", "test.json");
    expect(existsSync(filePath)).toBe(true);
  });

  it("should handle keys with backslashes correctly", () => {
    const store = new LocalJsonStore<{ foo: string }>(baseDir);
    // Even on Linux, we want to ensure backslashes in keys don't bypass security if they are treated as literal chars or separators
    expect(() => {
        store.read("..\\tmp-test-secret\\sensitive");
    }).toThrow(/Access denied/);
  });
});
