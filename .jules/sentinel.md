## 2025-05-15 - [Path Traversal in LocalJsonStore]
**Vulnerability:** `LocalJsonStore` allowed directory traversal via `..` segments in keys and did not block absolute paths, enabling file access outside the `baseDirectory`.
**Learning:** Even with segment sanitization, failing to filter `..` or validate the final resolved path against a trusted root allows path traversal. Prefix-based validation needs a trailing separator to prevent "prefix bypass" (e.g., `/data` matching `/data-secret`).
**Prevention:** Always filter `.` and `..` from user-controlled path segments. Use `path.resolve` and verify the result starts with the base directory followed by a separator. Disallow absolute paths if they are intended to be relative to a root.
