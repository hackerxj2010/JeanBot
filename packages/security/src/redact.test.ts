import { describe, expect, it } from "vitest";
import { redactSecrets } from "./index";

describe("redactSecrets", () => {
  it("should redact OpenAI keys", () => {
    const input = "my key is sk-12345abcde";
    expect(redactSecrets(input)).toBe("my key is [REDACTED_OPENAI_KEY]");
  });

  it("should redact Anthropic keys", () => {
    const input = "my key is sk-ant-at01-12345abcde";
    expect(redactSecrets(input)).toBe("my key is [REDACTED_ANTHROPIC_KEY]");
  });

  it("should redact Google API keys", () => {
    const input = "AIzaSyAs7890xyz";
    expect(redactSecrets(input)).toBe("[REDACTED_GOOGLE_KEY]");
  });

  it("should redact GitHub tokens", () => {
    expect(redactSecrets("ghp_1234567890")).toBe("[REDACTED_GITHUB_TOKEN]");
    expect(redactSecrets("gho_1234567890")).toBe("[REDACTED_GITHUB_TOKEN]");
  });

  it("should redact AWS Access Keys", () => {
    const input = "AKIA1234567890ABCDEF";
    expect(redactSecrets(input)).toBe("[REDACTED_AWS_ACCESS_KEY]");
  });

  it("should redact Bearer tokens", () => {
    const input = "Bearer abc.123.xyz";
    expect(redactSecrets(input)).toBe("Bearer [REDACTED_TOKEN]");
  });

  it("should redact password fields", () => {
    expect(redactSecrets("password=my-secret-pass")).toBe("password=[REDACTED]");
    expect(redactSecrets("passwd: another-secret")).toBe("passwd: [REDACTED]");
    expect(redactSecrets("secret=shhh")).toBe("secret=[REDACTED]");
    expect(redactSecrets("password=\"quoted secret\"")).toBe("password=[REDACTED]");
    expect(redactSecrets("password='single quoted'")).toBe("password=[REDACTED]");
  });
});
