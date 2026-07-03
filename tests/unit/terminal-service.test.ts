import path from "node:path";

import { describe, expect, it } from "vitest";

import { TerminalService } from "../../services/terminal-service/src/index.js";

describe("TerminalService", () => {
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

  it("prevents sibling directory prefix bypasses in resolveCwd", async () => {
    const service = new TerminalService();
    const workspaceId = `terminal-workspace-${Date.now()}`;

    // Use absolute paths outside of the current directory to avoid the "child of project root" fallback
    const allowedRoot = path.resolve("/tmp/jeanbot-workspace");
    const siblingPath = path.resolve("/tmp/jeanbot-workspace-leaked");

    const originalRoot = process.env.JEANBOT_ALLOWED_WORKSPACE_ROOT;
    process.env.JEANBOT_ALLOWED_WORKSPACE_ROOT = allowedRoot;

    try {
      await expect(service.run({
        workspaceId,
        command: "ls",
        cwd: siblingPath,
        requestedBy: "terminal-test"
      })).rejects.toThrow(/outside the allowed workspace root/);
    } finally {
      process.env.JEANBOT_ALLOWED_WORKSPACE_ROOT = originalRoot;
    }
  });
});
