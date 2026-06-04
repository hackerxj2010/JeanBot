import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { LocalJsonStore } from "./index.js";
import path from "node:path";
import fs from "node:fs";
import os from "node:os";

describe("LocalJsonStore Security", () => {
  let tempDir: string;
  let store: LocalJsonStore<any>;

  beforeEach(() => {
    tempDir = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "jeanbot-test-")));
    store = new LocalJsonStore(tempDir);
  });

  afterEach(() => {
    fs.rmSync(tempDir, { recursive: true, force: true });
  });

  it("should prevent path traversal via '..'", () => {
    const key = "../../traversal-test";
    const storePath = (store as any).toPath(key);

    // It should have stripped '..'
    expect(storePath.includes("..")).toBe(false);
    expect(storePath.startsWith(tempDir)).toBe(true);
  });

  it("should prevent path traversal via absolute paths", () => {
    const key = "/etc/passwd";
    expect(() => (store as any).toPath(key)).toThrow(/Absolute paths are not allowed/);
  });

  it("should handle nested keys safely", () => {
    const key = "users/data/profile";
    const storePath = (store as any).toPath(key);
    expect(storePath.startsWith(tempDir)).toBe(true);
    expect(storePath.endsWith(path.join("users", "data", "profile.json"))).toBe(true);
  });

  it("should strip dangerous segments like '.'", () => {
    const key = "users/./profile";
    const storePath = (store as any).toPath(key);
    expect(storePath.includes(path.sep + "." + path.sep)).toBe(false);
    expect(storePath.endsWith(path.join("users", "profile.json"))).toBe(true);
  });
});
