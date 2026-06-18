## 2026-06-18 - [Differentiating similar secret prefixes]
**Vulnerability:** Redaction patterns for common AI providers like OpenAI (`sk-`) can collide with others like Anthropic (`sk-ant-`), leading to incorrect labeling or partial redaction if not carefully ordered.
**Learning:** Using negative lookahead in regex (e.g., `sk-(?!ant-)`) allows for precise matching of specific providers even when they share a common prefix.
**Prevention:** Always verify regex patterns against multiple providers that might share prefixes, and use specific ordering or lookaheads to ensure correct classification.
