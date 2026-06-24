import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { LocalJsonStore } from "./index.ts";
import fs from "node:fs";
import path from "node:path";

describe("LocalJsonStore Security", () => {
  const baseDir = "./test-security-store";

  beforeEach(() => {
    if (fs.existsSync(baseDir)) {
      fs.rmSync(baseDir, { recursive: true });
    }
  });

  afterEach(() => {
    if (fs.existsSync(baseDir)) {
      fs.rmSync(baseDir, { recursive: true });
    }
  });

  it("should prevent path traversal with .. segments", () => {
    const store = new LocalJsonStore<any>(baseDir);
    const maliciousKey = "foo/../../leaked";

    expect(() => store.write(maliciousKey, { pwned: true })).toThrow(
        /Traversal segments \(\.\.\) are not allowed/
    );

    const leakedFile = path.resolve(baseDir, "..", "leaked.json");
    expect(fs.existsSync(leakedFile)).toBe(false);
  });

  it("should prevent absolute path keys", () => {
      const store = new LocalJsonStore<any>(baseDir);
      const maliciousKey = "/tmp/leaked";

      expect(() => store.write(maliciousKey, { pwned: true })).toThrow(
          /Absolute paths are not allowed/
      );
  });

  it("should allow valid relative keys", () => {
    const store = new LocalJsonStore<any>(baseDir);
    store.write("valid/path", { ok: true });
    expect(store.read("valid/path")).toEqual({ ok: true });
  });
});
