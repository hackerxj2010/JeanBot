import { rm } from "node:fs/promises";
import path from "node:path";
import { describe, expect, it, beforeEach } from "vitest";
import { LocalJsonStore } from "../../packages/documents/src/index.js";
import fs from "node:fs";

describe("LocalJsonStore Security", () => {
  const testBaseDir = path.resolve("tmp", "security-test-store");

  beforeEach(async () => {
    await rm(testBaseDir, { recursive: true, force: true });
  });

  it("should prevent path traversal when writing", () => {
    const store = new LocalJsonStore(testBaseDir);
    // Attempting to write outside the base directory
    const traversalKey = "../traversal-test";
    const value = { hacked: true };

    expect(() => store.write(traversalKey, value)).toThrow(/traversal/i);

    const outsidePath = path.resolve(testBaseDir, "..", "traversal-test.json");
    expect(fs.existsSync(outsidePath)).toBe(false);
  });

  it("should prevent path traversal via absolute-like paths", () => {
    const store = new LocalJsonStore(testBaseDir);
    const traversalKey = "/etc/passwd";
    store.write(traversalKey, { test: 1 });

    expect(fs.existsSync("/etc/passwd.json")).toBe(false);
  });

  it("should throw error for path traversal attempts", () => {
      const store = new LocalJsonStore(testBaseDir);
      const traversalKey = "../../../tmp/danger";

      // We want it to throw or at least NOT write outside.
      // Given the requirement of being a "security fix", making it throw is safer.
      expect(() => store.write(traversalKey, { danger: true })).toThrow(/traversal/i);
  });
});
