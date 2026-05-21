## 2025-05-21 - [Synthetic Embedding Optimization]
**Learning:** `Number.toFixed(n)` is significantly slower (up to 15x-30x) than manual numerical rounding using `Math.round(x * 10^n) / 10^n`. In high-dimensional vector operations (e.g., 1536 dimensions), this overhead accumulates quickly. Additionally, `crypto.hash` (available in Node 22+) is faster than the `crypto.createHash` pipeline for one-off operations.
**Action:** Prefer `Math.round` for numerical precision in performance-critical paths and use `crypto.hash` when working with Node 22+.
