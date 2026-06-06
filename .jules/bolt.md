## 2025-05-14 - [High-Performance Vector Normalization]
**Learning:** Using `Number(x.toFixed(n))` in hot loops (like vector normalization) is extremely slow because it involves number-to-string-to-number conversions. A mathematical equivalent `Math.sign(x) * Math.round(Math.abs(x) * 10**n) / 10**n` is significantly faster (~90x speedup in isolation) while producing identical results for "round ties away from zero".
**Action:** Always prefer mathematical rounding over `toFixed` in performance-critical loops.

## 2025-05-14 - [Node 22 Crypto Hash Optimization]
**Learning:** Node 22's one-shot `crypto.hash` is faster than the `createHash().update().digest()` stream-based approach. While 'buffer' encoding is supported, wrapping the result in `Buffer.from(crypto.hash(...))` ensures consistent access to Buffer methods like `readUInt32BE` across different Node versions and environments where the default return might be a `Uint8Array`.
**Action:** Use one-shot `crypto.hash` for small inputs and wrap in `Buffer.from` when Buffer-specific methods are needed.
