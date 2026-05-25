## 2026-05-25 - Path Traversal in LocalJsonStore
**Vulnerability:** `LocalJsonStore` allowed writing files outside the `baseDirectory` using `..` in the key.
**Learning:** `path.join` with user-controlled input containing `..` can lead to path traversal if segments are not properly validated or the final path is not checked against a boundary.
**Prevention:** Always filter out `.` and `..` segments from user-controlled paths and use `path.relative` on resolved paths to ensure they stay within intended boundaries (avoiding prefix bypass).
