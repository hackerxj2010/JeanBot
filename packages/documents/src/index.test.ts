import { describe, it, expect } from "vitest";
import { LocalJsonStore } from "./index.js";
import path from "node:path";

describe("LocalJsonStore Path Traversal", () => {
  const baseDir = path.resolve("tmp/test-store-unit");
  const store = new LocalJsonStore<Record<string, unknown>>(baseDir);

  it("should block traversal keys with ..", () => {
    expect(() => store.read("../../secret")).toThrow(/Path traversal attempt blocked/);
  });

  it("should block absolute path keys", () => {
    expect(() => store.read("/etc/passwd")).toThrow(/Path traversal attempt blocked/);
  });

  it("should allow valid keys", () => {
    const key = "valid-key";
    store.write(key, { foo: "bar" });
    const data = store.read(key);
    expect(data).toEqual({ foo: "bar" });
  });

  it("should block keys that resolve outside base directory via relative path", () => {
     // Even if we try to bypass with some tricky naming if split by /
     expect(() => store.read("subdir/../../../outside")).toThrow(/Path traversal attempt blocked/);
  });
});
