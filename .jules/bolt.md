## 2026-05-31 - [Redis Rate Limiter Pipeline Optimization]
**Learning:** In a `SlidingWindowRateLimiter`, all required state for a successful request (current count, window expiration, and the oldest member's timestamp for the reset time) can be retrieved in a single Redis round-trip by including `zrange` in the initial pipeline.
**Action:** Always include all necessary read operations in the initial pipeline when the cost of an extra read is negligible compared to a separate network round-trip.
