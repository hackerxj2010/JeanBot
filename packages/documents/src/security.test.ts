import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { LocalJsonStore } from "./index.js";
import path from "node:path";
import fs from "node:fs";

describe("LocalJsonStore Security", () => {
  const baseDir = "./test-store";

  beforeEach(() => {
    if (fs.existsSync(baseDir)) {
      fs.rmSync(baseDir, { recursive: true, force: true });
    }
  });

  afterEach(() => {
    if (fs.existsSync(baseDir)) {
      fs.rmSync(baseDir, { recursive: true, force: true });
    }
    const traversalFile = path.resolve(baseDir, "../traversal-test.json");
    if (fs.existsSync(traversalFile)) {
        fs.unlinkSync(traversalFile);
    }
  });

  it("should not allow path traversal via .. in key", () => {
    const store = new LocalJsonStore(baseDir);
    const traversalKey = "../traversal-test";

    // This should ideally throw or at least not write outside baseDir
    try {
        store.write(traversalKey, { pwned: true });
    } catch (_e) {
        // If it throws, that's also a form of protection
    }

    const traversalFile = path.resolve(baseDir, "../traversal-test.json");
    expect(fs.existsSync(traversalFile)).toBe(false);
  });

  it("should block absolute path traversal", () => {
    const store = new LocalJsonStore(baseDir);
    const absoluteTraversalKey = path.resolve("/tmp/traversal-test");

    expect(() => {
        store.write(absoluteTraversalKey, { pwned: true });
    }).toThrow();
  });

  it("should allow deep keys within base directory", () => {
    const store = new LocalJsonStore(baseDir);
    const deepKey = "deep/nested/key";

    store.write(deepKey, { success: true });

    const record = store.read(deepKey);
    expect(record).toEqual({ success: true });
  });
});
