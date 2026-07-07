# Bolt's Performance Journal

## 2026-07-07 - Optimized AI vector generation and hashing
**Learning:** Node.js `crypto.hash` (Node 21.7+) is significantly faster than the streaming `createHash` API for small inputs. In performance-critical loops, `Math.round(x * 1e8) / 1e8` is ~300x faster than `Number(x.toFixed(8))` for numerical rounding to 8 decimal places. Manual `for` loops with pre-allocated arrays avoid the overhead of `Array.from` and intermediate object creation.
**Action:** Use Node 22's one-shot hashing and arithmetic rounding for hot paths involving vector processing or frequent small-data hashing. Always verify bit-for-bit compatibility when replacing rounding logic.
