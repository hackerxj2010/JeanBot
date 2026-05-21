import { describe, expect, it } from "vitest";
import { generateEmbeddings, cosineSimilarity, embeddingContentHash } from "./index";

describe("AI Package", () => {
  it("generates deterministic synthetic embeddings", async () => {
    const input = "test input";
    const [record1] = await generateEmbeddings([input], { forceSynthetic: true });
    const [record2] = await generateEmbeddings([input], { forceSynthetic: true });

    expect(record1.values).toEqual(record2.values);
    expect(record1.contentHash).toBe(record2.contentHash);
    expect(record1.values.length).toBe(1536);
  });

  it("normalizes text before hashing", () => {
    const h1 = embeddingContentHash("  test  input  ");
    const h2 = embeddingContentHash("test input");
    expect(h1).toBe(h2);
    // Ensure it's a hex string
    expect(h1).toMatch(/^[0-9a-f]{64}$/);
  });

  it("calculates cosine similarity correctly", () => {
    const v1 = [1, 0, 0];
    const v2 = [0, 1, 0];
    const v3 = [1, 1, 0];

    expect(cosineSimilarity(v1, v1)).toBeCloseTo(1);
    expect(cosineSimilarity(v1, v2)).toBeCloseTo(0);
    expect(cosineSimilarity(v1, v3)).toBeCloseTo(1 / Math.sqrt(2));
  });

  it("handles edge cases in cosine similarity", () => {
    expect(cosineSimilarity(undefined, [1])).toBe(0);
    expect(cosineSimilarity([1], [1, 2])).toBe(0);
    expect(cosineSimilarity([0, 0], [1, 1])).toBe(0);
  });
});
