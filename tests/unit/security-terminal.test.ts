import { describe, it, expect, beforeEach } from "vitest";
import { TerminalService } from "../../services/terminal-service/src/index.js";
import path from "node:path";
import fs from "node:fs/promises";

describe("TerminalService Security", () => {
  let service: TerminalService;
  const allowedRoot = path.resolve("tmp/jeanbot-allowed");

  beforeEach(async () => {
    process.env.JEANBOT_ALLOWED_WORKSPACE_ROOT = allowedRoot;
    await fs.mkdir(allowedRoot, { recursive: true });
    service = new TerminalService();
  });

  it("should allow paths inside the allowed root", async () => {
    const insidePath = path.join(allowedRoot, "subdir");
    await fs.mkdir(insidePath, { recursive: true });

    // This should not throw
    const result = (service as any).resolveCwd(insidePath);
    expect(result).toBe(insidePath);
  });

  it("should block directory prefix bypass", async () => {
    // /tmp/jeanbot-allowed-secrets starts with /tmp/jeanbot-allowed but is NOT inside it
    const bypassPath = path.resolve("tmp/jeanbot-allowed-secrets");
    await fs.mkdir(bypassPath, { recursive: true });

    expect(() => (service as any).resolveCwd(bypassPath)).toThrow(
      /is outside the allowed workspace root/
    );
  });

  it("should block path traversal via ..", async () => {
    const traversalPath = path.resolve(allowedRoot, "../outside");

    expect(() => (service as any).resolveCwd(traversalPath)).toThrow(
      /is outside the allowed workspace root/
    );
  });
});
