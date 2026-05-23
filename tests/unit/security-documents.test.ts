import { describe, expect, it, beforeEach, afterEach } from "vitest";
import { LocalJsonStore } from "../../packages/documents/src/index.js";
import fs from "node:fs";
import path from "node:path";
import os from "node:os";

describe("LocalJsonStore Security", () => {
  let tempDir: string;
  let store: LocalJsonStore<unknown>;

  beforeEach(() => {
    tempDir = fs.mkdtempSync(path.join(os.tmpdir(), "jeanbot-test-"));
    store = new LocalJsonStore(tempDir);
  });

  afterEach(() => {
    fs.rmSync(tempDir, { recursive: true, force: true });
  });

  it("should prevent path traversal via .. segments", () => {
    const secretDir = fs.mkdtempSync(path.join(os.tmpdir(), "jeanbot-secret-"));
    const secretFile = path.join(secretDir, "secret.json");
    fs.writeFileSync(secretFile, JSON.stringify({ secret: "data" }));

    const relativePathToSecret = path.relative(tempDir, secretFile).replace(".json", "");

    // Attempt to read outside the base directory
    const data = store.read(relativePathToSecret);

    // In a vulnerable version, this might succeed if we can construct the right key
    // For example, if tempDir is /tmp/a and secretFile is /tmp/b/secret.json
    // relativePathToSecret will be ../b/secret

    // If it's vulnerable, data will be { secret: "data" }
    // If it's secure, it should either return undefined or throw an error
    expect(data).toBeUndefined();

    fs.rmSync(secretDir, { recursive: true, force: true });
  });
});
