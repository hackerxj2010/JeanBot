# Sentinel Security Journal

## 2026-03-12: Core Security Hardening

- **Vulnerability**: Path traversal in `LocalJsonStore` via `..` segments in keys.
- **Fix**: Implemented strict segment sanitization and absolute path containment validation in `packages/documents/src/index.ts`.
- **Security Impact**: Prevents unauthorized file access/overwrite outside the intended storage directory.

- **Vulnerability**: Potential timing attack on internal service authentication.
- **Fix**: Switched from direct string comparison to `crypto.timingSafeEqual` in `packages/platform/src/index.ts`.
- **Security Impact**: Eliminates timing-based side-channel leaks of the internal service token.

- **Security Hardening**: Improved terminal command guardrails with robust regex boundaries and `path.relative` for CWD validation.
- **Security Impact**: Reduces risk of command bypasses and directory prefix attacks.
