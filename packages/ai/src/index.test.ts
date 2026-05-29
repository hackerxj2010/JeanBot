
import { describe, it, expect } from "vitest";
import {
  generateEmbeddings,
  cosineSimilarity,
  normalizeEmbeddingText,
  embeddingContentHash,
  embeddingDimensions
} from "./index.js";

describe("AI Embedding Utils", () => {
  it("should normalize text correctly", () => {
    expect(normalizeEmbeddingText("  hello   world  ")).toBe("hello world");
  });

  it("should generate consistent hashes", () => {
    const text = "test message";
    const hash1 = embeddingContentHash(text);
    const hash2 = embeddingContentHash(text);
    expect(hash1).toBe(hash2);
    expect(hash1).toMatch(/^[a-f0-9]{64}$/);
  });

  it("should generate deterministic synthetic embeddings", async () => {
    const text = "deterministic test";
    const result1 = await generateEmbeddings([text], { forceSynthetic: true });
    const result2 = await generateEmbeddings([text], { forceSynthetic: true });

    expect(result1[0].values).toEqual(result2[0].values);
    expect(result1[0].dimensions).toBe(embeddingDimensions);
  });

  it("should produce normalized synthetic vectors", async () => {
    const text = "normalized test";
    const [record] = await generateEmbeddings([text], { forceSynthetic: true });

    const magnitude = Math.sqrt(
      record.values.reduce((sum, val) => sum + val * val, 0)
    );
    // Should be very close to 1
    expect(magnitude).toBeGreaterThan(0.999999);
    expect(magnitude).toBeLessThan(1.000001);
  });

  it("should calculate cosine similarity correctly", () => {
    const v1 = [1, 0, 0];
    const v2 = [1, 0, 0];
    const v3 = [0, 1, 0];
    const v4 = [-1, 0, 0];

    expect(cosineSimilarity(v1, v2)).toBeCloseTo(1);
    expect(cosineSimilarity(v1, v3)).toBeCloseTo(0);
    expect(cosineSimilarity(v1, v4)).toBeCloseTo(-1);
  });

  it("should handle empty or mismatched vectors in cosineSimilarity", () => {
    expect(cosineSimilarity([], [1, 2, 3])).toBe(0);
    expect(cosineSimilarity([1, 2], [1, 2, 3])).toBe(0);
    expect(cosineSimilarity(undefined, [1])).toBe(0);
  });
});
