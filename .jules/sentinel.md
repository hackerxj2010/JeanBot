# Sentinel Security Journal

## 2026-06-03 - Path Traversal in LocalJsonStore
**Vulnerability:** The `LocalJsonStore` class was vulnerable to path traversal because it joined the `baseDirectory` with a `key` without filtering out traversal segments like `..` or checking for absolute paths. This allowed reading or writing any JSON file on the system that the process had permissions to access.

**Learning:** Relying on simple path joining for storage keys is dangerous in an agentic platform where keys might be derived from tool outputs or external data. Even if the platform attempts to sanitize segments, `..` remains a potent bypass if not explicitly blocked or filtered.

**Prevention:**
1. Always resolve the base directory to an absolute path.
2. Disallow absolute paths as keys.
3. Split keys by path separators and filter out `.` and `..` segments.
4. Verify the final resolved path starts with the base directory using a `startsWith` check (with a trailing separator to prevent prefix attacks like `/data/storage` vs `/data/storage-secret`).
