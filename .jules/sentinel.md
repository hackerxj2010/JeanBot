## 2025-06-24 - Path Traversal in LocalJsonStore
**Vulnerability:** The `LocalJsonStore` was vulnerable to path traversal because it only sanitized individual segments against specific illegal characters but didn't prevent `..` segments or absolute paths in the key.
**Learning:** Simple character-based sanitization is insufficient for path safety. Even if `<>:"|?*` are removed, `..` remains a valid segment that can escape the base directory.
**Prevention:** Always validate that the resolved absolute path starts with the intended base directory. Explicitly reject `..` segments and absolute paths in user-provided keys.
