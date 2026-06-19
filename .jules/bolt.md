## 2026-06-19 - [Synthetic Vector Generation Optimization]
**Learning:** Significant performance gains in vector generation (over 2x) can be achieved by utilizing Node 22's one-shot `crypto.hash` API and replacing expensive string-based rounding (`.toFixed(8)`) with mathematical equivalents (`Math.round(val * 1e8) / 1e8`). Manual `for` loops and pre-allocated arrays also outperform higher-order functions like `Array.from` and `.map` in hot paths.
**Action:** Always prefer Node 22 one-shot hashing for performance-critical code and avoid string conversions for precision rounding in tight loops.
