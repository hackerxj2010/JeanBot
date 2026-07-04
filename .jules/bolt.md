## 2026-07-04 - [Node 22 crypto.hash and Math.round optimization]
**Learning:** Node 22's one-shot 'crypto.hash' is significantly faster than 'crypto.createHash' for small inputs. In high-frequency loops, 'Math.round(val * 1e8) / 1e8' is ~300x faster than 'Number(val.toFixed(8))' while maintaining the same precision for common cases.
**Action:** Use 'crypto.hash' when available in Node 22+ environments. Replace 'toFixed' with multiplication and 'Math.round' in hot loops where numeric rounding is sufficient.
