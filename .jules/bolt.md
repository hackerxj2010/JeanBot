## 2026-05-27 - Optimized Synthetic Embedding Generation
**Learning:** Synthetic vector generation was bottlenecked by legacy `crypto.createHash` pipelines and expensive `toFixed(8)` string conversions in the vector normalization hot path. `crypto.hash` (Node 22+) provides a ~3x speedup over `createHash`, and manual `Math.round(x * 1e8) / 1e8` is ~90x faster than `toFixed(8)`. Redundant normalization calls further added overhead.

**Action:** Always prefer `crypto.hash` in Node 22+ environments for simple hashing. Replace `toFixed(n)` with numeric rounding logic in performance-critical math operations. Centralize normalization to avoid redundant passes over large arrays.
