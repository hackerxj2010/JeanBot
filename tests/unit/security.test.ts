import path from "node:path";
import { describe, expect, it } from "vitest";
import { TerminalService } from "../../services/terminal-service/src/index.js";
import { LocalJsonStore } from "../../packages/documents/src/index.js";
import fs from "node:fs";

describe("Security Hardening", () => {
  describe("TerminalService.resolveCwd", () => {
    it("should prevent prefix bypass of allowedRoot", () => {
      const originalEnv = process.env.JEANBOT_ALLOWED_WORKSPACE_ROOT;
      // Use a path OUTSIDE the project root to test prefix bypass
      process.env.JEANBOT_ALLOWED_WORKSPACE_ROOT = "/tmp/workspace";

      const service = new TerminalService();
      const maliciousCwd = path.resolve("/tmp/workspace-malicious");

      expect(() => {
        // @ts-expect-error - accessing private method for test
        service.resolveCwd(maliciousCwd);
      }).toThrow(/outside the allowed workspace root/);

      process.env.JEANBOT_ALLOWED_WORKSPACE_ROOT = originalEnv;
    });

    it("should allow exact workspace root", () => {
        const originalEnv = process.env.JEANBOT_ALLOWED_WORKSPACE_ROOT;
        process.env.JEANBOT_ALLOWED_WORKSPACE_ROOT = "workspace";

        const service = new TerminalService();
        const okCwd = path.resolve("workspace");

        // @ts-expect-error - accessing private method for test
        const resolved = service.resolveCwd(okCwd);
        expect(resolved).toBe(okCwd);

        process.env.JEANBOT_ALLOWED_WORKSPACE_ROOT = originalEnv;
    });

    it("should allow subdirectories of project root", () => {
        const service = new TerminalService();
        const subDir = path.resolve("services/terminal-service");

        // @ts-expect-error - accessing private method for test
        const resolved = service.resolveCwd(subDir);
        expect(resolved).toBe(subDir);
    });

    it("should prevent access outside project root and allowedRoot", () => {
        const service = new TerminalService();
        const outside = path.resolve("/usr/bin");

        expect(() => {
          // @ts-expect-error - accessing private method for test
          service.resolveCwd(outside);
        }).toThrow(/outside the allowed workspace root/);
    });
  });

  describe("LocalJsonStore", () => {
    it("should prevent path traversal", () => {
      const baseDir = path.resolve("tmp/security-test-store");
      if (fs.existsSync(baseDir)) fs.rmSync(baseDir, { recursive: true });

      const store = new LocalJsonStore(baseDir);
      const maliciousKey = "../../traversal_test";

      expect(() => {
        store.write(maliciousKey, { leaked: true });
      }).toThrow(/outside the base directory/);

      const outsideFile = path.resolve(baseDir, "..", "..", "traversal_test.json");
      expect(fs.existsSync(outsideFile)).toBe(false);

      if (fs.existsSync(baseDir)) fs.rmSync(baseDir, { recursive: true });
    });
  });
});
