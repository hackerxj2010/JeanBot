## 2026-06-24 - [Synthetic Vector Generation Optimization]
**Learning:** Node 22's one-shot `crypto.hash` API is significantly faster (~3.7x for small inputs) than the stream-based `createHash` API. Combining this with manual for-loops and pre-allocated arrays in hot paths (like generating 1536-dimensional vectors) provides measurable gains (~26% total speedup) without breaking bit-for-bit determinism.
**Action:** Prefer `crypto.hash` for one-shot hashing operations and use manual loops in performance-critical vector operations.
