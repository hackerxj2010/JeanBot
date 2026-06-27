## 2026-06-27 - Path Traversal Protection in LocalJsonStore
**Vulnerability:** The `LocalJsonStore.toPath` method allowed keys containing `..` segments, enabling arbitrary file read/write outside the base directory.
**Learning:** Even when using `path.join`, user-provided input must be explicitly validated against traversal sequences (`..`) and absolute paths. Using `path.relative` or `startsWith` on resolved paths provides a robust second layer of defense.
**Prevention:** Always validate that the resolved path of a file operation remains within the intended sandbox/base directory using `path.resolve` and a prefix check.
