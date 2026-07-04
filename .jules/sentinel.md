## 2025-05-15 - [Path Validation]
**Vulnerability:** Path traversal and sibling directory prefix bypass.
**Learning:** Simple `.startsWith()` checks for path validation can be bypassed by sibling directories that share a prefix (e.g., `/app/workspace-secret` starts with `/app/workspace`). Also, `..` segments can escape the intended directory if not resolved and validated.
**Prevention:** Use `path.resolve()` to flatten paths and `path.relative(parent, child)` to verify containment. A path is safe if the relative path doesn't start with `..` and is not absolute.
