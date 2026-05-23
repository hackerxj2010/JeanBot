## 2025-05-23 - `crypto.hash` vs `createHash`
**Learning:** `crypto.hash` in Node.js 22+ is significantly faster (~2x) than the traditional `createHash` pipeline. By default, it returns a hex string, which matches the behavior of `.digest('hex')`. To get a `Buffer`, you must explicitly pass `'buffer'` as the third argument.

**Action:** Prefer `crypto.hash` for hashing operations in Node 22+ environments. Always verify the return type as it defaults to a hex string.

## 2025-05-23 - Numerical precision performance
**Learning:** `Number(x.toFixed(n))` is extremely slow (~150x slower) compared to `Math.round(x * 10^n) / 10^n` due to string conversion and parsing.
**Action:** Use `Math.round` based arithmetic for numerical rounding in performance-critical paths like vector normalization.
