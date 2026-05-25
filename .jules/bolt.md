# Bolt Performance Journal

## 2026-03-12: Optimizing AI Vector Operations

### Crypto Hashing Optimization
- **Improvement**: Replaced `crypto.createHash('sha256').update(...).digest()` with the modern `crypto.hash('sha256', ...)` API available in Node 22.
- **Benefit**: Reduced object allocation and simplified code.

### Vector Rounding Performance
- **Improvement**: Replaced `Number(x.toFixed(8))` with `Math.sign(x) * Math.round(Math.abs(x) * 1e8) / 1e8`.
- **Benefit**: significant reduction in overhead during large vector (1536d) generation and normalization. `toFixed` is known to be much slower than direct math.

### Magnitude Normalization
- **Improvement**: Pre-calculated `invMagnitude = 1 / magnitude` and used multiplication instead of division in the normalization loop.
- **Benefit**: Micro-optimization for floating point math in tight loops.
