## 2025-05-14 - [Synthetic Vector Hashing Optimization]
**Learning:** Node 22's one-shot `crypto.hash` is significantly faster than `crypto.createHash` for small, repeated hashing tasks. In `@jeanbot/ai`, the synthetic vector generation performs 1536 hashes per vector. Replacing the looped `createHash` with `crypto.hash(..., 'buffer')` yields a ~13-16% performance improvement.
**Action:** Use `crypto.hash` for high-frequency, small-input hashing when targeting Node >= 21.7. In TypeScript, ensure to cast the 'buffer' output to `Buffer` if using Buffer-specific methods like `readUInt32BE`.
