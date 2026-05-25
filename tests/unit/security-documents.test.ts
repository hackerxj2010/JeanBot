import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { LocalJsonStore } from "../../packages/documents/src/index.js";
import path from "node:path";
import fs from "node:fs/promises";
import os from "node:os";

describe("LocalJsonStore Security", () => {
  let tempDir: string;
  let store: LocalJsonStore<unknown>;

  beforeEach(async () => {
    tempDir = await fs.mkdtemp(path.join(os.tmpdir(), "jeanbot-store-test-"));
    store = new LocalJsonStore(tempDir);
  });

  afterEach(async () => {
    await fs.rm(tempDir, { recursive: true, force: true });
  });

  it("should block '..' segments in keys", () => {
    expect(() => store.write("../outside", { data: 1 })).toThrow(/Invalid storage key segment/);
    expect(() => store.read("subdir/../../secret")).toThrow(/Invalid storage key segment/);
  });

  it("should block '.' segments in keys", () => {
    expect(() => store.write("./same", { data: 1 })).toThrow(/Invalid storage key segment/);
  });

  it("should allow valid nested keys", () => {
    expect(() => store.write("subdir/valid", { data: 1 })).not.toThrow();
    const filePath = path.join(tempDir, "subdir", "valid.json");
    expect(fs.stat(filePath)).resolves.toBeDefined();
  });
});
