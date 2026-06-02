import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { LocalJsonStore } from "./index.js";
import path from "node:path";
import fs from "node:fs";
import os from "node:os";

describe("LocalJsonStore Security", () => {
  let tempDir: string;
  let storeDir: string;

  beforeEach(() => {
    tempDir = fs.mkdtempSync(path.join(os.tmpdir(), "jeanbot-security-test-"));
    storeDir = path.join(tempDir, "store");
    fs.mkdirSync(storeDir);
  });

  afterEach(() => {
    fs.rmSync(tempDir, { recursive: true, force: true });
  });

  it("FIXED: prevents path traversal via .. segments", () => {
    const store = new LocalJsonStore<{ secret: string }>(storeDir);
    const secretFile = path.join(tempDir, "secret.json");
    fs.writeFileSync(secretFile, JSON.stringify({ secret: "sensitive data" }));

    const traversalKey = "../secret";
    // Now it should NOT be able to read the secret file because ".." is filtered out.
    // It will effectively try to read "secret.json" in the storeDir.
    const data = store.read(traversalKey);
    expect(data).toBeUndefined();

    const storeSecretFile = path.join(storeDir, "secret.json");
    expect(fs.existsSync(storeSecretFile)).toBe(false);
  });

  it("FIXED: prevents path traversal to arbitrary locations", () => {
    const store = new LocalJsonStore<{ pwned: boolean }>(storeDir);

    const traversalKey = "../traversal_attack";
    store.write(traversalKey, { pwned: true });

    // It should have written to storeDir/traversal_attack.json instead of tempDir/traversal_attack.json
    const expectedFile = path.join(tempDir, "traversal_attack.json");
    expect(fs.existsSync(expectedFile)).toBe(false);

    const storeFile = path.join(storeDir, "traversal_attack.json");
    expect(fs.existsSync(storeFile)).toBe(true);
    expect(JSON.parse(fs.readFileSync(storeFile, "utf8"))).toEqual({ pwned: true });
  });

  it("prevents absolute path traversal", () => {
    const store = new LocalJsonStore<{ val: number }>(storeDir);
    const absolutePath = path.resolve(tempDir, "abs_secret");

    expect(() => store.read(absolutePath)).toThrow(/Absolute paths are not allowed/);
    expect(() => store.write(absolutePath, { val: 1 })).toThrow(/Absolute paths are not allowed/);
  });
});
