## 2026-06-11 - [Optimization of @jeanbot/ai]
**Learning:** Performance improvements to `@jeanbot/ai` (Node 22 `crypto.hash`, manual loops, mathematical rounding) provided a measurable ~70% latency reduction for synthetic embedding generation in the current environment.
**Action:** Use manual loops and pre-allocated arrays for numeric processing in JS. Avoid string conversions like `toFixed` in hot loops. Use one-shot `crypto.hash` in Node 22+ for faster hashing.
