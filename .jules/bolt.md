## 2026-06-29 - Numerical Rounding Performance in Node.js
**Learning:** `Math.round(x * 1e8) / 1e8` is approximately 40x faster than `Number(x.toFixed(8))` in Node.js performance-critical loops because it avoids string serialization and parsing.
**Action:** Use numerical arithmetic for rounding in hot loops instead of `toFixed()`.

## 2026-06-29 - Node 22 crypto.hash vs createHash
**Learning:** Node 22's one-shot `crypto.hash` API is significantly faster (~3.7x) than the stream-based `createHash` API for small inputs like seeds and short strings.
**Action:** Prefer `crypto.hash` for hashing small data in high-frequency operations.
