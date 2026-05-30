# Sentinel Security Journal

## 2025-05-15 - [Path Traversal in LocalJsonStore]
**Vulnerability:** `LocalJsonStore` allowed reading and writing files outside of its intended `baseDirectory` via `..` segments in the keys.
**Learning:** Simple string replacement or filtering of `/` isn't enough to prevent path traversal in Node.js when using `path.join`. Attackers can use `..` or absolute paths.
**Prevention:**
1. Disallow absolute paths in keys.
2. Filter out `.` and `..` segments during key normalization.
3. Use a cross-platform regex `/[\\\/]/` for splitting path segments.
4. Always verify the final resolved absolute path starts with the resolved `baseDirectory` (using a trailing separator to prevent prefix bypass attacks like `/data/store` vs `/data/store-leak`).
