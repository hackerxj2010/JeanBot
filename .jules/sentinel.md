## 2025-05-14 - [Path Traversal in LocalJsonStore]
**Vulnerability:** The `LocalJsonStore` class in `@jeanbot/documents` was vulnerable to path traversal because it did not validate that the provided keys stayed within the intended base directory. Using `..` in a key allowed writing JSON files to arbitrary locations on the filesystem accessible to the process.
**Learning:** Even with segment sanitization, using `path.join` with user-controlled input can lead to traversal if `..` segments are not explicitly forbidden or if the resulting path is not validated against the base directory.
**Prevention:** Always validate resolved paths using `path.resolve` and ensure they start with the absolute path of the intended base directory. Explicitly reject keys containing `..` or absolute paths.
