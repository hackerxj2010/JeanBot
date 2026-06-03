import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { LocalJsonStore } from "./index";
import { rmSync, existsSync, writeFileSync, mkdirSync, readFileSync } from "node:fs";
import path from "node:path";

describe("LocalJsonStore Security", () => {
  const testDir = path.resolve("tmp-test-store");

  beforeEach(() => {
    if (existsSync(testDir)) {
      rmSync(testDir, { recursive: true, force: true });
    }
    mkdirSync(testDir, { recursive: true });
  });

  afterEach(() => {
    if (existsSync(testDir)) {
      rmSync(testDir, { recursive: true, force: true });
    }
  });

  it("should not allow path traversal via '..' in keys for reading", () => {
    const store = new LocalJsonStore<Record<string, string>>(testDir);
    const secretFile = path.resolve("tmp-secret.json");
    writeFileSync(secretFile, JSON.stringify({ secret: "stolen" }), "utf8");

    try {
      const relativePathToSecret = path.relative(testDir, secretFile);
      const key = relativePathToSecret.replace(".json", "");

      const data = store.read(key);
      expect(data).toBeUndefined();
    } finally {
      if (existsSync(secretFile)) {
        rmSync(secretFile);
      }
    }
  });

  it("should not allow path traversal via '..' in keys for writing", () => {
    const store = new LocalJsonStore<Record<string, string>>(testDir);
    const targetFile = path.resolve("tmp-overwrite.json");
    writeFileSync(targetFile, JSON.stringify({ original: "true" }), "utf8");

    try {
      const relativePathToTarget = path.relative(testDir, targetFile);
      const key = relativePathToTarget.replace(".json", "");

      // If the fix throws, that's also fine, but it shouldn't overwrite the file.
      try {
        store.write(key, { overwritten: "true" });
      } catch (_e) {
        // Expected if we throw on traversal
      }

      const content = JSON.parse(readFileSync(targetFile, "utf8"));
      expect(content.original).toBe("true");
      expect(content.overwritten).toBeUndefined();
    } finally {
      if (existsSync(targetFile)) {
        rmSync(targetFile);
      }
    }
  });

  it("should disallow absolute paths as keys", () => {
    const store = new LocalJsonStore<Record<string, unknown>>(testDir);
    const key = path.resolve(testDir, "oops");

    expect(() => store.read(key)).toThrow();
    expect(() => store.write(key, {})).toThrow();
  });
});
