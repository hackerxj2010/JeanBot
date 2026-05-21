## 2026-05-21 - [Optimization of Synthetic Embedding Generation]
**Learning:** Found that `toFixed(8)` is extremely slow in tight loops (O(dimensions)). Replacing it with `Math.round(x * 1e8) / 1e8` (with `Math.sign` for parity) is roughly 90x faster. Also, `crypto.hash` (Node 22+) is significantly more efficient than `crypto.createHash` pipeline.
**Action:** Always prefer numeric rounding over string-based formatting in performance-critical paths. Use modern `crypto.hash` when target engine supports it.
