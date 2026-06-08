## 2026-06-08 - Optimized `syntheticVector` in `@jeanbot/ai`

**Learning:** `Number(x.toFixed(n))` is extremely slow in performance-critical loops due to string conversion overhead. Node 22's `crypto.hash` is significantly faster for one-shot hashing than `crypto.createHash`.

**Action:** Use mathematical rounding `Math.sign(x) * Math.round(Math.abs(x) * 10**n) / 10**n` for fixed-precision needs. Prefer `crypto.hash` for small, one-off hashes. Avoid redundant $O(n)$ operations by passing state (like `skipNormalize`) through the call stack.
