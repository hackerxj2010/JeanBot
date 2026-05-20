## 2025-05-20 - [Insecure Command Blacklist Boundaries]
**Vulnerability:** The `TerminalService` used standard regex word boundaries (`\b`) to block dangerous commands like `rm -rf /`. However, because `/` is a non-word character, `\b` does not match between `/` and a trailing space or end of string, allowing critical bypasses.
**Learning:** Standard word boundaries are insufficient for blacklisting shell commands that include filesystem paths or operators.
**Prevention:** Use explicit boundary checks that include common shell delimiters like `;`, `&`, `|`, and whitespace: `(?:^|[\s;&|])` and `(?:[\s;&|]|$)`.
