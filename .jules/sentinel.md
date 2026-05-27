## 2026-05-27 - Path Traversal Protection in LocalJsonStore
**Vulnerability:** `LocalJsonStore` allowed writing and reading files outside the intended `baseDirectory` by using `..` segments in the key.
**Learning:** Simple string splitting and joining (e.g., `key.split("/").join(path.sep)`) is insufficient for security if it doesn't explicitly filter out navigation segments or validate the final resolved path against the base.
**Prevention:** Always resolve the base directory and the final path, then use `finalPath.startsWith(resolvedBase)` to ensure the path remains within boundaries. Additionally, proactively filter out `.` and `..` segments from user-provided keys.
