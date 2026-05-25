import { describe, it, expect } from "vitest";
import { syntheticVector, normalizeVector } from "./index.js";

describe("AI Vector Utils", () => {
  describe("normalizeVector", () => {
    it("should normalize a simple vector", () => {
      const v = [3, 4];
      const normalized = normalizeVector(v);
      // magnitude is 5, so [3/5, 4/5] = [0.6, 0.8]
      expect(normalized).toEqual([0.6, 0.8]);
    });

    it("should handle zero magnitude", () => {
      const v = [0, 0];
      const normalized = normalizeVector(v);
      expect(normalized).toEqual([0, 0]);
    });

    it("should round to 8 decimal places", () => {
      const v = [1, 1, 1];
      const normalized = normalizeVector(v);
      // magnitude is sqrt(3) = 1.73205080757
      // 1/sqrt(3) = 0.57735026919
      expect(normalized[0].toString().split(".")[1].length).toBeLessThanOrEqual(8);
    });
  });

  describe("syntheticVector", () => {
    it("should be deterministic", () => {
      const text = "test deterministic";
      const v1 = syntheticVector(text);
      const v2 = syntheticVector(text);
      expect(v1).toEqual(v2);
    });

    it("should produce a vector of requested dimensions", () => {
      const v = syntheticVector("test dimensions", 128);
      expect(v).toHaveLength(128);
    });

    it("should be normalized", () => {
      const v = syntheticVector("test normalization");
      const magnitude = Math.sqrt(v.reduce((sum, val) => sum + val * val, 0));
      expect(magnitude).toBeCloseTo(1, 6);
    });
  });
});
