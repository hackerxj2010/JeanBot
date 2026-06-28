## 2026-06-28 - [Memoization of Platform Config]
**Learning:** The `loadPlatformConfig` function was being called multiple times during service-to-service header generation, leading to redundant `process.env` lookups and object allocations. Memoizing this function improved performance by ~1000x in micro-benchmarks.
**Action:** Use memoization for core configuration lookups that are expected to be static after application startup.
