## 2026-06-02 - Redis Rate Limiter Pipeline Optimization
**Learning:** In the \`SlidingWindowRateLimiter\`, we were performing an extra \`zrange\` call after the main pipeline \`exec()\` to determine the \`resetAt\` time. By including \`zrange\` in the initial pipeline, we reduce the number of network round-trips from 2 to 1 for successful requests, and from 3 to 2 for denied requests.
**Action:** When using Redis pipelines, always look for subsequent read operations that depend only on the state before or immediately after the pipeline, as they can often be batched into the same round-trip.
