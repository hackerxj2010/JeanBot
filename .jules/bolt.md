## 2025-05-15 - [Optimization of Synthetic Embedding Generation]
**Learning:** Found a massive performance delta (approx 100x) between `toFixed(8)` and manual `Math.round(x * 1e8) / 1e8` logic in high-iteration vector operations. Also confirmed that `crypto.hash` in Node 22 is significantly faster than the `createHash` streaming API for small inputs.
**Action:** Use mathematical rounding for precision instead of string-based `toFixed` in hot paths. Leverage `crypto.hash` for direct hashing when targeting Node 22+.

## 2025-05-15 - [DataView for Robust Buffer/Uint8Array Reading]
**Learning:** `crypto.hash` with "buffer" output can return a `Buffer` or `Uint8Array` depending on the environment or specific Node 22 sub-version. `Buffer.readUInt32BE` is not available on plain `Uint8Array`.
**Action:** Use `new DataView(digest.buffer, digest.byteOffset, digest.byteLength).getUint32(0)` as a cross-compatible way to read big-endian integers from any ArrayBuffer-backed view.
