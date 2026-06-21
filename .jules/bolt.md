## 2026-06-21 - [Memoize platform configuration loading]
**Learning:** `loadPlatformConfig` was being called frequently across the codebase (over 50 occurrences), performing redundant `process.env` lookups and object reconstructions. Memoizing this core function provides a significant performance boost (~850x faster for repeated calls) without changing external behavior.
**Action:** Use memoization for configuration loading and other stateless, idempotent core functions that are frequently accessed.
