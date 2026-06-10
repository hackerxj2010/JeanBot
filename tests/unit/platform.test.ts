import { describe, expect, it } from "vitest";
import { assertInternalRequest } from "../../packages/platform/src/index.js";

describe("assertInternalRequest", () => {
  const validToken = "test-token";

  it("accepts a valid token in headers", () => {
    expect(() => {
      assertInternalRequest(
        { "x-jeanbot-internal-token": validToken },
        validToken
      );
    }).not.toThrow();
  });

  it("throws for an invalid token", () => {
    expect(() => {
      assertInternalRequest(
        { "x-jeanbot-internal-token": "wrong-token" },
        validToken
      );
    }).toThrow("Unauthorized internal service request.");
  });

  it("throws for a missing token", () => {
    expect(() => {
      assertInternalRequest({}, validToken);
    }).toThrow("Unauthorized internal service request.");
  });

  it("handles array-valued headers (taking the first element)", () => {
    // Current implementation might fail this if it doesn't handle arrays
    // because it uses strict equality on the whole value.
    // If it fails, this test proves we need the fix.
    expect(() => {
      assertInternalRequest(
        { "x-jeanbot-internal-token": [validToken, "other"] },
        validToken
      );
    }).not.toThrow();
  });
});
