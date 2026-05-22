# Sentinel Security Journal

## 2026-05-22: Internal Token Timing Attack Mitigation
- **Vulnerability:** `assertInternalRequest` used `!==` for token comparison, vulnerable to timing attacks.
- **Fix:** Implemented `crypto.timingSafeEqual` with explicit length check in `packages/platform/src/index.ts`.
- **Verification:** Logic reviewed and verified in core platform package.

## 2026-05-22: Terminal Command Guardrail Hardening
- **Vulnerability:** Dangerous command patterns (e.g., `rm -rf /`) could be bypassed using multiple spaces or command delimiters.
- **Fix:** Updated `assertSafeCommand` regex in `services/terminal-service/src/index.ts` with robust boundary checks `(?:^|[\s;&|])` and `(?:[\s;&|]|$)`.
- **Verification:** Added `tests/unit/security-terminal.test.ts` to confirm protection against bypass attempts.
