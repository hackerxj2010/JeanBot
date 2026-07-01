## 2026-07-01 - Path Traversal and Prefix Bypass in File/Terminal Services
**Vulnerability:** Path traversal in `LocalJsonStore` (via `../`) and directory prefix bypass in `TerminalService` (via `workspace-secret` vs `workspace`).
**Learning:** Using `path.join` and `.startsWith()` for path validation is insufficient. `path.join` does not resolve `..` segments relative to a base unless `path.resolve` is used, and `.startsWith()` on string paths can be bypassed by sibling directories sharing a prefix.
**Prevention:** Always use `path.resolve` followed by `path.relative` to verify that a resolved path is actually contained within the intended base directory (by checking that the relative path does not start with `..` and is not absolute).
