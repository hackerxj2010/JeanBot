import { describe, expect, it } from "vitest";
import { LocalJsonStore } from "./index.js";
import path from "node:path";
import os from "node:os";
import fs from "node:fs";

describe("LocalJsonStore Security", () => {
  it("prevents path traversal", () => {
    const baseDir = path.join(os.tmpdir(), `jeanbot-test-${Date.now()}`);
    const store = new LocalJsonStore<any>(baseDir);

    // Attempt to write outside the base directory
    const secretDir = path.join(os.tmpdir(), `jeanbot-secret-${Date.now()}`);
    fs.mkdirSync(secretDir, { recursive: true });
    const secretFile = path.join(secretDir, "stolen.json");

    // Construct a traversal key
    // baseDir is /tmp/jeanbot-test-XYZ
    // we want to reach /tmp/jeanbot-secret-ABC/stolen.json
    // relative path from baseDir to secretDir
    const relativeToSecret = path.relative(baseDir, secretDir);
    const traversalKey = path.join(relativeToSecret, "stolen");

    try {
        store.write(traversalKey, { leaked: true });
    } catch (e) {
        // If it throws, that's also a way to prevent it, but currently it likely doesn't
    }

    expect(fs.existsSync(secretFile)).toBe(false);

    // Cleanup
    if (fs.existsSync(baseDir)) fs.rmSync(baseDir, { recursive: true });
    if (fs.existsSync(secretDir)) fs.rmSync(secretDir, { recursive: true });
  });
});
