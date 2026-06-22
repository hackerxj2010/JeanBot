## 2025-05-14 - [Path Traversal and Prefix Bypass in Path Validation]
**Vulnerability:** Path validation logic in `TerminalService` and `LocalJsonStore` was susceptible to prefix bypass and path traversal. Specifically, `TerminalService.resolveCwd` used `startsWith` which could be bypassed if a sibling directory shared the same prefix. `LocalJsonStore` lacked `..` rejection and robust prefix checks.
**Learning:** Using `startsWith` for path validation is insufficient unless both paths are ensured to end with a directory separator or `path.relative` is used to verify the relationship.
**Prevention:** Always use `path.relative` and check for `..` to ensure a path is strictly contained within a target directory. Use robust redaction patterns for all supported secret types.
