# Sentinel Security Journal

## 2026-03-12: Hardening Core Services

### Directory Prefix Bypass in TerminalService
- **Vulnerability**: `resolveCwd` used `startsWith(allowedRoot)` which allowed bypasses like `/tmp/workspace-secret` if `allowedRoot` was `/tmp/workspace`.
- **Fix**: Implemented `path.relative` logic to ensure the resolved path is strictly contained within the allowed roots.
- **Impact**: Critical protection against unauthorized filesystem access.

### Path Traversal in LocalJsonStore
- **Vulnerability**: Storage keys were not fully sanitized against `..` segments, potentially allowing writes outside the base directory.
- **Fix**: Added explicit blocking of `.` and `..` segments and verified the final resolved path against the base directory prefix.
- **Impact**: High protection for internal data persistence.

### Information Leak in API Gateway
- **Vulnerability**: 500 errors returned the full error message, potentially leaking system internals or stack traces.
- **Fix**: Masked non-Jeanbot 500 errors with a generic "Internal Server Error" message.
- **Impact**: Medium reduction in system reconnaissance surface.
