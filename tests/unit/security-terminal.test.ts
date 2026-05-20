import { describe, expect, it } from "vitest";
import { TerminalService } from "../../services/terminal-service/src/index.js";

describe("TerminalService Security", () => {
  const service = new TerminalService();

  describe("Command Injection / Blocked Commands", () => {
    it("should block 'rm -rf /'", () => {
      expect(() => (service as any).assertSafeCommand("rm -rf /")).toThrow();
    });

    it("should block 'rm -rf / ' (bypass attempt with trailing space)", () => {
      expect(() => (service as any).assertSafeCommand("rm -rf / ")).toThrow();
    });

    it("should block 'rm -rf /; ls' (bypass attempt with semicolon)", () => {
        expect(() => (service as any).assertSafeCommand("rm -rf /; ls")).toThrow();
    });

    it("should block '| rm -rf /' (bypass attempt with pipe)", () => {
        expect(() => (service as any).assertSafeCommand("| rm -rf /")).toThrow();
    });

    it("should allow 'echo /'", () => {
        expect(() => (service as any).assertSafeCommand("echo /")).not.toThrow();
    });

    it("should allow 'rm -rf ./tmp'", () => {
        expect(() => (service as any).assertSafeCommand("rm -rf ./tmp")).not.toThrow();
    });
  });
});
