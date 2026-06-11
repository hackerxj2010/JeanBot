## 2026-06-11 - [Embedding Generation Optimization]
**Learning:** Significant performance gains in embedding generation can be achieved by:
1. Using Node 22's one-shot `crypto.hash` instead of stream-based hashing (~40% faster for short strings).
2. Replacing `Number(val.toFixed(n))` with a mathematical rounding utility (`fastRound`) which is ~20x faster.
3. Using manual `for` loops and pre-allocated arrays instead of high-level array methods (`Array.from`, `map`, `reduce`) for large vectors.
**Action:** Prefer these patterns in performance-critical hot paths involving vector math or frequent hashing.
