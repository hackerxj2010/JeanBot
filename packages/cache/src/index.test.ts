import { describe, it, expect, vi, beforeEach } from "vitest";
import { SlidingWindowRateLimiter } from "./index.js";
import { Redis } from "ioredis";

const pipelineMock = {
  zremrangebyscore: vi.fn().mockReturnThis(),
  zadd: vi.fn().mockReturnThis(),
  zcard: vi.fn().mockReturnThis(),
  pexpire: vi.fn().mockReturnThis(),
  zrange: vi.fn().mockReturnThis(),
  exec: vi.fn().mockResolvedValue([
    [null, 0], // zremrangebyscore
    [null, 1], // zadd
    [null, 1], // zcard
    [null, ["member", "1000"]], // zrange
    [null, "OK"], // pexpire
  ]),
};

vi.mock("ioredis", () => {
  const RedisMock = vi.fn(() => ({
    status: "ready",
    pipeline: vi.fn(() => pipelineMock),
    zrange: vi.fn().mockResolvedValue(["member", "1000"]),
    zrem: vi.fn().mockResolvedValue(1),
    on: vi.fn(),
    disconnect: vi.fn(),
    connect: vi.fn().mockResolvedValue(undefined),
  }));

  return { Redis: RedisMock };
});

describe("SlidingWindowRateLimiter Optimized Performance", () => {
  let limiter: SlidingWindowRateLimiter;
  let redisMock: any;

  beforeEach(() => {
    vi.clearAllMocks();
    limiter = new SlidingWindowRateLimiter({ redisUrl: "redis://localhost:6379" });
    redisMock = (limiter as any).redis;

    // Reset pipelineMock state
    pipelineMock.zremrangebyscore.mockReturnThis();
    pipelineMock.zadd.mockReturnThis();
    pipelineMock.zcard.mockReturnThis();
    pipelineMock.zrange.mockReturnThis();
    pipelineMock.pexpire.mockReturnThis();
    pipelineMock.exec.mockResolvedValue([
      [null, 0],
      [null, 1],
      [null, 1],
      [null, ["member", "1000"]],
      [null, "OK"],
    ]);
  });

  it("should perform exactly 1 round-trip for allowed requests", async () => {
    const result = await limiter.consume("user-1", { limit: 5, windowMs: 60000 });

    expect(result.allowed).toBe(true);

    // Exactly 1 round-trip (the pipeline.exec)
    expect(redisMock.pipeline).toHaveBeenCalledTimes(1);
    expect(redisMock.zrange).not.toHaveBeenCalled();
  });

  it("should perform exactly 2 round-trips for denied requests", async () => {
    // Mock pipeline to return count > limit
    pipelineMock.exec.mockResolvedValueOnce([
      [null, 0],
      [null, 1],
      [null, 10], // count = 10, limit = 5
      [null, ["member", "1000"]], // oldest
      [null, "OK"],
    ]);

    const result = await limiter.consume("user-1", { limit: 5, windowMs: 60000 });

    expect(result.allowed).toBe(false);

    // 1 for pipeline.exec(), 1 for zrem(). NO separate zrange.
    expect(redisMock.pipeline).toHaveBeenCalledTimes(1);
    expect(redisMock.zrem).toHaveBeenCalledTimes(1);
    expect(redisMock.zrange).not.toHaveBeenCalled();
  });

  it("should correctly calculate resetAt and retryAfterMs using pipeline results", async () => {
    const now = Date.now();
    vi.spyOn(Date, 'now').mockReturnValue(now);
    const windowMs = 60000;
    const oldestTimestamp = now - 30000;

    pipelineMock.exec.mockResolvedValueOnce([
      [null, 0],
      [null, 1],
      [null, 10],
      [null, ["member", String(oldestTimestamp)]],
      [null, "OK"],
    ]);

    const result = await limiter.consume("user-1", { limit: 5, windowMs });

    expect(result.allowed).toBe(false);
    expect(result.resetAt).toBe(oldestTimestamp + windowMs);
    expect(result.retryAfterMs).toBe(oldestTimestamp + windowMs - now);
  });
});
