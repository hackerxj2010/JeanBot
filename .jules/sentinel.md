## 2026-05-24 - Defense-in-depth for Path Traversal in Local Storage
**Vulnerability:** User-provided keys in `LocalJsonStore` allowed directory traversal using `..` segments, enabling arbitrary JSON read/write access on the filesystem within the process's permissions.
**Learning:** Even with segment sanitization, path resolution can be tricky. A multi-layered defense is most effective: 1) Explicitly reject `..` and `. ` segments to fail fast and alert callers of invalid input. 2) Resolve the absolute path and verify it starts with the expected base directory prefix.
**Prevention:** Always use `path.resolve` and `.startsWith(baseDir)` when handling user-influenced file paths, and consider strict segment allow-listing/deny-listing.
