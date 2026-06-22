## 2026-06-22 - Memoize platform configuration loading
**Learning:** The `loadPlatformConfig` function in `packages/platform/src/index.ts` was performing redundant `process.env` lookups and expensive object construction in every call. Memoizing this result provided a ~850x speedup for repeated calls (~2610ms reduced to ~3ms for 100k iterations).
**Action:** Always memoize configuration loaders and static resource builders that are frequently accessed across the application, while providing a reset mechanism for test isolation.
