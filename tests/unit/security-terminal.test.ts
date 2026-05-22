import { describe, expect, it } from "vitest";
import { buildTerminalServiceApp } from "../../services/terminal-service/src/index.js";

describe("TerminalService Security", () => {
  const { service } = buildTerminalServiceApp();

  it("should block dangerous rm -rf / command", async () => {
    const dangerousCommands = [
      "rm -rf /",
      "  rm -rf /  ",
      "rm -rf / ; ls",
      "ls ; rm -rf /",
      "rm -rf /|ls",
      "ls|rm -rf /"
    ];

    for (const command of dangerousCommands) {
      await expect(service.run({
        workspaceId: "test",
        command,
        cwd: "."
      })).rejects.toThrow(/Blocked terminal command pattern/);
    }
  });

  it("should allow safe rm commands", async () => {
    const safeCommands = [
      "rm -rf ./tmp",
      "rm file.txt",
      "rm -rf /tmp/my-dir"
    ];

    for (const command of safeCommands) {
      // We don't care if it fails for other reasons (like file not found),
      // just that it's NOT blocked by assertSafeCommand
      try {
        await service.run({
          workspaceId: "test",
          command,
          cwd: "."
        });
      } catch (error: any) {
        expect(error.message).not.toMatch(/Blocked terminal command pattern/);
      }
    }
  });

  it("should block other dangerous commands", async () => {
    const dangerous = ["shutdown", "reboot", "format", "mkfs"];
    for (const cmd of dangerous) {
      await expect(service.run({
        workspaceId: "test",
        command: cmd,
        cwd: "."
      })).rejects.toThrow(/Blocked terminal command pattern/);
    }
  });
});
