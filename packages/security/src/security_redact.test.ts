import { describe, expect, it } from "vitest";
import { redactSecrets } from "./index.js";

describe("redactSecrets", () => {
  it("redacts OpenAI keys", () => {
    const input = "Here is my key: sk-abcdefghijklmnopqrstuvwxyz0123456789ABCD";
    const redacted = redactSecrets(input);
    expect(redacted).toBe("Here is my key: [REDACTED_OPENAI_KEY]");
  });

  it("redacts Anthropic keys specifically", () => {
    const input = "Anthropic key: sk-ant-api01-abcdefghijklmnopqrstuvwxyz0123456789ABCD-xyz123";
    const redacted = redactSecrets(input);
    expect(redacted).toBe("Anthropic key: [REDACTED_ANTHROPIC_KEY]");
  });

  it("distinguishes between OpenAI and Anthropic keys", () => {
    const input = "OpenAI: sk-openai123, Anthropic: sk-ant-anthropic456";
    const redacted = redactSecrets(input);
    expect(redacted).toBe("OpenAI: [REDACTED_OPENAI_KEY], Anthropic: [REDACTED_ANTHROPIC_KEY]");
  });

  it("redacts GitHub tokens", () => {
    const input = "My GitHub token is ghp_1234567890abcdefghijklmnopqrstuvwxyzABCD";
    const redacted = redactSecrets(input);
    expect(redacted).toBe("My GitHub token is [REDACTED_GITHUB_TOKEN]");
  });

  it("redacts Google keys", () => {
    const input = "Google API key: AIzaSyD-1234567890abcdefghijklmnopqrstuvwxyz";
    const redacted = redactSecrets(input);
    expect(redacted).toBe("Google API key: [REDACTED_GOOGLE_KEY]");
  });

  it("redacts Bearer tokens", () => {
    const input = "Authorization: Bearer my-secret-token.12345";
    const redacted = redactSecrets(input);
    expect(redacted).toBe("Authorization: Bearer [REDACTED_TOKEN]");
  });
});
