import { describe, expect, it, vi } from "vitest";
import { SlidingWindowRateLimiter } from "./index";
import { Redis } from "ioredis";

vi.mock("ioredis", () => {
  const mockPipeline = {
    zremrangebyscore: vi.fn().mockReturnThis(),
    zadd: vi.fn().mockReturnThis(),
    zcard: vi.fn().mockReturnThis(),
    zrange: vi.fn().mockReturnThis(),
    pexpire: vi.fn().mockReturnThis(),
    exec: vi.fn(),
  };

  const mockRedis = {
    status: "ready",
    pipeline: vi.fn().mockReturnValue(mockPipeline),
    zrange: vi.fn(),
    zrem: vi.fn(),
    on: vi.fn(),
    disconnect: vi.fn(),
    quit: vi.fn().mockResolvedValue("OK"),
  };

  return {
    Redis: vi.fn().mockImplementation(() => mockRedis),
  };
});

describe("SlidingWindowRateLimiter", () => {
  describe("local mode", () => {
    it("allows requests within the limit", async () => {
      const limiter = new SlidingWindowRateLimiter();
      const limit = { limit: 2, windowMs: 1000 };

      const res1 = await limiter.consume("user1", limit);
      expect(res1.allowed).toBe(true);
      expect(res1.remaining).toBe(1);

      const res2 = await limiter.consume("user1", limit);
      expect(res2.allowed).toBe(true);
      expect(res2.remaining).toBe(0);
    });

    it("denies requests exceeding the limit", async () => {
      const limiter = new SlidingWindowRateLimiter();
      const limit = { limit: 1, windowMs: 1000 };

      await limiter.consume("user2", limit);
      const res = await limiter.consume("user2", limit);

      expect(res.allowed).toBe(false);
      expect(res.remaining).toBe(0);
      expect(res.retryAfterMs).toBeGreaterThan(0);
    });
  });

  describe("redis mode", () => {
    it("uses redis pipeline correctly for allowed requests", async () => {
      const limiter = new SlidingWindowRateLimiter({ redisUrl: "redis://localhost:6379" });
      // biome-ignore lint/suspicious/noExplicitAny: needed to access private property for testing
      const redis = (limiter as any).redis;
      const pipeline = redis.pipeline();

      const now = Date.now();
      pipeline.exec.mockResolvedValue([
        [null, 0], // zremrangebyscore
        [null, 1], // zadd
        [null, 1], // zcard
        [null, ["member", (now - 500).toString()]], // zrange
        [null, 1], // pexpire
      ]);

      const limit = { limit: 5, windowMs: 1000 };
      const res = await limiter.consume("user3", limit);

      expect(res.allowed).toBe(true);
      expect(pipeline.zremrangebyscore).toHaveBeenCalled();
      expect(pipeline.zadd).toHaveBeenCalled();
      expect(pipeline.zcard).toHaveBeenCalled();
      expect(pipeline.zrange).toHaveBeenCalledWith(expect.any(String), 0, 0, "WITHSCORES");
      expect(pipeline.pexpire).toHaveBeenCalled();

      // Verification of round-trips: zrange should NOT have been called on redis directly
      expect(redis.zrange).not.toHaveBeenCalled();

      expect(res.resetAt).toBe(now - 500 + 1000);
    });

    it("handles rate limiting correctly with redis", async () => {
      const limiter = new SlidingWindowRateLimiter({ redisUrl: "redis://localhost:6379" });
      // biome-ignore lint/suspicious/noExplicitAny: needed to access private property for testing
      const redis = (limiter as any).redis;
      const pipeline = redis.pipeline();

      const now = Date.now();
      pipeline.exec.mockResolvedValue([
        [null, 0], // zremrangebyscore
        [null, 1], // zadd
        [null, 6], // zcard (over limit of 5)
        [null, ["member", (now - 800).toString()]], // zrange
        [null, 1], // pexpire
      ]);
      redis.zrem.mockResolvedValue(1);

      const limit = { limit: 5, windowMs: 1000 };
      const res = await limiter.consume("user4", limit);

      expect(res.allowed).toBe(false);
      expect(redis.zrem).toHaveBeenCalled();
      expect(res.remaining).toBe(0);
      expect(res.resetAt).toBe(now - 800 + 1000);
    });
  });
});
