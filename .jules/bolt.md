## 2026-06-17 - [Optimization of Platform Config and AI Embeddings]
**Learning:** Node.js 22's `crypto.hash` returns a `Uint8Array` by default, which does not have a `toString('hex')` method that behaves like `Buffer.toString('hex')`. Also, `readUInt32BE` is a `Buffer` method.
**Action:** When using `crypto.hash`, pass `'hex'` as the third argument if a hex string is needed, or wrap the result in `Buffer.from()` before calling `Buffer` methods like `readUInt32BE`.

## 2026-06-17 - [Precision and Determinism in Vectors]
**Learning:** Bit-for-bit determinism in embedding vectors is sensitive to precision. The original implementation used `toFixed(8)`.
**Action:** Use `Math.round(val * 1e8) / 1e8` as a high-performance mathematical equivalent to `Number(val.toFixed(8))` to maintain determinism while avoiding string allocations.
