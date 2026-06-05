# Bolt's Performance Journal

## 2026-06-05 - Optimizing Synthetic Vector Generation

**Learning:** Replacing `crypto.createHash` with the one-shot `crypto.hash` (Node 21.7+) significantly reduces overhead for small inputs. However, `crypto.hash` behavior varies: in some Node 22 versions it returns a hex string by default, while in others/docs it returns a Uint8Array. To safely use methods like `readUInt32BE`, explicit `'buffer'` encoding and/or wrapping in `Buffer.from()` is necessary.

Also, using `Float64Array` followed by `Array.from()` is a performance anti-pattern if the goal is a plain `number[]` array; `new Array(dimensions)` is faster as it avoids the conversion overhead.

**Action:** Use `crypto.hash(algorithm, data, 'buffer')` for high-performance hashing when Buffer methods are needed. Prefer `new Array()` over `TypedArray` for results that must be standard arrays.
