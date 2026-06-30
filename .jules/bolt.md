## 2026-06-30 - One-shot crypto.hash in Node 22
**Learning:** Node 22's `crypto.hash` is significantly faster than `crypto.createHash().update().digest()`. When using it to get a Buffer/Uint8Array, explicitly passing 'buffer' as the encoding argument is required and works correctly in Node 22.22.1, despite some environment-specific variations where omitting it might return a string.
**Action:** Use `crypto.hash(algo, data, 'buffer')` for binary output and `crypto.hash(algo, data, 'hex')` for string output in Node 22+, always with a runtime check for `crypto.hash` existence for environment safety.

## 2026-06-30 - Precision vs Performance in Vector Normalization
**Learning:** Using `Math.round(x * 1e8) / 1e8` for rounding is ~40x faster than `Number(x.toFixed(8))` in Node.js. However, if bit-for-bit compatibility with existing data is required, `toFixed(8)` must be preserved as `Math.round` can differ in edge cases.
**Action:** Always verify bit-for-bit compatibility if optimizing existing data-generating functions. If compatibility isn't strictly required, prefer `Math.round` for significant speedups.
