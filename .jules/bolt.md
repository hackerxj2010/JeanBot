## 2026-07-03 - [Node 22 crypto.hash vs readUInt32BE]
**Learning:** Node 22's `crypto.hash` returns a `Uint8Array` when using `'buffer'` encoding in some environments (though it might return a `Buffer` in others). `Uint8Array` does not have the `readUInt32BE` method which is present on `Buffer`.
**Action:** Always wrap the result of `crypto.hash` with `Buffer.from()` when `'buffer'` encoding is used if `readUInt32*` or other Buffer-specific methods are needed.
