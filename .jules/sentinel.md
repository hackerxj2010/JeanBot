## 2025-05-15 - Path Boundary Validation in Key-Value Stores
**Vulnerability:** Key-value stores using local files are susceptible to path traversal if keys are not properly sanitized or validated against the base directory.
**Learning:** Using `path.join` with unsanitized segments can allow access outside the intended root. `path.relative(base, resolved)` is a robust way to verify that a resolved path remains within its intended boundary; if it starts with `..`, it has escaped.
**Prevention:** Always explicitly reject `..` segments in keys and verify resolved absolute paths against the intended base directory using `path.relative`.
