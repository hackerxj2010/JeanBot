## 2026-06-17 - Memoized platform configuration
**Learning:** `loadPlatformConfig` was being called frequently across various services and utilities. Since environment variables are static for the process lifetime, re-parsing them and reconstructing the config object was a redundant O(N) operation on each call.
**Action:** Memoized the configuration in `packages/platform/src/index.ts` using a module-level variable. Added `resetPlatformConfig` for test isolation.
