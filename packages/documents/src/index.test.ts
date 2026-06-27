import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { LocalJsonStore } from "./index.js";
import path from "node:path";
import fs from "node:fs";

describe("LocalJsonStore Security", () => {
  const baseDir = "./tmp/test-security-store";
  let store: LocalJsonStore<any>;

  beforeEach(() => {
    store = new LocalJsonStore(baseDir);
  });

  afterEach(() => {
    if (fs.existsSync(baseDir)) {
      fs.rmSync(baseDir, { recursive: true, force: true });
    }
    const traversalFile = path.resolve("./tmp/traversal-test.json");
    if (fs.existsSync(traversalFile)) {
        fs.unlinkSync(traversalFile);
    }
  });

  it("should block path traversal in write()", () => {
    // Current behavior (vulnerable): This succeeds and writes outside baseDir
    // Desired behavior (secure): This should throw an error
    expect(() => {
      store.write("../traversal-test", { hacked: true });
    }).toThrow(/traversal/i);
  });

  it("should block absolute paths in write()", () => {
    const absolutePath = path.resolve("./tmp/absolute-test");
    expect(() => {
      store.write(absolutePath, { hacked: true });
    }).toThrow();
  });

  it("should allow valid relative keys", () => {
    const data = { ok: true };
    store.write("valid/key", data);
    expect(store.read("valid/key")).toEqual(data);
  });
});
