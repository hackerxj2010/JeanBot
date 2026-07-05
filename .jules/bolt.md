## 2026-07-05 - [Optimized synthetic vector generation and normalization]
**Learning:** `Math.round(x * 1e8) / 1e8` is approximately 300x faster than `Number(x.toFixed(8))` in Node.js for numerical rounding. Manual loops and pre-allocated arrays provide significant wins in hot paths like vector operations compared to higher-order functions like `Array.from` or `.map`.
**Action:** Prefer `Math.round` math over `.toFixed` for performance-critical numerical rounding. Use manual loops for hot path array operations.

## 2026-07-05 - [Node 22 one-shot crypto.hash nuances]
**Learning:** While `crypto.hash` is faster, its return type can vary. In some environments or depending on the encoding, it might return a `Uint8Array` instead of a `Buffer`. A `Uint8Array` lacks `Buffer`-specific methods like `readUInt32BE`.
**Action:** Always wrap `crypto.hash` with a guard that ensures a `Buffer` is returned when binary data is needed (e.g., `Buffer.from(result)`).
