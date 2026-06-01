## 2026-06-01 - [LocalJsonStore Path Traversal]
**Vulnerability:** Path traversal in `LocalJsonStore` allowed access to files outside the base directory using `..` segments or absolute paths.
**Learning:** Simple string replacement for `..` or split/filter isn't enough; explicit resolution and prefix checking against a canonical base directory (with trailing separator) is required to prevent bypasses like `/data/store-secrets` when the base is `/data/store`.
**Prevention:** Always use `path.resolve` and verify the resulting path starts with the resolved base directory plus a trailing path separator. Reject any input segments that are `..` or `.` to fail fast.
