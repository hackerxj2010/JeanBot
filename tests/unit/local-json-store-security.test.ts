import { describe, it, expect, beforeEach } from "vitest";
import { LocalJsonStore } from "../../packages/documents/src/index.js";
import path from "node:path";
import fs from "node:fs";

describe("LocalJsonStore security", () => {
  const baseDir = path.resolve("tmp/security-test-store");

  beforeEach(() => {
    if (fs.existsSync(baseDir)) {
      fs.rmSync(baseDir, { recursive: true });
    }
  });

  it("should block path traversal in write", () => {
    const store = new LocalJsonStore(baseDir);
    expect(() => {
      store.write("../traversal", { hacked: true });
    }).toThrow(/Path traversal detected/);

    expect(fs.existsSync(path.resolve("tmp/traversal.json"))).toBe(false);
  });

  it("should block path traversal in read", () => {
    const store = new LocalJsonStore(baseDir);
    expect(() => {
      store.read("../traversal");
    }).toThrow(/Path traversal detected/);
  });

  it("should handle backslashes correctly as separators", () => {
     const store = new LocalJsonStore(baseDir);
     store.write("subdir\\file", { ok: true });
     expect(fs.existsSync(path.join(baseDir, "subdir", "file.json"))).toBe(true);
  });
});
