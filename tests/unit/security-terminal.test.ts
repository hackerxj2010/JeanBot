import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { TerminalService } from "../../services/terminal-service/src/index.js";
import path from "node:path";
import fs from "node:fs/promises";
import os from "node:os";

describe("TerminalService Security", () => {
  let tempDir: string;
  let allowedRoot: string;
  let service: TerminalService;

  beforeEach(async () => {
    tempDir = await fs.mkdtemp(path.join(os.tmpdir(), "jeanbot-test-"));
    allowedRoot = path.join(tempDir, "workspace");
    await fs.mkdir(allowedRoot);
    process.env.JEANBOT_ALLOWED_WORKSPACE_ROOT = allowedRoot;
    service = new TerminalService();
  });

  afterEach(async () => {
    await fs.rm(tempDir, { recursive: true, force: true });
    process.env.JEANBOT_ALLOWED_WORKSPACE_ROOT = undefined;
  });

  it("should allow paths inside the allowed root", async () => {
    const safePath = path.join(allowedRoot, "subdir");
    await fs.mkdir(safePath);
    // @ts-ignore - accessing private for test
    expect(() => service.resolveCwd(safePath)).not.toThrow();
  });

  it("should block directory prefix bypass", async () => {
    const bypassPath = path.join(tempDir, "workspace-secret");
    await fs.mkdir(bypassPath);
    // @ts-ignore - accessing private for test
    expect(() => service.resolveCwd(bypassPath)).toThrow(/outside the allowed workspace root/);
  });

  it("should block parent directory traversal", async () => {
    const parentPath = path.join(tempDir);
    // @ts-ignore - accessing private for test
    expect(() => service.resolveCwd(parentPath)).toThrow(/outside the allowed workspace root/);
  });
});
