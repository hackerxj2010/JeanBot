# Sentinel Security Journal

## 2026-06-19 - Mitigating Timing Attacks and Path Traversal Prefix Bypass
**Vulnerability:**
1. Timing attacks in internal service token and OAuth state signature verification due to direct string comparison (`===`).
2. Path traversal vulnerability in terminal CWD validation where `startsWith` allowed access to directories sharing a common prefix (e.g., `/app-secret` was allowed if `/app` was the root).

**Learning:**
1. Direct string comparison is non-deterministic in time, allowing attackers to guess tokens byte-by-byte. `crypto.timingSafeEqual` is required, but it necessitates equal-length inputs. Hashing both inputs with SHA-256 before comparison safely addresses length-based leaks and mismatched lengths.
2. `startsWith` on path strings is insufficient for directory boundary enforcement. A directory named `workspace-secret` "starts with" `workspace`, but it is a distinct entity.

**Prevention:**
1. Always use a constant-time comparison utility like `safeCompare` for secrets, tokens, and cryptographic signatures.
2. Always append a trailing directory separator to both the target path and the allowed root before performing prefix-based boundary checks.
