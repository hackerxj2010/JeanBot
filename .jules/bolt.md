## 2025-06-03 - [Node 22 `crypto.hash` vs `crypto.createHash`]
**Learning:** Node 22's `crypto.hash` is a one-shot API that is significantly faster (~32% for 1536 iterations) than `crypto.createHash` for small inputs. By default it returns a hex string in this environment, but explicitly passing 'buffer' or 'hex' is safer. Stringifying a Buffer in a template literal yields different results than a hex string, which can break deterministic logic like synthetic vector seeding.

**Action:** Use `crypto.hash(algorithm, data, 'hex')` for typical hashing and `crypto.hash(algorithm, data, 'buffer')` when a Buffer is needed. Always prefer numeric rounding `Math.round(x * 1e8) / 1e8` over `Number(x.toFixed(8))` in hot loops to avoid string allocation.
