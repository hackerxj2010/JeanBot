## 2025-05-15 - [Node 22 Crypto and Manual Loop Optimization]
**Learning:** Node 22's one-shot `crypto.hash` is significantly faster than `crypto.createHash` for small inputs. Combining this with manual loops and mathematical rounding (`Math.round(x * 1e8) / 1e8`) instead of `toFixed(8)` provides substantial performance gains in vector operations.
**Action:** Use `crypto.hash` when available (Node >= 21.7.0) with an environment-safe fallback. Prioritize manual loops and mathematical rounding for hot paths in numerical processing.
