import { describe, expect, it } from "vitest";
import { assertInternalRequest } from "../../packages/platform/src/index.js";

describe("assertInternalRequest", () => {
  const validToken = "test-token";

  it("should not throw if the token matches", () => {
    const headers = {
      "x-jeanbot-internal-token": validToken
    };
    expect(() => assertInternalRequest(headers, validToken)).not.toThrow();
  });

  it("should throw if the token does not match", () => {
    const headers = {
      "x-jeanbot-internal-token": "wrong-token"
    };
    expect(() => assertInternalRequest(headers, validToken)).toThrow("Unauthorized internal service request.");
  });

  it("should throw if the token is missing", () => {
    const headers = {};
    expect(() => assertInternalRequest(headers, validToken)).toThrow("Unauthorized internal service request.");
  });

  it("should handle array-valued headers correctly", () => {
    const headers = {
      "x-jeanbot-internal-token": [validToken]
    };
    expect(() => assertInternalRequest(headers, validToken)).not.toThrow();
  });

  it("should throw if the first element of array-valued headers does not match", () => {
    const headers = {
      "x-jeanbot-internal-token": ["wrong-token", validToken]
    };
    expect(() => assertInternalRequest(headers, validToken)).toThrow("Unauthorized internal service request.");
  });
});
