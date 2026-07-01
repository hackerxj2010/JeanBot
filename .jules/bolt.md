## 2026-07-01 - [Synthetic Vector Optimization]
**Learning:** Using Node 22's one-shot `crypto.hash` is significantly faster than the streaming `createHash` API for frequent, small hashing tasks (like per-dimension seeding). Manual loops and pre-allocated arrays also provide measurable wins over `Array.from` and `array.map` in hot paths.
**Action:** Prefer one-shot hashing for small payloads and manual loops in performance-critical utilities. Maintain bit-for-bit compatibility by using existing rounding logic (`toFixed(8)`) if output consistency is required.
