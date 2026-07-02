## 2026-07-02 - [Path Validation Pattern]
**Vulnerability:** Path traversal in LocalJsonStore and potentially other file-based stores.
**Learning:** Using simple string replacement or splitting for path sanitization is often insufficient to prevent traversal when using `path.join`.
**Prevention:** Always use `path.resolve` to get an absolute path and then verify it is still within the intended base directory using `path.relative`. The resulting relative path should not start with `..` and should not be absolute.
