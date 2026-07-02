## 2026-07-02 - [Hashing API and Types]
**Learning:** Node 22's `crypto.hash` returns a `Buffer` when the encoding is set to `'buffer'`, which is critical for using methods like `readUInt32BE`. Without explicit encoding or with `'hex'`, it returns a string.
**Action:** Use a helper function like `fastHash` to centralize this logic and ensure consistent behavior across fallback paths.

## 2026-07-02 - [Numeric Precision in Performance Loops]
**Learning:** `Math.round(x * 1e8) / 1e8` is ~50x faster than `Number(x.toFixed(8))` in Node.js, but it can yield slightly different results for values ending in .xxxxxxx5 due to how `toFixed` rounds.
**Action:** Stick to `toFixed(8)` if bit-for-bit compatibility with legacy data is required, otherwise use `Math.round` for pure performance on new paths.
