## 2025-06-07 - Fix Path Traversal in LocalJsonStore
**Vulnerability:** Path traversal in `LocalJsonStore` allowed writing files outside the intended base directory using `..` segments or absolute paths in keys.
**Learning:** Simple `path.join` or `split("/")` is insufficient for path security. Cross-platform separators and absolute path checks are necessary.
**Prevention:**
1. Use `path.resolve` on the base directory to have a stable absolute anchor.
2. Disallow `path.isAbsolute(key)`.
3. Split keys by `/[\\/]/` to handle all platform separators.
4. Filter out `..` and `.` segments.
5. Most importantly, verify the final resolved path starts with the base directory path *including a trailing separator* to prevent prefix bypass attacks (e.g., `/app/data` incorrectly matching `/app/database`).
