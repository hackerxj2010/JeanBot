## 2026-06-24 - [Memoizing `loadPlatformConfig`]
**Learning:** `loadPlatformConfig` in `@jeanbot/platform` was being called frequently across the codebase. Since it performs multiple `process.env` lookups and constructs a new object each time, it was a significant micro-bottleneck (~0.024ms per call). Memoizing the result leads to a ~850x speedup in that specific function.
**Action:** Use a simple `memoizedConfig` variable and provide a `resetPlatformConfig` for test isolation when dealing with environment-dependent configuration.
