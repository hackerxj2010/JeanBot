## 2026-06-30 - Path Traversal in LocalJsonStore and TerminalService
**Vulnerability:** Insecure path validation allowed reading/writing files outside the intended base directory (path traversal) and accessing sibling directories via prefix bypass.
**Learning:** Using `startsWith` for path validation is dangerous as it doesn't account for directory boundaries (e.g., `/app` matches `/app-secret`). Similarly, cleaning individual path segments like `..` is fragile compared to verifying the final resolved path.
**Prevention:** Always use `path.relative` to verify that a resolved path remains within its intended root directory. If `path.relative(root, target)` starts with `..`, the target is outside the root.
