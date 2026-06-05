import { describe, expect, it } from "vitest";
import { redactSecrets } from "./index.js";

describe("redactSecrets", () => {
  it("redacts OpenAI keys", () => {
    const input = "Here is my key: sk-1234567890abcdef1234567890abcdef";
    expect(redactSecrets(input)).toBe("Here is my key: [REDACTED_OPENAI_KEY]");
  });

  it("redacts Anthropic keys", () => {
    const input = "Anthropic key: sk-ant-api03-abcdef-12345";
    expect(redactSecrets(input)).toBe("Anthropic key: [REDACTED_ANTHROPIC_KEY]");
  });

  it("redacts GitHub tokens", () => {
    const tokens = ["ghp_12345", "gho_abcde", "ghs_fghij", "ghr_klmno"];
    for (const token of tokens) {
      expect(redactSecrets(token)).toBe("[REDACTED_GITHUB_TOKEN]");
    }
  });

  it("redacts AWS access keys", () => {
    const input = "AWS Key: AKIA1234567890ABCDEF";
    expect(redactSecrets(input)).toBe("AWS Key: [REDACTED_AWS_ACCESS_KEY]");
  });

  it("redacts Google keys", () => {
    const input = "Google key: AIzaSyA1234567890";
    expect(redactSecrets(input)).toBe("Google key: [REDACTED_GOOGLE_KEY]");
  });

  it("redacts Bearer tokens", () => {
    const input = "Authorization: Bearer my.secret.token";
    expect(redactSecrets(input)).toBe("Authorization: Bearer [REDACTED_TOKEN]");
  });

  it("redacts generic password and secret fields", () => {
    expect(redactSecrets("password=mypassword")).toBe("password=[REDACTED]");
    expect(redactSecrets("secret=mysecret")).toBe("secret=[REDACTED]");
    expect(redactSecrets("api_key=mykey")).toBe("api_key=[REDACTED]");
    expect(redactSecrets("apikey=mykey")).toBe("apikey=[REDACTED]");
    expect(redactSecrets("passwd=mypassword")).toBe("passwd=[REDACTED]");
  });

  it("handles mixed content", () => {
    const input = "Check sk-123 and password=abc";
    expect(redactSecrets(input)).toBe("Check [REDACTED_OPENAI_KEY] and password=[REDACTED]");
  });
});
