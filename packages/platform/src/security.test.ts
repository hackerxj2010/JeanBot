import { describe, expect, it } from "vitest";
import { assertInternalRequest } from "../src/index.js";

describe("Platform Security", () => {
  describe("assertInternalRequest", () => {
    it("throws for missing token", () => {
      expect(() => assertInternalRequest({}, "secret")).toThrow("Unauthorized internal service request.");
    });

    it("throws for incorrect token", () => {
      expect(() => assertInternalRequest({ "x-jeanbot-internal-token": "wrong" }, "secret")).toThrow("Unauthorized internal service request.");
    });

    it("accepts valid token", () => {
      expect(() => assertInternalRequest({ "x-jeanbot-internal-token": "secret" }, "secret")).not.toThrow();
    });

    it("accepts valid token from array", () => {
        // headers can be string[]
        expect(() => assertInternalRequest({ "x-jeanbot-internal-token": ["secret"] }, "secret")).not.toThrow();
    });
  });
});
