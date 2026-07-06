## 2026-07-06 - [Numerical rounding performance in Node.js]
**Learning:** `Number(x.toFixed(n))` is significantly slower than `Math.round(x * 10**n) / 10**n` (approx. 300x) because `toFixed` involves string conversion. In high-dimensional vector operations, this becomes a major bottleneck.
**Action:** Use `Math.round(x * 1e8) / 1e8` for 8-decimal rounding in performance-critical loops.

## 2026-07-06 - [Node 22 one-shot hashing]
**Learning:** `crypto.hash('sha256', data, 'buffer')` in Node 22.22.1 returns a `Buffer` directly, but TypeScript types might be missing. It is much faster than the `crypto.createHash` stream-based API for small, one-off hashes like those used in synthetic embeddings.
**Action:** Use `crypto.hash` for small inputs when running on Node 22+.
