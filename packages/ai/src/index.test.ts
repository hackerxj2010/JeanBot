import { describe, it, expect } from "vitest";
import {
  syntheticVector,
  cosineSimilarity,
  normalizeEmbeddingText,
  embeddingContentHash
} from "./index";

describe("@jeanbot/ai", () => {
  describe("syntheticVector", () => {
    it("is deterministic", () => {
      const text = "hello world";
      const v1 = syntheticVector(text);
      const v2 = syntheticVector(text);
      expect(v1).toEqual(v2);
    });

    it("has correct dimensionality by default", () => {
      const vector = syntheticVector("test");
      expect(vector).toHaveLength(1536);
    });

    it("supports custom dimensionality", () => {
      const vector = syntheticVector("test", 128);
      expect(vector).toHaveLength(128);
    });

    it("is normalized to unit length", () => {
      const vector = syntheticVector("normalized test");
      const magnitude = Math.sqrt(vector.reduce((sum, val) => sum + val * val, 0));
      // Allow some precision error from toFixed(8)
      expect(magnitude).toBeGreaterThan(0.999);
      expect(magnitude).toBeLessThan(1.001);
    });

    it("differs for different text", () => {
      const v1 = syntheticVector("apple");
      const v2 = syntheticVector("orange");
      expect(v1).not.toEqual(v2);
    });
  });

  describe("cosineSimilarity", () => {
    it("returns 1 for identical vectors", () => {
      const v = [1, 0, 0];
      expect(cosineSimilarity(v, v)).toBeCloseTo(1);
    });

    it("returns 0 for orthogonal vectors", () => {
      const v1 = [1, 0, 0];
      const v2 = [0, 1, 0];
      expect(cosineSimilarity(v1, v2)).toBe(0);
    });

    it("returns -1 for opposite vectors", () => {
      const v1 = [1, 0, 0];
      const v2 = [-1, 0, 0];
      expect(cosineSimilarity(v1, v2)).toBeCloseTo(-1);
    });

    it("handles different lengths gracefully", () => {
      expect(cosineSimilarity([1], [1, 0])).toBe(0);
    });

    it("handles undefined or empty vectors", () => {
      expect(cosineSimilarity(undefined, [1])).toBe(0);
      expect(cosineSimilarity([1], undefined)).toBe(0);
      expect(cosineSimilarity([], [])).toBe(0);
    });
  });

  describe("utilities", () => {
    it("normalizes text", () => {
      expect(normalizeEmbeddingText("  hello   world  ")).toBe("hello world");
    });

    it("generates consistent content hashes", () => {
      const text = "test hash";
      expect(embeddingContentHash(text)).toBe(embeddingContentHash("  test   hash  "));
    });
  });
});
