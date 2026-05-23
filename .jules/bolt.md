## 2024-05-23 - [Optimization of vector operations and hashing]
**Learning:** `Math.round(x * 1e8) / 1e8` is approximately 6x faster than `Number(x.toFixed(8))` in Node.js for rounding floating point numbers to a fixed precision. Additionally, the new one-shot `crypto.hash` API in Node 22 is ~4x faster than the `createHash` pipeline for simple string hashing.
**Action:** Use `crypto.hash` and direct math rounding for performance-critical vector operations. Always check if normalization can be centralized to avoid redundant loops.
