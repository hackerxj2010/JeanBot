import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { LocalJsonStore } from "./index.js";
import path from "node:path";
import fs from "node:fs";

describe("LocalJsonStore Security", () => {
  const baseDir = path.resolve("tmp/security-test-store");

  beforeEach(() => {
    if (fs.existsSync(baseDir)) {
      fs.rmSync(baseDir, { recursive: true, force: true });
    }
  });

  afterEach(() => {
    if (fs.existsSync(baseDir)) {
      fs.rmSync(baseDir, { recursive: true, force: true });
    }
  });

  it("should block absolute paths", () => {
    const store = new LocalJsonStore(baseDir);
    const absolutePath = path.resolve("tmp/leaked.json");
    expect(() => store.write(absolutePath, { leaked: true })).toThrow("Absolute paths are not allowed");
  });

  it("should block relative traversal segments", () => {
    const store = new LocalJsonStore(baseDir);
    expect(() => store.write("../traversal", { leaked: true })).toThrow("Path traversal attempt detected");
    expect(() => store.write("foo/../../traversal", { leaked: true })).toThrow("Path traversal attempt detected");
  });

  it("should filter out '.' and '..' segments safely", () => {
    const store = new LocalJsonStore(baseDir);
    // These should effectively resolve to 'valid.json' inside baseDir
    store.write("./valid", { ok: true });
    expect(fs.existsSync(path.join(baseDir, "valid.json"))).toBe(true);

    store.write("foo/./bar", { ok: true });
    expect(fs.existsSync(path.join(baseDir, "foo/bar.json"))).toBe(true);
  });

  it("should block prefix bypass attempts", () => {
    // If baseDir is /app/tmp/security-test-store
    // We want to make sure it doesn't match /app/tmp/security-test-store-leaked
    const siblingDir = baseDir + "-leaked";
    if (fs.existsSync(siblingDir)) {
      fs.rmSync(siblingDir, { recursive: true, force: true });
    }

    const store = new LocalJsonStore(baseDir);

    // Attempting to use a key that, when joined with baseDir, might try to escape if prefix check is weak
    // baseDir: .../security-test-store
    // key: ../security-test-store-leaked/file
    // resolved: .../security-test-store-leaked/file.json

    expect(() => store.write("../security-test-store-leaked/file", { leaked: true })).toThrow("Path traversal attempt detected");
  });
});
