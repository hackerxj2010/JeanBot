import { describe, it, expect } from "vitest";
import { generateEmbedding, cosineSimilarity } from "./index.js";

describe("@jeanbot/ai", () => {
  it("should generate deterministic synthetic embeddings", async () => {
    const text = "test deterministic";
    const embedding1 = await generateEmbedding(text, { forceSynthetic: true });
    const embedding2 = await generateEmbedding(text, { forceSynthetic: true });

    expect(embedding1.values).toEqual(embedding2.values);
    expect(embedding1.contentHash).toBe(embedding2.contentHash);
  });

  it("should generate normalized vectors", async () => {
    const text = "test normalized";
    const embedding = await generateEmbedding(text, { forceSynthetic: true });

    const magnitude = Math.sqrt(
      embedding.values.reduce((sum, val) => sum + val * val, 0)
    );

    // Should be very close to 1
    expect(magnitude).toBeGreaterThan(0.999);
    expect(magnitude).toBeLessThan(1.001);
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
});
