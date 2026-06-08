import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { LocalJsonStore } from "./index.js";
import { rmSync, mkdirSync, existsSync } from "node:fs";
import path from "node:path";

describe("LocalJsonStore Security", () => {
  const testDir = path.resolve("tmp", "test-store-security");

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

  it("should block absolute paths", () => {
    const store = new LocalJsonStore(testDir);
    const absolutePath = path.resolve(testDir, "secret");
    expect(() => store.read(absolutePath)).toThrow(/Absolute keys are not allowed/);
  });

  it("should block path traversal attempts", () => {
    const store = new LocalJsonStore(testDir);
    expect(() => store.read("../../../etc/passwd")).toThrow(/resolves outside of base directory/);
  });

  it("should block prefix bypass attempts", () => {
    const maliciousDir = testDir + "-leaked";
    mkdirSync(maliciousDir, { recursive: true });
    const store = new LocalJsonStore(testDir);

    // If it was just startsWith(testDir), this might pass if testDir is /tmp/test-store
    // and maliciousDir is /tmp/test-store-leaked
    const relativeMalicious = ".." + path.sep + path.basename(maliciousDir) + path.sep + "secret";

    expect(() => store.read(relativeMalicious)).toThrow(/resolves outside of base directory/);

    rmSync(maliciousDir, { recursive: true, force: true });
  });

  it("should allow valid relative keys", () => {
    const store = new LocalJsonStore(testDir);
    const data = { hello: "world" };
    store.write("valid/key", data);
    expect(store.read("valid/key")).toEqual(data);
  });

  it("should handle cross-platform separators", () => {
    const store = new LocalJsonStore(testDir);
    const data = { cross: "platform" };
    // Test that backslash is also handled even if we're on linux
    store.write("deep\\key", data);
    expect(store.read("deep/key")).toEqual(data);
  });
});
