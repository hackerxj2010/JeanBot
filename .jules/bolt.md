## 2026-06-16 - [One-shot hashing and precision optimization]
**Learning:** Node 22's one-shot `crypto.hash` is significantly faster than `crypto.createHash`. When using it, the output format must be explicitly specified (e.g., 'hex') to avoid `Uint8Array` regressions in string templates. Also, `Math.round(val * 1e8) / 1e8` is a faster replacement for `toFixed(8)` in hot loops.
**Action:** Use `crypto.hash` with explicit encoding and mathematical rounding in performance-critical paths.
