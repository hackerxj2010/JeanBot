## 2026-06-02 - Path Traversal in LocalJsonStore
**Vulnerability:** Path traversal via `..` segments and absolute paths in `LocalJsonStore` keys allowed arbitrary JSON file read/write access on the host system.
**Learning:** Simply splitting by `/` and joining is insufficient for security if `..` segments are not explicitly filtered or if the resolved path is not validated against a base directory. Additionally, handling cross-platform separators (`\` and `/`) is critical.
**Prevention:** Always filter `.` and `..` segments, disallow absolute paths for relative keys, and use `path.resolve` followed by a prefix check (ensuring the prefix ends with a path separator) to validate that the final path remains within the intended boundary.
