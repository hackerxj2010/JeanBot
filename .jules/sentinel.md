## 2026-05-22 - [Timing Safe Internal Request Validation]
**Vulnerability:** Internal service tokens were compared using standard string equality (`===`), making them susceptible to timing attacks.
**Learning:** Standard equality comparisons return early upon finding the first mismatched character, allowing attackers to infer the token character-by-character based on response latency.
**Prevention:** Always use `crypto.timingSafeEqual` for sensitive token or password comparisons. Additionally, ensure the lengths of the compared buffers are identical before calling `timingSafeEqual` to avoid errors or early exits.
