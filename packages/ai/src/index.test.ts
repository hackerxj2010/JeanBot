
import { describe, it, expect } from "vitest";
import {
  normalizeEmbeddingText,
  embeddingContentHash,
  normalizeVector,
  syntheticVector,
  cosineSimilarity
} from "./index.js";

describe("AI Package", () => {
  describe("normalizeEmbeddingText", () => {
    it("should normalize whitespace", () => {
      expect(normalizeEmbeddingText("  hello   world  ")).toBe("hello world");
    });
  });

  describe("embeddingContentHash", () => {
    it("should generate a consistent hash", () => {
      const text = "test";
      const hash = embeddingContentHash(text);
      expect(hash).toBe("9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08");
    });
  });

  describe("normalizeVector", () => {
    it("should normalize a vector to unit length", () => {
      const v = [3, 4];
      const normalized = normalizeVector(v);
      const magnitude = Math.sqrt(normalized[0]**2 + normalized[1]**2);
      expect(magnitude).toBeCloseTo(1, 7);
      expect(normalized[0]).toBe(0.6);
      expect(normalized[1]).toBe(0.8);
    });

    it("should handle zero vector", () => {
      expect(normalizeVector([0, 0])).toEqual([0, 0]);
    });
  });

  describe("syntheticVector", () => {
    it("should produce deterministic output", () => {
      const text = "hello";
      const v1 = syntheticVector(text, 128);
      const v2 = syntheticVector(text, 128);
      expect(v1).toEqual(v2);
      expect(v1.length).toBe(128);
    });

    it("should be normalized", () => {
      const v = syntheticVector("test", 1536);
      const magSq = v.reduce((sum, x) => sum + x * x, 0);
      expect(magSq).toBeCloseTo(1, 7);
    });
  });

  describe("cosineSimilarity", () => {
    it("should return 1 for identical vectors", () => {
      const v = [1, 0, 0];
      expect(cosineSimilarity(v, v)).toBeCloseTo(1, 7);
    });

    it("should return 0 for orthogonal vectors", () => {
      expect(cosineSimilarity([1, 0], [0, 1])).toBe(0);
    });

    it("should return -1 for opposite vectors", () => {
      expect(cosineSimilarity([1, 0], [-1, 0])).toBeCloseTo(-1, 7);
    });
  });
});
