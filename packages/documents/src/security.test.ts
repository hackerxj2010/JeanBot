import { describe, it, expect, afterAll } from "vitest";
import { LocalJsonStore } from "./index.js";
import path from "node:path";
import fs from "node:fs";

describe("LocalJsonStore Security", () => {
  const baseDir = path.resolve("tmp", "security-test-store");
  const store = new LocalJsonStore(baseDir);

  afterAll(() => {
    if (fs.existsSync(baseDir)) {
      fs.rmSync(baseDir, { recursive: true, force: true });
    }
    const evilFile = path.resolve("evil-traversal.json");
    if (fs.existsSync(evilFile)) {
      fs.unlinkSync(evilFile);
    }
  });

  it("should not allow path traversal using ..", () => {
    const key = "../../evil-traversal";
    const data = { exploited: true };

    // With the fix, this should either throw or sanitize the path.
    // Our implementation filters out '..' so it should write to baseDir/evil-traversal.json
    store.write(key, data);

    const evilPath = path.resolve("evil-traversal.json");
    expect(fs.existsSync(evilPath)).toBe(false);

    // Verify it was written inside baseDir instead
    const sanitizedPath = path.join(baseDir, "evil-traversal.json");
    expect(fs.existsSync(sanitizedPath)).toBe(true);
  });

  it("should block keys that resolve outside baseDir even after segment filtering", () => {
    // This is more of a defense in depth check since we already filter '..'
    // But let's verify our startsWith check works.
    // To trigger startsWith failure without '..', we might need absolute paths if the split logic allowed it,
    // but our split(/[\\/]/) handles it.

    const absoluteKey = "/tmp/abs-traversal";
    store.write(absoluteKey, { test: true });

    const absPath = path.resolve("/tmp/abs-traversal.json");
    // Since we filter empty segments and '..', "/tmp/abs-traversal" becomes "tmp/abs-traversal" relative to baseDir
    expect(absPath.startsWith(baseDir)).toBe(false);
    expect(fs.existsSync(absPath)).toBe(false);

    const expectedInternalPath = path.join(baseDir, "tmp", "abs-traversal.json");
    expect(fs.existsSync(expectedInternalPath)).toBe(true);
  });
});
