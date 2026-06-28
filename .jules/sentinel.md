## 2026-06-28 - Path Traversal in LocalJsonStore
**Vulnerability:** `LocalJsonStore` allowed reading and writing files outside its base directory by using `..` segments in the key.
**Learning:** Simple string manipulation and `path.join` are insufficient for sandboxing if the input keys are not sanitized against traversal segments.
**Prevention:** Explicitly reject `..` segments and absolute paths in keys, and use `path.relative` to verify the resolved path remains within the base directory.

## 2026-06-28 - Sibling Directory Prefix Bypass
**Vulnerability:** `TerminalService.resolveCwd` used `startsWith` for path validation without ensuring a trailing separator, allowing access to sibling directories with the same prefix (e.g., `/data/workspace-secret` would match `/data/workspace`).
**Learning:** `path.startsWith(root)` is a common but dangerous pattern for path validation.
**Prevention:** Ensure the validated path either matches the root exactly or starts with `root + path.sep`.
