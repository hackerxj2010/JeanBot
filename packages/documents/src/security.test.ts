import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { LocalJsonStore } from "./index.js";
import path from "node:path";
import fs from "node:fs";
import os from "node:os";

describe("LocalJsonStore Security", () => {
  let baseDir: string;
  let store: LocalJsonStore<any>;

  beforeEach(() => {
    baseDir = fs.mkdtempSync(path.join(os.tmpdir(), "jeanbot-test-store-"));
    store = new LocalJsonStore(baseDir);
  });

  afterEach(() => {
    fs.rmSync(baseDir, { recursive: true, force: true });
  });

  it("should prevent path traversal when reading", () => {
    const secretFile = path.resolve(baseDir, "..", "jeanbot-secret.json");
    fs.writeFileSync(secretFile, JSON.stringify({ secret: "stolen" }));

    try {
      const data = store.read("../jeanbot-secret");
      expect(data).toBeUndefined();
    } finally {
      if (fs.existsSync(secretFile)) {
        fs.unlinkSync(secretFile);
      }
    }
  });

  it("should prevent path traversal when writing", () => {
    const maliciousKey = "../malicious";
    const data = { evil: true };

    store.write(maliciousKey, data);

    const maliciousPath = path.resolve(baseDir, "..", "malicious.json");
    const exists = fs.existsSync(maliciousPath);

    if (exists) {
        fs.unlinkSync(maliciousPath);
    }

    expect(exists).toBe(false);
  });

  it("should prevent path traversal when deleting", () => {
    const victimFile = path.resolve(baseDir, "..", "victim.json");
    fs.writeFileSync(victimFile, JSON.stringify({ data: "stay" }));

    try {
      store.delete("../victim");
      expect(fs.existsSync(victimFile)).toBe(true);
    } finally {
      if (fs.existsSync(victimFile)) {
        fs.unlinkSync(victimFile);
      }
    }
  });
});
