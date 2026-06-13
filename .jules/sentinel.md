## 2026-03-13 - Path Traversal and Prefix Bypass Protection
**Vulnerability:** Path traversal in `LocalJsonStore` and prefix bypass in `TerminalService.resolveCwd`.
**Learning:** `startsWith` checks for path containment are vulnerable if the allowed root path does not end with a trailing separator (e.g., `/app/data` matches `/app/data-secret`). Additionally, `LocalJsonStore` was susceptible to `..` injection in keys.
**Prevention:** Use a helper like `ensureTrailingSep` for all `startsWith` path containment checks. Explicitly block `..` segments and verify the resolved absolute path starts with the base directory's absolute path.
