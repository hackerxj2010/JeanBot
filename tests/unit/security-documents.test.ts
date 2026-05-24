import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { LocalJsonStore } from "../../packages/documents/src/index.js";
import { rmSync, mkdirSync, writeFileSync, existsSync } from "node:fs";
import path from "node:path";

describe("LocalJsonStore Security", () => {
  const baseDir = path.resolve("tmp/test-store");
  let store: LocalJsonStore<any>;

  beforeEach(() => {
    if (existsSync(baseDir)) {
      rmSync(baseDir, { recursive: true, force: true });
    }
    mkdirSync(baseDir, { recursive: true });
    store = new LocalJsonStore(baseDir);
  });

  afterEach(() => {
    if (existsSync(baseDir)) {
      rmSync(baseDir, { recursive: true, force: true });
    }
  });

  it("should throw error for path traversal in read()", () => {
    const traversalKey = "../outside/secret";
    expect(() => store.read(traversalKey)).toThrow(/Path traversal segments are not allowed/);
  });

  it("should throw error for path traversal in write()", () => {
    const traversalKey = "../outside-write/malicious";
    expect(() => store.write(traversalKey, { hacked: true })).toThrow(/Path traversal segments are not allowed/);
  });

  it("should allow deep keys that do not traverse", () => {
    const deepKey = "deep/nested/file";
    store.write(deepKey, { data: "safe" });
    expect(store.read(deepKey)).toEqual({ data: "safe" });

    const filePath = path.join(baseDir, "deep/nested/file.json");
    expect(existsSync(filePath)).toBe(true);
  });
});
