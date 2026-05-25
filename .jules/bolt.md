## 2025-05-14 - [Optimize synthetic embedding generation]
**Learning:** Manual precision rounding using `Math.round(x * 1e8) / 1e8` is ~15x-30x faster than `Number(x.toFixed(8))` in hot loops (like vector generation). Also, `crypto.hash` in Node 22+ is ~2x faster than the `createHash` pipeline for simple value hashing.
**Action:** Replace `toFixed` with `Math.round` arithmetic for precision rounding in performance-critical code. Use `crypto.hash` for direct hashing of strings or buffers when on Node 22+.
