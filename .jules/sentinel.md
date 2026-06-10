## 2026-06-10 - Timing-Safe Internal Request Validation
**Vulnerability:** Timing attack in internal service token verification and lack of array header support.
**Learning:** Simple string comparison (`!==`) for secrets allows for timing attacks. Node.js headers can be arrays, so strict equality might fail even with a valid token if it's wrapped in an array.
**Prevention:** Always use `crypto.timingSafeEqual` for secret comparisons. Hash the inputs first to ensure fixed length and use constant-time comparison on the digests. Normalize header inputs to handle potential array values.
