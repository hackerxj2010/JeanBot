## 2025-05-15 - Optimizing Synthetic Embeddings in Node 22

**Learning:** Synthetic vector generation was bottlenecked by legacy hashing APIs and expensive string-based rounding (`toFixed`). Node 22's one-shot `crypto.hash` is significantly faster than the streaming `createHash` API for the thousands of small operations required for a 1536-dimension vector. Additionally, `toFixed` incurs significant overhead by converting to strings and back, which is unnecessary for purely mathematical normalization.

**Action:** Prefer `crypto.hash` for one-shot hashing in hot loops. Replace `toFixed` with mathematical rounding `Math.round(val * 1e8) / 1e8` for performance-critical numeric precision. Use manual `for` loops and pre-allocated arrays (`new Array(n)`) instead of `Array.from` or `.map` in hot paths to minimize allocation overhead and function call stack depth.
