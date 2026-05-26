## 2025-05-26 - Path Traversal in LocalJsonStore
**Vulnerability:** Path traversal via storage keys in `LocalJsonStore`.
**Learning:** Simple path joining of user-controlled keys is insufficient even with basic sanitization. `path.resolve` combined with `path.relative` or a strict prefix check is necessary to ensure the final path remains within the intended base directory.
**Prevention:** Always use `path.relative(base, resolved)` and check if it starts with `..` to verify boundary compliance.
