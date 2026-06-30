# JeanBot Security Journal

## 2026-03-12 - Path Traversal Protection

**Vulnerability:** Sibling directory prefix bypass in path validation. `startsWidth` is not enough if a directory named `workspace-secret` exists alongside `workspace`.

**Learning:** Use `path.relative` to ensure a child path is truly inside a parent directory.

**Prevention:** Implement `isInside` helper that checks if `relative` doesn't start with `..` and isn't absolute.

## 2026-03-12 - Secret Redaction Enhancement

**Vulnerability:** Incomplete secret patterns in logging could leak provider-specific keys (Anthropic, GitHub).

**Learning:** RegEx patterns should be specific and include length constraints to reduce false positives while ensuring coverage.

**Prevention:** Regularly update `redactSecrets` with patterns from all supported AI and cloud providers.
