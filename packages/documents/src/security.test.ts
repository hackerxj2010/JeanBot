import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { LocalJsonStore } from "./index.js";
import path from "node:path";
import fs from "node:fs";

describe("LocalJsonStore Security", () => {
  const baseDir = path.resolve("./tmp/test-store");
  let store: LocalJsonStore<any>;

  beforeEach(() => {
    if (!fs.existsSync(baseDir)) {
      fs.mkdirSync(baseDir, { recursive: true });
    }
    store = new LocalJsonStore(baseDir);
  });

  afterEach(() => {
    if (fs.existsSync(baseDir)) {
      fs.rmSync(baseDir, { recursive: true, force: true });
    }
    const leakedFile = path.resolve("./tmp/leaked.json");
    if (fs.existsSync(leakedFile)) {
        fs.unlinkSync(leakedFile);
    }
  });

  it("should prevent path traversal when writing", () => {
    const maliciousKey = "../leaked";
    const data = { secret: "leaked" };

    // This is expected to fail or at least NOT write outside baseDir after the fix
    try {
        store.write(maliciousKey, data);
    } catch (e) {
        // If it throws, that's also a way to prevent it
    }

    const leakedPath = path.resolve(baseDir, "..", "leaked.json");
    expect(fs.existsSync(leakedPath)).toBe(false);
  });

  it("should prevent path traversal when reading", () => {
    const maliciousKey = "../leaked";
    // Manually create a file outside
    const leakedPath = path.resolve(baseDir, "..", "leaked.json");
    fs.writeFileSync(leakedPath, JSON.stringify({ secret: "internal" }));

    const data = store.read(maliciousKey);
    expect(data).toBeUndefined();
  });
});
