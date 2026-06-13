import path from "node:path";
import fs from "node:fs";
import { describe, expect, it, afterAll } from "vitest";
import { TerminalService } from "../../services/terminal-service/src/index.js";

describe("TerminalService Security", () => {
  it("prevents prefix bypass in resolveCwd", async () => {
    // Setup environment
    const originalAllowedRoot = process.env.JEANBOT_ALLOWED_WORKSPACE_ROOT;
    // Use paths outside of the current project root to avoid the "currentDir" fallback
    const mockRoot = path.resolve("/tmp/jeanbot-workspace");
    process.env.JEANBOT_ALLOWED_WORKSPACE_ROOT = mockRoot;

    const service = new TerminalService();

    // Valid path
    const validPath = path.resolve(mockRoot, "project");
    expect(() => (service as any).resolveCwd(validPath)).not.toThrow();

    // Malicious path that shares a prefix but is a different directory
    const maliciousPath = path.resolve("/tmp/jeanbot-workspace-secret");
    expect(() => (service as any).resolveCwd(maliciousPath)).toThrow(/is outside the allowed workspace root/);

    // Restore
    process.env.JEANBOT_ALLOWED_WORKSPACE_ROOT = originalAllowedRoot;
  });

  it("records terminal executions, outputs, background jobs, and watches", async () => {
    const service = new TerminalService();
    const workspaceId = `terminal-workspace-${Date.now()}`;
    const cwd = path.resolve(".");

    const execution = await service.run({
      workspaceId,
      command: "echo JeanBot terminal test",
      cwd,
      requestedBy: "terminal-test"
    });
    const normalizedStdout = execution.stdout.toLowerCase().replace(/\s+/g, " ").trim();

    expect(execution.record.status).toBe("completed");
    expect(normalizedStdout).toContain("jeanbot terminal test");

    const output = await service.readExecutionOutput(execution.record.id);
    expect(output?.stdout.toLowerCase().replace(/\s+/g, " ").trim()).toContain(
      "jeanbot terminal test"
    );

    const background = await service.runBackground({
      workspaceId,
      command: "echo JeanBot background job",
      cwd,
      requestedBy: "terminal-test"
    });

    expect(background.workspaceId).toBe(workspaceId);

    const jobs = await service.listBackgroundJobs(workspaceId);
    expect(jobs.some((job) => job.id === background.id)).toBe(true);

    const watch = await service.watchWorkspace(workspaceId, cwd, "terminal-test");
    expect(watch.active).toBe(true);

    const watches = await service.listWatches(workspaceId);
    expect(watches.some((record) => record.cwd === cwd)).toBe(true);
  });
});
