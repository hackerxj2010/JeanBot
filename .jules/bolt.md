## 2025-05-14 - Optimized AI vector generation and normalization

**Learning:** Replacing string-based rounding (`toFixed(n)`) with arithmetic rounding (`Math.round(x * 10^n) / 10^n`) significantly reduces overhead in performance-critical paths like vector normalization, yielding an ~80% speedup for 1536-dimension vectors. Additionally, using the modern `crypto.hash` API (available in Node 22+) is more efficient than creating hash instances via `crypto.createHash` in loops.

**Action:** Prefer arithmetic rounding for high-frequency numerical operations and leverage Node 22's `crypto.hash` for one-shot hashing needs.
