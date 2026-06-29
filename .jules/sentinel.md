## 2026-06-29 - Path Validation Hardening
**Vulnerability:** Path traversal in `LocalJsonStore` and sibling directory prefix bypass in `TerminalService`.
**Learning:** Using `startsWith` for path validation is insufficient without explicitly checking for the path separator, as it can allow access to sibling directories with similar names (e.g., `/app/workspace` matching `/app/workspace-secret`).
**Prevention:** Always verify that a resolved path is either an exact match to the allowed root or is followed by a directory separator (`path.sep`). Use `path.relative` as a secondary boundary check.
