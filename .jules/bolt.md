## 2025-05-15 - [Optimization of Synthetic Vector Generation]
**Learning:** In performance-critical hot loops (like vector generation or normalization), `Number.toFixed(n)` is extremely expensive because it involves string conversion. Node 22's one-shot `crypto.hash` is significantly faster than `crypto.createHash` for small inputs.
**Action:** Use mathematical rounding `Math.round(val * 1e8) / 1e8` as a faster equivalent to `toFixed(8)`. Prefer `(crypto as any).hash` in Node 22+ environments for one-shot hashing.
