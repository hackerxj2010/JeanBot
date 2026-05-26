
import { describe, it, expect } from "vitest";
import { generateEmbedding, cosineSimilarity } from "./index.js";

describe("AI Embedding", () => {
  it("should generate deterministic synthetic embeddings", async () => {
    const text = "Hello world";
    const embedding1 = await generateEmbedding(text, { forceSynthetic: true });
    const embedding2 = await generateEmbedding(text, { forceSynthetic: true });

    expect(embedding1.values).toEqual(embedding2.values);
    expect(embedding1.dimensions).toBe(1536);
  });

  it("should have normalized vectors", async () => {
    const text = "Test normalization";
    const embedding = await generateEmbedding(text, { forceSynthetic: true });

    const magnitudeSq = embedding.values.reduce((sum, v) => sum + v * v, 0);
    expect(magnitudeSq).toBeGreaterThan(0.99);
    expect(magnitudeSq).toBeLessThan(1.01);
  });

  it("should calculate cosine similarity correctly", () => {
    const v1 = [1, 0, 0];
    const v2 = [0, 1, 0];
    const v3 = [1, 1, 0];

    expect(cosineSimilarity(v1, v1)).toBeCloseTo(1);
    expect(cosineSimilarity(v1, v2)).toBeCloseTo(0);
    expect(cosineSimilarity(v1, v3)).toBeCloseTo(1 / Math.sqrt(2));
  });
});
