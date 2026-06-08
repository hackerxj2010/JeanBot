## 2026-06-08 - [Embedding Optimization]
**Learning:** Significant performance gains can be achieved in high-frequency vector operations by avoiding high-level functional patterns (Array.from, reduce, map) in favor of manual for-loops and pre-allocation. Additionally, Node 22's one-shot `crypto.hash` is considerably faster than the streaming API for small inputs.
**Action:** Always prefer manual loops and Node 21+ hashing APIs for performance-critical paths involving large arrays or frequent cryptographic operations.
