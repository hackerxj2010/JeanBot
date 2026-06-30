# JeanBot Performance Journal

## 2026-03-12 - AI Embedding Optimizations

**Learning:** Node 22's one-shot `crypto.hash` is significantly faster than the stream-based `createHash`. Also, `Math.round(x * 1e8) / 1e8` is much faster than `Number(x.toFixed(8))` for high-precision rounding in hot loops.

**Action:** Prefer one-shot hashing and manual for-loops over higher-order functions in performance-critical sections.

## 2026-03-12 - Redis Rate Limiter Optimization

**Learning:** Reducing network round-trips by bundling commands into a single pipeline (including `zrange`) improves latency for rate-limited requests.

**Action:** Always look for opportunities to pipeline Redis commands that depend on the same key state.
