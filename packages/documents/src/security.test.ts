import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { LocalJsonStore } from "./index.js";
import path from "node:path";
import fs from "node:fs";
import os from "node:os";

describe("LocalJsonStore Security", () => {
  let tempDir: string;
  let store: LocalJsonStore<any>;

  beforeEach(() => {
    tempDir = fs.mkdtempSync(path.join(os.tmpdir(), "json-store-test-"));
    const storeDir = path.join(tempDir, "store");
    store = new LocalJsonStore(storeDir);
  });

  afterEach(() => {
    fs.rmSync(tempDir, { recursive: true, force: true });
  });

  it("should not allow path traversal out of base directory", () => {
    const secretFile = path.join(tempDir, "secret.json");
    fs.writeFileSync(secretFile, JSON.stringify({ secret: "data" }));

    // Attempt to read the secret file using path traversal
    // The store is at tempDir/store
    // So ../secret should point to tempDir/secret.json
    const trappedData = store.read("../secret");

    expect(trappedData).toBeUndefined();
  });

  it("should not allow writing outside of base directory", () => {
    const traversalKey = "../evil";
    store.write(traversalKey, { evil: "data" });

    const evilFile = path.join(tempDir, "evil.json");
    expect(fs.existsSync(evilFile)).toBe(false);
  });
});
