import { describe, it, expect, beforeEach, vi } from 'vitest';
import { SlidingWindowRateLimiter } from './index.js';
import { Redis } from 'ioredis';

// Mock ioredis
vi.mock('ioredis', () => {
  const Redis = vi.fn();
  Redis.prototype.on = vi.fn();
  Redis.prototype.disconnect = vi.fn();
  Redis.prototype.status = 'ready';
  Redis.prototype.pipeline = vi.fn(() => {
    const pipeline = {
      zremrangebyscore: vi.fn().mockReturnThis(),
      zadd: vi.fn().mockReturnThis(),
      zcard: vi.fn().mockReturnThis(),
      zrange: vi.fn().mockReturnThis(),
      pexpire: vi.fn().mockReturnThis(),
      exec: vi.fn().mockResolvedValue([
        [null, 0], // zremrangebyscore
        [null, 1], // zadd
        [null, 1], // zcard
        [null, ['member', '1234567890']], // zrange
        [null, 1]  // pexpire
      ])
    };
    return pipeline;
  });
  Redis.prototype.zrem = vi.fn().mockResolvedValue(1);
  return { Redis };
});

describe('SlidingWindowRateLimiter', () => {
  let limiter: SlidingWindowRateLimiter;

  beforeEach(() => {
    vi.clearAllMocks();
    limiter = new SlidingWindowRateLimiter({ redisUrl: 'redis://localhost:6379' });
  });

  it('uses pipeline for efficiency', async () => {
    const limit = { limit: 5, windowMs: 1000 };
    const res = await limiter.consume('user1', limit);

    expect(res.allowed).toBe(true);
    // Pipeline should have been called
    expect(Redis.prototype.pipeline).toHaveBeenCalled();
  });
});
