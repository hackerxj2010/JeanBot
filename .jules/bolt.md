# Bolt's Performance Journal

## 2025-05-14 - Optimized AI Vector Generation and Normalization
**Learning:** `toFixed(n)` is extremely slow for precision rounding as it involves string conversion. Pure mathematical rounding using `Math.round(x * 10^n) / 10^n` is significantly faster. In Node 22+, `crypto.hash` is preferred over `crypto.createHash` for single-shot hashing. Consolidating redundant normalization calls in vector pipelines yields measurable gains.
**Action:** Always prefer mathematical rounding over `toFixed` in hot paths. Use `crypto.hash` for one-off hashes in modern Node.js environments. Look for redundant O(N) operations in data processing pipelines.
