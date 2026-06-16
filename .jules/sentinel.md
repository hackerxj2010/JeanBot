## 2026-06-16 - Constant-time comparison with Node 22 optimized hashing
**Vulnerability:** Potential timing attacks on internal service tokens and OAuth state signatures due to direct string comparison (`===`).
**Learning:** Standard `crypto.timingSafeEqual` requires inputs of identical length. Hashing both sides to a fixed length (SHA-256) is necessary to safely compare variable-length secrets. In Node 22, the one-shot `(crypto as any).hash` returns a `Uint8Array` which must be explicitly wrapped in `Buffer.from()` before passing to `timingSafeEqual` to avoid `TypeError`.
**Prevention:** Use the `safeCompare` utility from `@jeanbot/platform` for all sensitive token and signature validations.
