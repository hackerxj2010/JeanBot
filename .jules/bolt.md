
## 2026-06-07 - Optimizing synthetic vector generation with Node 22 crypto.hash
**Learning:** In Node v22.22.1, `crypto.hash` returns a hex string by default or a `Buffer` if 'buffer' is passed as encoding. To ensure robustness across environments and avoid binary interpolation issues (e.g. in template literals), always explicitly specify the encoding. When standard Buffer methods like `readUInt32BE` are required on the result of `crypto.hash`, wrapping the call in `Buffer.from()` ensures availability even if the returned object is a plain `Uint8Array` in some contexts.
**Action:** Use `crypto.hash(algorithm, data, 'hex')` for strings and `Buffer.from(crypto.hash(algorithm, data, 'buffer'))` when Buffer methods are needed.
