## 2025-05-14 - Optimized synthetic embedding generation
**Learning:** `toFixed(n)` is significantly slower than manual `Math.round(x * 10^n) / 10^n` for rounding in hot loops (e.g., vector normalization). Centralizing normalization and using `crypto.hash` instead of `createHash` also reduces overhead.
**Action:** Use `Math.round` arithmetic for numerical rounding in performance-critical code and prefer `crypto.hash` in Node 22+.
