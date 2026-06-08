## 2026-06-08 - Path Traversal and Prefix Bypass in LocalJsonStore
**Vulnerability:** `LocalJsonStore` allowed path traversal via keys like `../../etc/passwd` because it only performed simple string sanitization on segments and joined them with the base directory without validating the final resolved path.
**Learning:** Simple string-based prefix checks (e.g., `path.startsWith(base)`) are vulnerable to "prefix bypass" attacks where a malicious path (e.g., `/data-secret`) starts with the same string as the allowed base (e.g., `/data`).
**Prevention:** Always ensure the base directory path ends with a trailing separator before using `startsWith` for validation. Additionally, always resolve paths to absolute forms using `path.resolve` before comparison to account for traversal segments.
