## 2026-06-22 - [Memoize loadPlatformConfig]
**Learning:** `loadPlatformConfig` was identified as a bottleneck in scenarios where it's called frequently (e.g., in every internal service request for header construction). It performs multiple `process.env` lookups and iterates over a service map.
**Action:** Use a `memoizedConfig` variable to cache the result after the first call. Implement a `resetPlatformConfig` for test isolation.
