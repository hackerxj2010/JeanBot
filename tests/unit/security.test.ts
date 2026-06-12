import { describe, expect, it } from "vitest";
import { redactSecrets, safeCompare } from "../../packages/security/src/index";

describe("Security Utilities", () => {
  describe("safeCompare", () => {
    it("should return true for identical strings", () => {
      expect(safeCompare("secret-token-123", "secret-token-123")).toBe(true);
    });

    it("should return false for different strings", () => {
      expect(safeCompare("secret-token-123", "wrong-token")).toBe(false);
    });

    it("should return false for strings of different lengths", () => {
      expect(safeCompare("short", "much-longer-string")).toBe(false);
    });

    it("should handle empty strings", () => {
      expect(safeCompare("", "")).toBe(true);
      expect(safeCompare("", "something")).toBe(false);
    });
  });

  describe("redactSecrets", () => {
    it("should redact OpenAI keys", () => {
      const input = "My key is sk-12345abcde";
      expect(redactSecrets(input)).toBe("My key is [REDACTED_OPENAI_KEY]");
    });

    it("should redact Anthropic keys", () => {
      const input = "My key is sk-ant-api03-xxxx";
      expect(redactSecrets(input)).toBe("My key is [REDACTED_ANTHROPIC_KEY]");
    });

    it("should redact Google API keys", () => {
      const input = "Key: AIzaSyB-12345";
      expect(redactSecrets(input)).toBe("Key: [REDACTED_GOOGLE_KEY]");
    });

    it("should redact GitHub personal access tokens", () => {
      const input = "ghp_1234567890abcdef";
      expect(redactSecrets(input)).toBe("[REDACTED_GITHUB_KEY]");
    });

    it("should redact GitHub OAuth tokens", () => {
      const input = "gho_1234567890abcdef";
      expect(redactSecrets(input)).toBe("[REDACTED_GITHUB_KEY]");
    });

    it("should redact AWS access keys", () => {
      const input = "AKIAIOSFODNN7EXAMPLE";
      expect(redactSecrets(input)).toBe("[REDACTED_AWS_KEY]");
    });

    it("should redact Bearer tokens", () => {
      const input = "Authorization: Bearer my-secret-token.v1";
      expect(redactSecrets(input)).toBe("Authorization: Bearer [REDACTED_TOKEN]");
    });

    it("should redact multiple secrets in one string", () => {
      const input = "OpenAI: sk-123, Anthropic: sk-ant-456, AWS: AKIA1234567890ABCDEF";
      const redacted = redactSecrets(input);
      expect(redacted).toContain("[REDACTED_OPENAI_KEY]");
      expect(redacted).toContain("[REDACTED_ANTHROPIC_KEY]");
      expect(redacted).toContain("[REDACTED_AWS_KEY]");
    });
  });
});
