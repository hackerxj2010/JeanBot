## 2026-05-21 - Path Traversal in LocalJsonStore
**Vulnerability:** `LocalJsonStore` allowed writing files outside the intended `baseDirectory` via keys containing `..` segments.
**Learning:** Simply filtering empty segments or sanitizing characters like `<>:"|?*` is insufficient to prevent path traversal in Node.js when using `path.join` with user-controlled keys.
**Prevention:** Always explicitly block `.` and `..` segments in user-controlled keys, and verify the resolved absolute path starts with the intended base directory (including a trailing separator check to prevent directory prefix attacks).
