import { mkdir, rm } from "node:fs/promises";
import fs from "node:fs";
import path from "node:path";
import { describe, expect, it, beforeEach } from "vitest";
import { LocalJsonStore } from "../../packages/documents/src/index.js";

describe("LocalJsonStore", () => {
  const baseDir = path.resolve("tmp", "test-store");

  beforeEach(async () => {
    await rm(baseDir, { recursive: true, force: true });
    await mkdir(baseDir, { recursive: true });
    // Also clean up potential traversal files from previous runs
    const traversalFile = path.resolve(baseDir, "../traversal-test.json");
    if (fs.existsSync(traversalFile)) {
        fs.unlinkSync(traversalFile);
    }
  });

  it("successfully writes and reads a valid key", () => {
    const store = new LocalJsonStore<{ name: string }>(baseDir);
    const data = { name: "test" };
    store.write("valid-key", data);
    expect(store.read("valid-key")).toEqual(data);
  });

  it("prevents path traversal via '..' in keys", () => {
    const store = new LocalJsonStore<any>(baseDir);
    const traversalKey = "../traversal-test";

    expect(() => store.write(traversalKey, { secret: "exposed" })).toThrow(/path traversal detected/i);

    const resolvedPath = path.resolve(baseDir, "../traversal-test.json");
    expect(fs.existsSync(resolvedPath), "Security failure: File written outside base directory!").toBe(false);
  });

  it("prevents prefix bypass", () => {
    const secretBase = baseDir + "-secret";
    if (!fs.existsSync(secretBase)) {
        fs.mkdirSync(secretBase, { recursive: true });
    }

    const store = new LocalJsonStore<any>(baseDir);
    const maliciousKey = "../test-store-secret/malicious";
    expect(() => store.write(maliciousKey, { data: "stolen" })).toThrow(/path traversal detected/i);
  });
});
