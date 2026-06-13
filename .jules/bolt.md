## 2026-06-13 - [Optimizing Synthetic Vector Generation]
**Learning:** Bit-for-bit determinism in `syntheticVector` is sensitive to intermediate precision. Skipping `toFixed(8)` on intermediate components of the vector before final normalization can cause subtle drifting due to floating point accumulation, resulting in different final output values.
**Action:** Always maintain the exact same sequence of mathematical operations and rounding steps when optimizing deterministic algorithms; verify results against the original implementation for bit-for-bit parity.
