import fs from "node:fs";
import path from "node:path";
import { describe, expect, it, afterAll } from "vitest";
import { LocalJsonStore } from "../../packages/documents/src/index.js";

describe("LocalJsonStore Security", () => {
  const baseDir = path.resolve("tmp/test-store");
  const store = new LocalJsonStore<any>(baseDir);

  afterAll(() => {
    if (fs.existsSync(baseDir)) {
      fs.rmSync(baseDir, { recursive: true, force: true });
    }
    const escapedFile = path.resolve("tmp/escaped.json");
    if (fs.existsSync(escapedFile)) {
      fs.rmSync(escapedFile, { force: true });
    }
  });

  it("prevents path traversal outside base directory by throwing an error", () => {
    const maliciousKey = "../escaped";

    expect(() => store.write(maliciousKey, { data: "pwned" })).toThrow(/Path traversal segments are not allowed/);

    const escapedFilePath = path.resolve(baseDir, "..", "escaped.json");
    const exists = fs.existsSync(escapedFilePath);

    expect(exists, "File should NOT have been created outside base directory").toBe(false);
  });

  it("handles valid keys correctly", () => {
    const validKey = "nested/file";
    store.write(validKey, { data: "success" });
    const data = store.read(validKey);
    expect(data.data).toBe("success");
  });
});
