## 2025-06-26 - Memoizing Platform Configuration
**Learning:** `loadPlatformConfig` in `@jeanbot/platform` was performing redundant work (iterating over service ports and reading environment variables) on every invocation. While individual calls are fast, the cumulative cost in a large system is significant (~2.5s per 100,000 calls).
**Action:** Use memoization for configuration loading functions that rely on environment variables, as these are typically static for the duration of the process. Provide a reset mechanism for test isolation.
