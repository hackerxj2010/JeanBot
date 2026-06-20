## 2026-06-20 - [Timing-Safe Comparisons for Authentication Tokens]
**Vulnerability:** Sensitive tokens (internal service tokens, OAuth signatures) were compared using standard string equality (`!==`), which is susceptible to timing attacks.
**Learning:** Even though tokens are high-entropy, direct comparison allows an attacker to potentially deduce the value character by character by measuring execution time. Hashing inputs with a fixed-length output (like SHA-256) before using `crypto.timingSafeEqual` is the recommended pattern to prevent both value and length-based timing leaks.
**Prevention:** Always use a timing-safe comparison utility (like `safeCompare`) for secrets, API keys, and signatures.
