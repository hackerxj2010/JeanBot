## 2026-07-03 - [Path Validation Patterns]
**Vulnerability:** Path traversal and sibling directory prefix bypass.
**Learning:** Using `startsWith` for directory validation is insecure as it allows access to sibling directories with shared prefixes (e.g., `/app/workspace` vs `/app/workspace-leaked`).
**Prevention:** Use `path.relative` to verify containment. The `isSameOrChild` pattern: `const relative = path.relative(parent, child); return !relative.startsWith('..') && !path.isAbsolute(relative);` effectively ensures the path is within the intended boundary. For key-based stores, explicitly filter `..` segments before resolution.
