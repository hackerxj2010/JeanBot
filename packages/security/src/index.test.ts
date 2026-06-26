import { describe, it, expect } from "vitest";
import { redactSecrets } from "./index.js";

describe("redactSecrets", () => {
  it("should redact OpenAI keys", () => {
    const input = "sk-proj-abcdefghijklmnopqrstuvwxyz1234567890abcdef";
    expect(redactSecrets(input)).toBe("[REDACTED_OPENAI_KEY]");
  });

  it("should redact Anthropic keys", () => {
    const input = "sk-ant-sid01-abcdefghijklmnopqrstuvwxyz1234567890abcdef";
    expect(redactSecrets(input)).toBe("[REDACTED_ANTHROPIC_KEY]");
  });

  it("should redact GitHub tokens", () => {
    const input = "ghp_abcdefghijklmnopqrstuvwxyz1234567890";
    expect(redactSecrets(input)).toBe("[REDACTED_GITHUB_TOKEN]");
  });

  it("should redact Google API keys", () => {
    const input = "AIzaSyBbCdEfGhIjKlMnOpQrStUvWxYz1234567";
    expect(redactSecrets(input)).toBe("[REDACTED_GOOGLE_KEY]");
  });

  it("should redact Bearer tokens", () => {
    const input = "Bearer abcdefghijklmnopqrstuvwxyz.1234567890abcdef.uvwxyz1234567890";
    expect(redactSecrets(input)).toBe("Bearer [REDACTED_TOKEN]");
  });

  it("should not redact short strings that look like keys", () => {
    expect(redactSecrets("sk-short")).toBe("sk-short");
    expect(redactSecrets("AIzaShort")).toBe("AIzaShort");
    expect(redactSecrets("ghp_short")).toBe("ghp_short");
  });
});
