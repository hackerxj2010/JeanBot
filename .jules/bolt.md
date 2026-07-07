# Bolt's Performance Journal

## 2026-07-07 - Optimization of AI Vector Generation
**Learning:** Node.js v22's one-shot `crypto.hash` API is ~2x faster than `crypto.createHash` for small payloads. Mathematical rounding `Math.round(x * 1e8) / 1e8` is ~300x faster than `Number(x.toFixed(8))` for numerical precision in performance-critical loops. Manual for-loops with pre-allocated arrays are significantly faster than `Array.from` or `.map` for large vectors (e.g., 1536 dimensions).
**Action:** Use `fastHash` internal helper for Node 22 hashing and prefer mathematical rounding over `toFixed` in loops.

## 2026-07-07 - Node 22 One-Shot Hashing Details
**Learning:** `crypto.hash` returns a string (hex) by default, but a `Uint8Array` when using `"buffer"` encoding. To use Buffer-specific methods like `readUInt32BE`, the result must be wrapped in `Buffer.from()` to ensure it's a `Buffer` instance across all Node environments.
**Action:** Always wrap `crypto.hash(..., "buffer")` in `Buffer.from()` when integer reading is required.
