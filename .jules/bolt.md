## 2026-06-13 - [Synthetic Vector Optimization]
**Learning:** Node.js 22's one-shot `crypto.hash` is significantly faster than `crypto.createHash` but its return type can vary by encoding. Using `Math.round(val * 1e8) / 1e8` is ~4x faster than `Number(val.toFixed(8))` in hot loops.
**Action:** Use `crypto.hash` for high-frequency hashing. Always wrap `crypto.hash(..., 'buffer')` in `Buffer.from()` to ensure cross-version compatibility for methods like `readUInt32BE`. Prefer mathematical rounding over string-based `toFixed` for performance.
