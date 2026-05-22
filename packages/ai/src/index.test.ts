import { describe, expect, it } from "vitest";
import { generateEmbedding, cosineSimilarity, embeddingContentHash } from "./index.js";

describe("@jeanbot/ai optimizations", () => {
  it("should generate deterministic synthetic embeddings", async () => {
    const text = "Hello world";
    const embedding1 = await generateEmbedding(text, { forceSynthetic: true });
    const embedding2 = await generateEmbedding(text, { forceSynthetic: true });

    expect(embedding1.values).toEqual(embedding2.values);
    expect(embedding1.dimensions).toBe(1536);
    expect(embedding1.provider).toBe("synthetic");
  });

  it("should produce normalized vectors", async () => {
    const embedding = await generateEmbedding("Test text", { forceSynthetic: true });
    const magnitude = Math.sqrt(embedding.values.reduce((sum, val) => sum + val * val, 0));
    expect(magnitude).toBeCloseTo(1, 5);
  });

  it("should have stable content hashes", () => {
    const text = "  Stable   Hash  ";
    const hash = embeddingContentHash(text);
    expect(hash).toBe(embeddingContentHash("Stable Hash"));
  });

  it("should compute cosine similarity correctly", () => {
    const v1 = [1, 0, 0];
    const v2 = [1, 0, 0];
    const v3 = [0, 1, 0];
    const v4 = [-1, 0, 0];

    expect(cosineSimilarity(v1, v2)).toBeCloseTo(1);
    expect(cosineSimilarity(v1, v3)).toBeCloseTo(0);
    expect(cosineSimilarity(v1, v4)).toBeCloseTo(-1);
  });
});
