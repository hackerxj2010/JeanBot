## 2026-06-21 - [Path Traversal and Prefix Bypass in Path Validation]
**Vulnerability:** LocalJsonStore was susceptible to path traversal via '..' in keys. TerminalService was susceptible to prefix bypass attacks in its CWD validation.
**Learning:** simple 'startsWith' checks on paths are insufficient if the base path doesn't end with a directory separator, as it can match sibling directories. Key-based stores must explicitly reject traversal segments or validate the resolved absolute path.
**Prevention:** Always ensure paths end with a directory separator before using 'startsWith' for validation, and use absolute path resolution for security checks.
