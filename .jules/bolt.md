# Bolt's Performance Journal

## 2026-07-01 - Optimized Synthetic Embeddings with Node 22 crypto.hash
**Learning:** Node 22's one-shot `crypto.hash` is approximately 2x faster than `crypto.createHash().update().digest()` for small inputs in hot loops. When using it for bitwise operations (like deriving integers from a hash), explicitly passing `'buffer'` as the third argument is required to get a `Uint8Array` (Buffer). Manual `for` loops over `Array.from`, `reduce`, or `map` provide measurable gains by avoiding iterator overhead and redundant allocations in large-scale vector operations.
**Action:** Use `crypto.hash` for one-shot hashing on Node 22+. Prefer manual loops and pre-allocated arrays in performance-critical numerical code. Ensure strings are normalized once at the API boundary rather than redundantly in internal utilities.
