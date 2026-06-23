import { describe, expect, it, beforeEach, afterEach } from "vitest";
import { LocalJsonStore } from "./index.js";
import path from "node:path";
import { existsSync, rmSync, mkdirSync, writeFileSync } from "node:fs";

describe("LocalJsonStore security", () => {
  const testDir = path.resolve("tmp-security-test-store");

  beforeEach(() => {
    if (existsSync(testDir)) rmSync(testDir, { recursive: true, force: true });
    mkdirSync(testDir, { recursive: true });
  });

  afterEach(() => {
    if (existsSync(testDir)) rmSync(testDir, { recursive: true, force: true });
  });

  it("blocks path traversal via .. segments", () => {
    const store = new LocalJsonStore(testDir);
    expect(() => store.read("../outside")).toThrow(/traversal or absolute path detected/);
    expect(() => store.write("../../outside", { data: 1 })).toThrow(/traversal or absolute path detected/);
    expect(() => store.delete("../../../outside")).toThrow(/traversal or absolute path detected/);
  });

  it("blocks keys that resolve outside the base directory or are absolute", () => {
    const store = new LocalJsonStore(testDir);
    expect(() => store.read("/etc/passwd")).toThrow(/traversal or absolute path detected/);
  });

  it("allows valid keys", () => {
    const store = new LocalJsonStore<{ name: string }>(testDir);
    const key = "valid/user/123";
    store.write(key, { name: "Alice" });
    const data = store.read(key);
    expect(data?.name).toBe("Alice");
    expect(existsSync(path.join(testDir, "valid", "user", "123.json"))).toBe(true);
  });
});
