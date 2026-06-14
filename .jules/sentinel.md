## 2026-06-14 - Fix path traversal and prefix bypass in LocalJsonStore and TerminalService
**Vulnerability:** Path traversal in `LocalJsonStore` allowed reading/writing files outside the base directory. Prefix bypass in `TerminalService` allowed accessing sibling directories starting with the same name.
**Learning:** `path.startsWith` is insufficient for directory access control if the paths don't end with a separator. `LocalJsonStore` also needed explicit segment validation for `..`.
**Prevention:** Always ensure trailing separators before `startsWith` checks for directories. Use `path.resolve` and verify the prefix.
