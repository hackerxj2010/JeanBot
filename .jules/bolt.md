## 2025-05-22 - Optimization of Synthetic Vector Generation

**Learning:** Numerical rounding using `Math.sign(x) * Math.round(Math.abs(x) * 1e8) / 1e8` is significantly faster than `Number(x.toFixed(8))` in Node.js, as it avoids string conversion overhead. For a 1536-dimension vector, the performance difference is substantial (approx 15x-30x faster for the rounding part alone). Also, `crypto.hash` in Node 22+ is nearly 2x faster than the `createHash` pipeline.

**Action:** Prefer `Math.round` based scaling for precision rounding in performance-critical loops. Use `crypto.hash` directly for simple hashing needs. Use `DataView` with `crypto.hash(..., 'buffer')` for zero-copy integer extraction from hashes.
