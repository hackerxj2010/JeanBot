## 2025-05-22 - Path Traversal in LocalJsonStore
**Vulnerability:** `LocalJsonStore` in `packages/documents/src/index.ts` was vulnerable to path traversal via '..' segments in storage keys.
**Learning:** `sanitizeSegment` only filtered specific characters (e.g. `<>:"|?*`) but did not prevent navigation out of the base directory via segments like `..`.
**Prevention:** Always resolve the base directory and verify that any final resolved path still starts with that base directory. Additionally, filter out `..` and `.` segments from user-provided keys.
