## 2026-06-12 - Timing attack prevention in token and signature verification
**Vulnerability:** Timing attacks in internal service token and OAuth state signature verification.
**Learning:** Standard string equality (`!==`) in Node.js is not constant-time, allowing attackers to potentially guess secrets by measuring response times. Comparing variable-length secrets directly with `crypto.timingSafeEqual` is also risky as it can leak lengths.
**Prevention:** Always use constant-time comparison for sensitive tokens. Hash variable-length secrets with a fixed-length algorithm (like SHA-256) before using `crypto.timingSafeEqual` to ensure both fixed-length comparison and timing safety.
