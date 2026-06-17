## 2026-06-17 - [Path Traversal in LocalJsonStore]
**Vulnerability:** The `LocalJsonStore` class used in multiple microservices for persistence (including mission data and terminal logs) did not validate that the provided `key` stayed within its `baseDirectory`. An attacker could use `..` segments in the key to read or write arbitrary JSON files on the filesystem.
**Learning:** Simply using `path.join` with user-provided segments is insufficient to prevent path traversal. Even if segments are filtered for empty strings, `..` remains a valid segment that can navigate up the directory tree.
**Prevention:** Always validate path segments to block `..` explicitly and use `path.resolve` combined with a `startsWith(basePath)` check to ensure the final path remains within the intended boundaries.
