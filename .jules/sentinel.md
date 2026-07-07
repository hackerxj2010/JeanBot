## 2026-07-07 - [Path Traversal in LocalJsonStore]
**Vulnerability:** `LocalJsonStore` allowed reading and writing files outside its base directory via `..` segments in keys.
**Learning:** Simple `path.join` is insufficient for securing file stores; relative paths must be resolved and checked against the root.
**Prevention:** Always use `path.resolve` followed by a `path.relative` containment check (`!startsWith('..')`) for user-provided file keys.
