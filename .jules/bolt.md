## 2026-05-27 - [Synthetic Embedding Optimization]
**Learning:** Replacing `toFixed(8)` with manual `Math.round` logic (with sign handling) and `crypto.createHash` with `crypto.hash` significantly improves throughput. However, `crypto.hash` returns a string by default, and using a `Uint8Array` in template literals for seeding causes collisions (stringifies to `[object Uint8Array]`).
**Action:** Always verify `crypto.hash` encoding when used for seeds, and centralize normalization to avoid redundant O(N) passes.
