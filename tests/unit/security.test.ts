import { describe, it, expect } from "vitest";
import { redactSecrets } from "../../packages/security/src/index.js";

describe("redactSecrets", () => {
  it("should redact OpenAI keys", () => {
    const input = "My key is sk-1234567890abcdef1234567890abcdef";
    expect(redactSecrets(input)).toContain("[REDACTED_OPENAI_KEY]");
  });

  it("should redact Anthropic keys", () => {
    const input = "Anthropic key: sk-ant-sid01-xxxxxxxx";
    const result = redactSecrets(input);
    expect(result).toContain("[REDACTED_ANTHROPIC_KEY]");
    expect(result).not.toContain("[REDACTED_OPENAI_KEY]");
  });

  it("should redact Google keys", () => {
    const input = "Google key: AIzaSyA1234567890";
    expect(redactSecrets(input)).toContain("[REDACTED_GOOGLE_KEY]");
  });

  it("should redact GitHub tokens", () => {
    const input = "GitHub token: ghp_1234567890abcdefghijklmnopqrstuvwxyz";
    expect(redactSecrets(input)).toContain("[REDACTED_GITHUB_TOKEN]");
  });

  it("should redact AWS keys", () => {
    const input = "AWS Access Key: AKIA1234567890ABCDEF";
    expect(redactSecrets(input)).toContain("[REDACTED_AWS_KEY]");
  });

  it("should redact JeanBot keys", () => {
    const input = "JeanBot key: jean_1234567890abcdef1234567890abcdef1234567890abcdef";
    expect(redactSecrets(input)).toContain("[REDACTED_JEANBOT_KEY]");
  });

  it("should redact Bearer tokens", () => {
    const input = "Authorization: Bearer my-secret-token";
    expect(redactSecrets(input)).toContain("Bearer [REDACTED_TOKEN]");
  });

  it("should handle mixed secrets", () => {
    const input = "OpenAI: sk-123, Anthropic: sk-ant-456, Bearer: Bearer abc";
    const result = redactSecrets(input);
    expect(result).toContain("OpenAI: [REDACTED_OPENAI_KEY]");
    expect(result).toContain("Anthropic: [REDACTED_ANTHROPIC_KEY]");
    expect(result).toContain("Bearer: Bearer [REDACTED_TOKEN]");
  });
});
