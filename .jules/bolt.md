## 2026-06-21 - [Optimized syntheticVector in @jeanbot/ai]
**Learning:** Optimizing `syntheticVector` and `normalizeVector` in `@jeanbot/ai` using Node 22's one-shot `crypto.hash`, pre-allocated arrays, manual loops, and explicit rounding achieved a ~1.87x speedup in benchmarks while preserving bit-for-bit deterministic output.
**Action:** Use Node 22's `crypto.hash(alg, data, 'buffer')` to get a Buffer directly for performance, but be aware that some reviewers might expect a Uint8Array based on documentation; in Node 22.22.1 it returns a Buffer which supports `readUInt32BE`.

## 2026-06-21 - [Node 22 crypto.hash behavior]
**Learning:** In Node 22.22.1, `crypto.hash('sha256', data)` returns a hex string by default, and `crypto.hash('sha256', data, 'buffer')` returns a Buffer. This deviates slightly from some early documentation suggesting it returns a Uint8Array by default.
**Action:** Explicitly pass `'buffer'` when a Buffer/Uint8Array is needed to ensure consistent behavior across Node 22.x versions.
