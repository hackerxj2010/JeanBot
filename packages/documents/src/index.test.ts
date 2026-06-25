import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { LocalJsonStore } from "./index.ts";
import path from "node:path";
import fs from "node:fs";
import os from "node:os";

describe("LocalJsonStore Security", () => {
  let tempDir: string;
  let store: LocalJsonStore<any>;

  beforeEach(() => {
    tempDir = fs.mkdtempSync(path.join(os.tmpdir(), "jeanbot-test-"));
    store = new LocalJsonStore(tempDir);
  });

  afterEach(() => {
    fs.rmSync(tempDir, { recursive: true, force: true });
  });

  it("should not allow path traversal with '..' in keys", () => {
    const key = "../traversal-test";

    // This is expected to FAIL currently (it will write the file outside tempDir)
    // After the fix, it should THROW an error.

    expect(() => {
      store.write(key, { hacked: true });
    }).toThrow();

    const outsidePath = path.resolve(tempDir, "../traversal-test.json");
    expect(fs.existsSync(outsidePath)).toBe(false);
  });

  it("should not allow absolute paths as keys", () => {
    const absoluteKey = "/tmp/hacked";

    expect(() => {
      store.write(absoluteKey, { hacked: true });
    }).toThrow();
  });
});
