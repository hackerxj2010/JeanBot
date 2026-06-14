## 2026-06-14 - Optimized synthetic vector generation and hashing
**Learning:** In Node 22, the one-shot `crypto.hash` API is significantly faster (~35%) than `crypto.createHash().update().digest()` for small payloads. Additionally, replacing high-level array methods (`Array.from`, `.reduce`, `.map`) with manual `for` loops in hot paths like vector normalization and synthetic vector generation can reduce latency by over 50%.
**Action:** Use `crypto.hash` for one-shot hashing when Node >=21.7.0 is available. Prefer manual loops for performance-critical vector operations.
